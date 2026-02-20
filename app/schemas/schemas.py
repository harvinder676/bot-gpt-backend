"""
Pydantic schemas for request/response validation.
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Enums
class MessageRole(str, Enum):
    """Role of a message in a conversation."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ConversationMode(str, Enum):
    """Mode of a conversation."""

    OPEN = "open"
    RAG = "rag"


class ConversationStatus(str, Enum):
    """Status of a conversation."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


# Base schemas
class BaseSchema(BaseModel):
    """Base schema with common configuration."""

    model_config = ConfigDict(from_attributes=True)


# User schemas
class UserCreate(BaseModel):
    """Schema for creating a user."""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8)


class UserUpdate(BaseModel):
    """Schema for updating a user."""

    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=100)


class UserResponse(BaseSchema):
    """Schema for user response."""

    id: UUID
    email: str
    username: str
    is_active: bool
    created_at: datetime


# Message schemas
class MessageCreate(BaseModel):
    """Schema for creating a message."""

    content: str = Field(..., min_length=1, max_length=50000)


class MessageResponse(BaseSchema):
    """Schema for message response."""

    id: UUID
    conversation_id: UUID
    role: MessageRole
    content: str
    sequence_number: int
    token_count: int
    created_at: datetime


class MessageInContext(BaseModel):
    """Schema for message in LLM context."""

    role: str
    content: str


# Conversation schemas
class ConversationCreate(BaseModel):
    """Schema for creating a conversation."""

    first_message: str = Field(..., min_length=1, max_length=50000)
    title: Optional[str] = Field(None, max_length=255)
    mode: ConversationMode = ConversationMode.OPEN
    system_prompt: Optional[str] = Field(None, max_length=10000)
    document_ids: Optional[List[UUID]] = None


class ConversationUpdate(BaseModel):
    """Schema for updating a conversation."""

    title: Optional[str] = Field(None, max_length=255)
    status: Optional[ConversationStatus] = None
    system_prompt: Optional[str] = Field(None, max_length=10000)


class ConversationSummary(BaseSchema):
    """Schema for conversation list response (summary)."""

    id: UUID
    title: Optional[str]
    mode: ConversationMode
    status: ConversationStatus
    total_tokens: int
    message_count: int
    last_message_preview: Optional[str]
    created_at: datetime
    updated_at: datetime


class ConversationResponse(BaseSchema):
    """Schema for full conversation response."""

    id: UUID
    user_id: UUID
    title: Optional[str]
    mode: ConversationMode
    status: ConversationStatus
    system_prompt: Optional[str]
    summary: Optional[str]
    total_tokens: int
    model_used: Optional[str]
    messages: List[MessageResponse]
    created_at: datetime
    updated_at: datetime


class ConversationCreatedResponse(BaseSchema):
    """Schema for conversation creation response."""

    conversation_id: UUID
    message: MessageResponse
    assistant_response: MessageResponse


# Chat schemas
class ChatRequest(BaseModel):
    """Schema for sending a chat message."""

    message: str = Field(..., min_length=1, max_length=50000)


class ChatResponse(BaseModel):
    """Schema for chat response."""

    conversation_id: UUID
    user_message: MessageResponse
    assistant_message: MessageResponse
    tokens_used: int
    model_used: str


# Document schemas
class DocumentCreate(BaseModel):
    """Schema for document upload."""

    filename: str = Field(..., max_length=255)
    content: str  # Base64 encoded content or raw text


class DocumentResponse(BaseSchema):
    """Schema for document response."""

    id: UUID
    filename: str
    file_type: str
    file_size: int
    chunk_count: int
    is_processed: bool
    created_at: datetime


class DocumentChunkResponse(BaseSchema):
    """Schema for document chunk response."""

    id: UUID
    document_id: UUID
    chunk_index: int
    content: str
    token_count: int


# RAG schemas
class RAGContext(BaseModel):
    """Schema for RAG context."""

    document_id: UUID
    chunk_ids: List[UUID]
    chunks: List[str]
    relevance_scores: List[float]


# Pagination schemas
class PaginationParams(BaseModel):
    """Schema for pagination parameters."""

    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class PaginatedResponse(BaseModel):
    """Schema for paginated response."""

    items: List
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_previous: bool


# Error schemas
class ErrorResponse(BaseModel):
    """Schema for error response."""

    error: str
    detail: Optional[str] = None
    code: str


class ValidationErrorResponse(BaseModel):
    """Schema for validation error response."""

    error: str = "Validation Error"
    detail: List[dict]
    code: str = "VALIDATION_ERROR"


# Health check
class HealthResponse(BaseModel):
    """Schema for health check response."""

    status: str
    version: str
    database: str
    redis: str
    llm_provider: str
