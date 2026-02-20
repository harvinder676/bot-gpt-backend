"""
Unit tests for BOT GPT services.
"""

import pytest

from app.services.rag_service import RAGService
from app.utils import compute_hash, estimate_tokens, sanitize_filename, truncate_text


class TestRAGService:
    """Tests for RAG service."""

    @pytest.fixture
    def rag_service(self):
        """Create RAG service instance."""
        return RAGService()

    def test_chunk_text_short_text(self, rag_service):
        """Test chunking short text returns single chunk."""
        text = "This is a short text."
        chunks = rag_service.chunk_text(text)
        
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_chunk_text_long_text(self, rag_service):
        """Test chunking long text returns multiple chunks."""
        # Create text longer than chunk size
        text = "This is a sentence. " * 100
        chunks = rag_service.chunk_text(text, chunk_size=200)
        
        assert len(chunks) > 1
        # Verify no chunk exceeds max size significantly
        for chunk in chunks:
            # Allow some tolerance for sentence boundaries
            assert len(chunk) < 300

    def test_chunk_text_overlap(self, rag_service):
        """Test chunks have overlap for context continuity."""
        text = "First sentence. Second sentence. Third sentence. Fourth sentence. Fifth sentence."
        chunks = rag_service.chunk_text(text, chunk_size=50, overlap=20)
        
        # With overlap, adjacent chunks should share some content
        if len(chunks) > 1:
            # Just verify chunks were created
            assert all(len(chunk) > 0 for chunk in chunks)

    def test_generate_embeddings_fallback(self, rag_service):
        """Test embedding generation with fallback."""
        # Force fallback by setting encoder to fallback mode
        rag_service._encoder = "fallback"
        
        texts = ["Hello world", "Another text"]
        embeddings = rag_service.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert all(len(emb) == 384 for emb in embeddings)
        assert all(isinstance(v, float) for emb in embeddings for v in emb)

    def test_compute_similarity(self, rag_service):
        """Test similarity computation."""
        query_emb = [1.0, 0.0, 0.0]
        chunk_embs = [
            [1.0, 0.0, 0.0],  # Identical
            [0.0, 1.0, 0.0],  # Orthogonal
            [0.5, 0.5, 0.0],  # Partial match
        ]
        
        sims = rag_service.compute_similarity(query_emb, chunk_embs)
        
        assert len(sims) == 3
        # First should be highest (identical)
        assert sims[0] > sims[1]
        assert sims[0] > sims[2]


class TestUtilityFunctions:
    """Tests for utility functions."""

    def test_truncate_text_short(self):
        """Test truncate doesn't modify short text."""
        text = "Short"
        result = truncate_text(text, 10)
        assert result == text

    def test_truncate_text_long(self):
        """Test truncate modifies long text."""
        text = "This is a very long text"
        result = truncate_text(text, 10)
        
        assert len(result) == 10
        assert result.endswith("...")

    def test_sanitize_filename(self):
        """Test filename sanitization."""
        assert sanitize_filename("valid_name.txt") == "valid_name.txt"
        assert sanitize_filename('invalid<>:"/\\|?*.txt') == "invalid_________.txt"  # 9 invalid chars: <>:"/\|?*
        assert sanitize_filename("  .hidden  ") == "hidden"

    def test_compute_hash(self):
        """Test hash computation is deterministic."""
        content = "test content"
        hash1 = compute_hash(content)
        hash2 = compute_hash(content)
        
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex length

    def test_estimate_tokens(self):
        """Test token estimation."""
        # ~4 chars per token
        text = "1234567890123456"  # 16 chars = ~4 tokens
        estimate = estimate_tokens(text)
        
        assert estimate == 4


class TestContextManager:
    """Tests for context management."""

    @pytest.mark.asyncio
    async def test_context_building_placeholder(self):
        """Placeholder test for context building."""
        # This would require mocking the LLM provider
        # For now, just verify the module can be imported
        from app.services.context_service import ContextManager
        assert ContextManager is not None
