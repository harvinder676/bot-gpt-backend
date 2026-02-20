"""
RAG (Retrieval-Augmented Generation) service for BOT GPT.
Handles document chunking, embedding, and retrieval.
"""

import hashlib
import json
import re
from typing import List, Optional, Tuple
from uuid import UUID

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import Document, DocumentChunk

logger = get_logger(__name__)
settings = get_settings()


class RAGService:
    """
    Service for Retrieval-Augmented Generation.
    
    Handles:
    - Document chunking
    - Embedding generation (using sentence-transformers)
    - Semantic similarity search
    - Context retrieval
    """

    def __init__(self):
        self.chunk_size = settings.rag_chunk_size
        self.chunk_overlap = settings.rag_chunk_overlap
        self.top_k = settings.rag_top_k
        self._encoder = None

    @property
    def encoder(self):
        """Lazy load the sentence transformer model."""
        if self._encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._encoder = SentenceTransformer(settings.embedding_model)
                logger.info("Loaded embedding model", model=settings.embedding_model)
            except Exception as e:
                logger.warning(
                    "Failed to load sentence transformer, using fallback",
                    error=str(e),
                )
                self._encoder = "fallback"
        return self._encoder

    def chunk_text(
        self,
        text: str,
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None,
    ) -> List[str]:
        """
        Split text into overlapping chunks.
        
        Uses sentence-aware splitting to avoid breaking mid-sentence.
        """
        chunk_size = chunk_size or self.chunk_size
        overlap = overlap or self.chunk_overlap

        # Clean text
        text = re.sub(r'\s+', ' ', text).strip()

        if len(text) <= chunk_size:
            return [text]

        # Split by sentences first
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence)

            if current_length + sentence_length > chunk_size and current_chunk:
                # Save current chunk
                chunks.append(' '.join(current_chunk))
                
                # Start new chunk with overlap
                overlap_text = ' '.join(current_chunk)
                if len(overlap_text) > overlap:
                    # Keep last `overlap` characters worth of sentences
                    overlap_sentences = []
                    overlap_length = 0
                    for s in reversed(current_chunk):
                        if overlap_length + len(s) > overlap:
                            break
                        overlap_sentences.insert(0, s)
                        overlap_length += len(s)
                    current_chunk = overlap_sentences
                    current_length = overlap_length
                else:
                    current_chunk = []
                    current_length = 0

            current_chunk.append(sentence)
            current_length += sentence_length + 1

        # Add final chunk
        if current_chunk:
            chunks.append(' '.join(current_chunk))

        return chunks

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of texts.
        
        Falls back to simple TF-IDF-like approach if sentence-transformers unavailable.
        """
        if self.encoder == "fallback":
            # Simple fallback using character-level hashing
            return [self._simple_embedding(text) for text in texts]

        try:
            embeddings = self.encoder.encode(texts, convert_to_numpy=True)
            return embeddings.tolist()
        except Exception as e:
            logger.error("Embedding generation failed", error=str(e))
            return [self._simple_embedding(text) for text in texts]

    def _simple_embedding(self, text: str, dim: int = 384) -> List[float]:
        """
        Generate a simple deterministic embedding using text hashing.
        This is a fallback when sentence-transformers is unavailable.
        """
        # Create a deterministic hash-based embedding
        hash_bytes = hashlib.sha256(text.encode()).digest()
        
        # Extend hash to desired dimension
        extended = []
        for i in range(0, dim * 4, 4):
            idx = i % len(hash_bytes)
            val = hash_bytes[idx] / 255.0 - 0.5
            extended.append(val)
        
        # Normalize
        arr = np.array(extended[:dim])
        norm = np.linalg.norm(arr)
        if norm > 0:
            arr = arr / norm
        
        return arr.tolist()

    def compute_similarity(
        self,
        query_embedding: List[float],
        chunk_embeddings: List[List[float]],
    ) -> List[float]:
        """
        Compute cosine similarity between query and chunk embeddings.
        """
        query_vec = np.array(query_embedding)
        chunk_vecs = np.array(chunk_embeddings)

        # Normalize
        query_norm = query_vec / (np.linalg.norm(query_vec) + 1e-8)
        chunk_norms = chunk_vecs / (np.linalg.norm(chunk_vecs, axis=1, keepdims=True) + 1e-8)

        # Cosine similarity
        similarities = np.dot(chunk_norms, query_norm)
        return similarities.tolist()

    async def retrieve_relevant_chunks(
        self,
        db: AsyncSession,
        query: str,
        document_ids: List[UUID],
        top_k: Optional[int] = None,
    ) -> List[Tuple[DocumentChunk, float]]:
        """
        Retrieve the most relevant chunks for a query.
        
        Args:
            db: Database session
            query: User query
            document_ids: List of document IDs to search
            top_k: Number of chunks to retrieve
        
        Returns:
            List of (chunk, similarity_score) tuples
        """
        import asyncio
        
        top_k = top_k or self.top_k

        # Get all chunks for the documents
        result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id.in_(document_ids))
            .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
        )
        chunks = list(result.scalars().all())

        if not chunks:
            logger.warning("No chunks found for documents", document_ids=document_ids)
            return []

        # Extract data from chunks immediately to avoid lazy loading issues
        chunk_data = [
            {
                'chunk': chunk,
                'content': chunk.content,
                'embedding': list(chunk.embedding) if chunk.embedding else None,
                'id': chunk.id
            }
            for chunk in chunks
        ]

        # Generate query embedding in thread pool to avoid blocking async loop
        query_embedding = await asyncio.to_thread(
            lambda: self.generate_embeddings([query])[0]
        )

        # Process chunk embeddings
        chunk_embeddings = []
        valid_chunk_data = []
        chunks_needing_embeddings = []
        
        for data in chunk_data:
            if data['embedding']:
                chunk_embeddings.append(data['embedding'])
                valid_chunk_data.append(data)
            else:
                # Track chunks that need embeddings for batch processing
                chunks_needing_embeddings.append(data)
                valid_chunk_data.append(data)

        # Generate missing embeddings in batch
        if chunks_needing_embeddings:
            contents = [d['content'] for d in chunks_needing_embeddings]
            new_embeddings = await asyncio.to_thread(
                lambda: self.generate_embeddings(contents)
            )
            
            # Add new embeddings to list
            for data, embedding in zip(chunks_needing_embeddings, new_embeddings):
                chunk_embeddings.append(embedding)
                # Store embedding back to DB asynchronously
                data['chunk'].embedding = embedding
            
            # Commit embeddings in background (don't block retrieval)
            try:
                await db.flush()
            except Exception as e:
                logger.warning("Failed to store embeddings", error=str(e))

        if not chunk_embeddings:
            return []

        # Compute similarities in thread pool
        similarities = await asyncio.to_thread(
            lambda: self.compute_similarity(query_embedding, chunk_embeddings)
        )

        # Get top-k chunks
        indexed_sims = list(enumerate(similarities))
        indexed_sims.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for idx, score in indexed_sims[:top_k]:
            results.append((valid_chunk_data[idx]['chunk'], score))

        logger.info(
            "Retrieved relevant chunks",
            query_preview=query[:50],
            num_chunks=len(results),
            top_score=results[0][1] if results else 0,
        )

        return results

    async def process_document(
        self,
        db: AsyncSession,
        document: Document,
        content: str,
    ) -> int:
        """
        Process a document: chunk, embed, and store.
        
        Returns:
            Number of chunks created
        """
        import asyncio
        
        # Chunk the content (lightweight operation, can run directly)
        chunks = self.chunk_text(content)
        
        # Generate embeddings in thread pool to avoid blocking
        embeddings = await asyncio.to_thread(
            lambda: self.generate_embeddings(chunks)
        )

        # Create chunk records
        chunk_records = []
        for i, (chunk_text, embedding) in enumerate(zip(chunks, embeddings)):
            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=i,
                content=chunk_text,
                token_count=len(chunk_text) // 4,  # Rough estimate
                embedding=embedding,
                chunk_metadata=json.dumps({"source": document.filename, "index": i}),
            )
            chunk_records.append(chunk)
            db.add(chunk)

        # Update document
        document.chunk_count = len(chunks)
        document.is_processed = True

        await db.flush()

        logger.info(
            "Processed document",
            document_id=str(document.id),
            filename=document.filename,
            chunks_created=len(chunks),
        )

        return len(chunks)


# Singleton instance
_rag_service: Optional[RAGService] = None


def get_rag_service() -> RAGService:
    """Get RAG service instance."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
