"""
Document API endpoints for BOT GPT.
Handles document upload and management for RAG.
"""

import hashlib
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db import get_db
from app.models import Document, DocumentChunk
from app.schemas import DocumentChunkResponse, DocumentCreate, DocumentResponse, ErrorResponse
from app.services import get_rag_service

logger = get_logger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])


# Dependency to get user_id (simplified - in production, extract from JWT)
async def get_current_user_id() -> UUID:
    """Get current user ID."""
    return UUID("00000000-0000-0000-0000-000000000001")


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def upload_document(
    data: DocumentCreate,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Upload a document for RAG.
    
    The document will be chunked and embedded for retrieval.
    
    - **filename**: The document filename
    - **content**: The document content (text or base64 encoded)
    """
    try:
        # Determine file type from filename
        file_type = data.filename.split(".")[-1].lower() if "." in data.filename else "txt"
        
        # Calculate content hash
        content_hash = hashlib.sha256(data.content.encode()).hexdigest()
        
        # Check for duplicate
        existing = await db.execute(
            select(Document).where(
                Document.user_id == user_id,
                Document.content_hash == content_hash,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "Document already exists", "code": "DUPLICATE"},
            )
        
        # Create document
        document = Document(
            user_id=user_id,
            filename=data.filename,
            file_type=file_type,
            file_size=len(data.content),
            content_hash=content_hash,
            raw_content=data.content,
        )
        db.add(document)
        await db.flush()
        
        # Process document (chunk and embed)
        rag_service = get_rag_service()
        chunk_count = await rag_service.process_document(db, document, data.content)
        
        logger.info(
            "Uploaded document",
            document_id=str(document.id),
            filename=data.filename,
            chunks=chunk_count,
        )
        
        return DocumentResponse.model_validate(document)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error uploading document", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to upload document", "code": "INTERNAL_ERROR"},
        )


@router.get(
    "",
    response_model=List[DocumentResponse],
    responses={500: {"model": ErrorResponse}},
)
async def list_documents(
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    List all documents for the current user.
    """
    try:
        result = await db.execute(
            select(Document)
            .where(Document.user_id == user_id)
            .order_by(Document.created_at.desc())
        )
        documents = result.scalars().all()
        
        return [DocumentResponse.model_validate(doc) for doc in documents]
        
    except Exception as e:
        logger.error("Error listing documents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to list documents", "code": "INTERNAL_ERROR"},
        )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def get_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Get a document by ID.
    """
    try:
        result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Document not found", "code": "NOT_FOUND"},
            )
        
        return DocumentResponse.model_validate(document)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting document", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to get document", "code": "INTERNAL_ERROR"},
        )


@router.get(
    "/{document_id}/chunks",
    response_model=List[DocumentChunkResponse],
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def get_document_chunks(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Get all chunks for a document.
    """
    try:
        # Verify document ownership
        doc_result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        if not doc_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Document not found", "code": "NOT_FOUND"},
            )
        
        # Get chunks
        result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        )
        chunks = result.scalars().all()
        
        return [DocumentChunkResponse.model_validate(chunk) for chunk in chunks]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting document chunks", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to get document chunks", "code": "INTERNAL_ERROR"},
        )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Delete a document and all its chunks.
    """
    try:
        result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Document not found", "code": "NOT_FOUND"},
            )
        
        await db.delete(document)
        
        logger.info("Deleted document", document_id=str(document_id))
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting document", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to delete document", "code": "INTERNAL_ERROR"},
        )
