"""
Conversation API endpoints for BOT GPT.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db import get_cache_manager, get_db
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationCreatedResponse,
    ConversationResponse,
    ConversationSummary,
    ConversationUpdate,
    ErrorResponse,
    PaginatedResponse,
)
from app.services import LLMException, get_conversation_service

logger = get_logger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])


# Dependency to get user_id (simplified - in production, extract from JWT)
async def get_current_user_id() -> UUID:
    """
    Get current user ID.
    In production, this would extract user ID from JWT token.
    For demo purposes, using a fixed UUID.
    """
    # Demo user ID - replace with actual auth in production
    return UUID("00000000-0000-0000-0000-000000000001")


@router.post(
    "",
    response_model=ConversationCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def create_conversation(
    data: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create a new conversation with the first message.
    
    - **first_message**: The initial message to start the conversation
    - **title**: Optional title for the conversation
    - **mode**: 'open' for general chat, 'rag' for document-grounded chat
    - **system_prompt**: Optional custom system prompt
    - **document_ids**: List of document IDs for RAG mode
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        result = await service.create_conversation(user_id, data)
        return result
    except LLMException as e:
        logger.error("LLM error creating conversation", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": e.message, "code": e.code},
        )
    except Exception as e:
        logger.error("Error creating conversation", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to create conversation", "code": "INTERNAL_ERROR"},
        )


@router.get(
    "",
    response_model=PaginatedResponse,
    responses={500: {"model": ErrorResponse}},
)
async def list_conversations(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    include_archived: bool = Query(False, description="Include archived conversations"),
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    List all conversations for the current user.
    
    Returns a paginated list of conversation summaries.
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        conversations, total = await service.list_conversations(
            user_id, page, page_size, include_archived
        )
        
        total_pages = (total + page_size - 1) // page_size
        
        return PaginatedResponse(
            items=conversations,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_previous=page > 1,
        )
    except Exception as e:
        logger.error("Error listing conversations", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to list conversations", "code": "INTERNAL_ERROR"},
        )


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def get_conversation(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Get a conversation by ID with full message history.
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        conversation = await service.get_conversation(conversation_id, user_id)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Conversation not found", "code": "NOT_FOUND"},
            )
        
        return conversation
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting conversation", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to get conversation", "code": "INTERNAL_ERROR"},
        )


@router.post(
    "/{conversation_id}/messages",
    response_model=ChatResponse,
    responses={
        404: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
async def add_message(
    conversation_id: UUID,
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Add a new message to an existing conversation.
    
    The assistant will generate a response automatically.
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        result = await service.add_message(conversation_id, user_id, data.message)
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": str(e), "code": "NOT_FOUND"},
        )
    except LLMException as e:
        logger.error("LLM error adding message", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": e.message, "code": e.code},
        )
    except Exception as e:
        logger.error("Error adding message", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to add message", "code": "INTERNAL_ERROR"},
        )


@router.patch(
    "/{conversation_id}",
    response_model=ConversationResponse,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def update_conversation(
    conversation_id: UUID,
    data: ConversationUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update a conversation's metadata (title, status, system prompt).
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        conversation = await service.update_conversation(conversation_id, user_id, data)
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Conversation not found", "code": "NOT_FOUND"},
            )
        
        return conversation
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating conversation", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to update conversation", "code": "INTERNAL_ERROR"},
        )


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def delete_conversation(
    conversation_id: UUID,
    hard_delete: bool = Query(False, description="Permanently delete instead of soft delete"),
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Delete a conversation and all its messages.
    
    By default, performs a soft delete (marks as deleted).
    Set hard_delete=true to permanently remove.
    """
    try:
        cache = await get_cache_manager()
        service = await get_conversation_service(db, cache)
        deleted = await service.delete_conversation(conversation_id, user_id, hard_delete)
        
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Conversation not found", "code": "NOT_FOUND"},
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting conversation", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to delete conversation", "code": "INTERNAL_ERROR"},
        )
