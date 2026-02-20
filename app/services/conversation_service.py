"""
Conversation service for BOT GPT.
Handles conversation CRUD operations and message processing.
"""

from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db import CacheManager, conversation_context_key, user_conversations_key
from app.models import (
    Conversation,
    ConversationMode,
    ConversationStatus,
    Document,
    Message,
    MessageRole,
)
from app.schemas import (
    ChatResponse,
    ConversationCreate,
    ConversationCreatedResponse,
    ConversationResponse,
    ConversationSummary,
    ConversationUpdate,
    MessageResponse,
)
from app.services.context_service import ContextManager
from app.services.llm_service import BaseLLMProvider, LLMException, get_llm_provider
from app.services.rag_service import RAGService, get_rag_service

logger = get_logger(__name__)
settings = get_settings()


class ConversationService:
    """Service for managing conversations and messages."""

    def __init__(
        self,
        db: AsyncSession,
        llm_provider: Optional[BaseLLMProvider] = None,
        rag_service: Optional[RAGService] = None,
        cache_manager: Optional[CacheManager] = None,
    ):
        self.db = db
        self.llm = llm_provider or get_llm_provider()
        self.rag = rag_service or get_rag_service()
        self.cache = cache_manager
        self.context_manager = ContextManager(self.llm, cache_manager)

    async def create_conversation(
        self,
        user_id: UUID,
        data: ConversationCreate,
    ) -> ConversationCreatedResponse:
        """
        Create a new conversation with initial message.
        
        Args:
            user_id: The user's ID
            data: Conversation creation data
        
        Returns:
            Created conversation with first message and assistant response
        """
        # Create conversation
        conversation = Conversation(
            user_id=user_id,
            title=data.title,
            mode=ConversationMode(data.mode.value),
            system_prompt=data.system_prompt,
            model_used=settings.groq_model if settings.llm_provider == "groq" else settings.openai_model,
        )
        self.db.add(conversation)
        await self.db.flush()

        # Attach documents if RAG mode
        document_ids_for_rag = []
        if data.mode == ConversationMode.RAG and data.document_ids:
            # Verify documents exist and belong to user
            docs = await self.db.execute(
                select(Document.id).where(
                    Document.id.in_(data.document_ids),
                    Document.user_id == user_id,
                )
            )
            document_ids_for_rag = list(docs.scalars().all())
            
            # Insert into association table directly to avoid lazy loading issues
            from app.models.database import conversation_documents
            
            if document_ids_for_rag:
                await self.db.execute(
                    insert(conversation_documents).values([
                        {"conversation_id": conversation.id, "document_id": doc_id}
                        for doc_id in document_ids_for_rag
                    ])
                )
                await self.db.flush()

        # Create user message
        user_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=data.first_message,
            sequence_number=1,
        )
        self.db.add(user_message)
        await self.db.flush()

        # Generate assistant response
        assistant_response = await self._generate_response(
            conversation=conversation,
            messages=[user_message],
            user_message_content=data.first_message,
            document_ids=document_ids_for_rag,
        )

        # Create assistant message
        assistant_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=assistant_response.content,
            sequence_number=2,
            token_count=assistant_response.total_tokens,
            model_used=assistant_response.model,
            latency_ms=assistant_response.latency_ms,
        )
        self.db.add(assistant_message)

        # Update conversation totals
        conversation.total_tokens += assistant_response.total_tokens

        await self.db.flush()

        # Invalidate cache
        if self.cache:
            await self.cache.delete(user_conversations_key(str(user_id)))

        logger.info(
            "Created conversation",
            conversation_id=str(conversation.id),
            mode=conversation.mode.value,
        )

        return ConversationCreatedResponse(
            conversation_id=conversation.id,
            message=MessageResponse.model_validate(user_message),
            assistant_response=MessageResponse.model_validate(assistant_message),
        )

    async def get_conversation(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> Optional[ConversationResponse]:
        """Get a conversation by ID with all messages."""
        result = await self.db.execute(
            select(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.status != ConversationStatus.DELETED,
            )
            .options(selectinload(Conversation.messages))
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            return None

        return ConversationResponse(
            id=conversation.id,
            user_id=conversation.user_id,
            title=conversation.title,
            mode=conversation.mode,
            status=conversation.status,
            system_prompt=conversation.system_prompt,
            summary=conversation.summary,
            total_tokens=conversation.total_tokens,
            model_used=conversation.model_used,
            messages=[
                MessageResponse.model_validate(m)
                for m in sorted(conversation.messages, key=lambda x: x.sequence_number)
            ],
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )

    async def list_conversations(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
        include_archived: bool = False,
    ) -> Tuple[List[ConversationSummary], int]:
        """
        List conversations for a user with pagination.
        
        Returns:
            Tuple of (conversations, total_count)
        """
        # Build query
        status_filter = [ConversationStatus.ACTIVE]
        if include_archived:
            status_filter.append(ConversationStatus.ARCHIVED)

        # Get total count
        count_result = await self.db.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id,
                Conversation.status.in_(status_filter),
            )
        )
        total = count_result.scalar() or 0

        # Get conversations
        offset = (page - 1) * page_size
        result = await self.db.execute(
            select(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.status.in_(status_filter),
            )
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.updated_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        conversations = result.scalars().all()

        # Build summaries
        summaries = []
        for conv in conversations:
            # Get last message preview
            messages = sorted(conv.messages, key=lambda x: x.sequence_number, reverse=True)
            last_message = messages[0] if messages else None
            preview = (
                last_message.content[:100] + "..."
                if last_message and len(last_message.content) > 100
                else (last_message.content if last_message else None)
            )

            summaries.append(
                ConversationSummary(
                    id=conv.id,
                    title=conv.title,
                    mode=conv.mode,
                    status=conv.status,
                    total_tokens=conv.total_tokens,
                    message_count=len(conv.messages),
                    last_message_preview=preview,
                    created_at=conv.created_at,
                    updated_at=conv.updated_at,
                )
            )

        return summaries, total

    async def add_message(
        self,
        conversation_id: UUID,
        user_id: UUID,
        content: str,
    ) -> ChatResponse:
        """
        Add a new message to an existing conversation.
        
        Args:
            conversation_id: The conversation ID
            user_id: The user's ID
            content: The message content
        
        Returns:
            Chat response with both user and assistant messages
        """
        # Get conversation with messages
        result = await self.db.execute(
            select(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.status == ConversationStatus.ACTIVE,
            )
            .options(
                selectinload(Conversation.messages),
                selectinload(Conversation.documents),
            )
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            raise ValueError("Conversation not found or not accessible")

        # Get next sequence number
        max_seq = max((m.sequence_number for m in conversation.messages), default=0)

        # Create user message
        user_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=content,
            sequence_number=max_seq + 1,
        )
        self.db.add(user_message)
        await self.db.flush()

        # Generate assistant response
        messages = sorted(conversation.messages, key=lambda x: x.sequence_number)
        # Get document IDs from association table to avoid lazy loading
        document_ids_for_rag = []
        if conversation.mode == ConversationMode.RAG:
            from app.models.database import conversation_documents
            docs_result = await self.db.execute(
                select(conversation_documents.c.document_id).where(
                    conversation_documents.c.conversation_id == conversation.id
                )
            )
            document_ids_for_rag = list(docs_result.scalars().all())
        
        assistant_response = await self._generate_response(
            conversation=conversation,
            messages=messages + [user_message],
            user_message_content=content,
            document_ids=document_ids_for_rag,
        )

        # Create assistant message
        assistant_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=assistant_response.content,
            sequence_number=max_seq + 2,
            token_count=assistant_response.total_tokens,
            model_used=assistant_response.model,
            latency_ms=assistant_response.latency_ms,
        )
        self.db.add(assistant_message)

        # Update conversation
        conversation.total_tokens += assistant_response.total_tokens

        await self.db.flush()

        # Invalidate cache
        if self.cache:
            await self.context_manager.invalidate_cache(str(conversation_id))

        logger.info(
            "Added message to conversation",
            conversation_id=str(conversation_id),
            tokens_used=assistant_response.total_tokens,
        )

        return ChatResponse(
            conversation_id=conversation.id,
            user_message=MessageResponse.model_validate(user_message),
            assistant_message=MessageResponse.model_validate(assistant_message),
            tokens_used=assistant_response.total_tokens,
            model_used=assistant_response.model,
        )

    async def update_conversation(
        self,
        conversation_id: UUID,
        user_id: UUID,
        data: ConversationUpdate,
    ) -> Optional[ConversationResponse]:
        """Update a conversation's metadata."""
        result = await self.db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.status != ConversationStatus.DELETED,
            )
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            return None

        # Update fields
        if data.title is not None:
            conversation.title = data.title
        if data.status is not None:
            conversation.status = ConversationStatus(data.status.value)
        if data.system_prompt is not None:
            conversation.system_prompt = data.system_prompt

        await self.db.flush()

        return await self.get_conversation(conversation_id, user_id)

    async def delete_conversation(
        self,
        conversation_id: UUID,
        user_id: UUID,
        hard_delete: bool = False,
    ) -> bool:
        """
        Delete a conversation.
        
        Args:
            conversation_id: The conversation ID
            user_id: The user's ID
            hard_delete: If True, permanently delete. Otherwise, soft delete.
        
        Returns:
            True if deleted, False if not found
        """
        if hard_delete:
            # Hard delete - remove conversation and all messages
            result = await self.db.execute(
                delete(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
            deleted = result.rowcount > 0
        else:
            # Soft delete - update status
            result = await self.db.execute(
                update(Conversation)
                .where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
                .values(status=ConversationStatus.DELETED)
            )
            deleted = result.rowcount > 0

        if deleted:
            # Invalidate cache
            if self.cache:
                await self.cache.delete(user_conversations_key(str(user_id)))
                await self.context_manager.invalidate_cache(str(conversation_id))

            logger.info(
                "Deleted conversation",
                conversation_id=str(conversation_id),
                hard_delete=hard_delete,
            )

        return deleted

    async def _generate_response(
        self,
        conversation: Conversation,
        messages: List[Message],
        user_message_content: str,
        document_ids: Optional[List[UUID]] = None,
    ):
        """Generate LLM response with context management."""
        rag_context = None

        # Handle RAG mode
        if conversation.mode == ConversationMode.RAG and document_ids:
            retrieved = await self.rag.retrieve_relevant_chunks(
                self.db,
                user_message_content,
                document_ids,
            )
            if retrieved:
                chunks = [chunk.content for chunk, _ in retrieved]
                rag_context = await self.context_manager.build_rag_context(
                    user_message_content,
                    chunks,
                )

        # Build context
        context, token_count = await self.context_manager.build_context(
            messages=messages[:-1],  # Exclude current message (added in build_context)
            current_message=user_message_content,
            system_prompt=conversation.system_prompt,
            rag_context=rag_context,
            conversation_summary=conversation.summary,
        )

        # Build system prompt with RAG context
        system_prompt = conversation.system_prompt or "You are a helpful AI assistant."
        if rag_context:
            system_prompt = f"{system_prompt}\n\n{rag_context}"

        # Generate response
        try:
            response = await self.llm.generate(
                messages=context,
                system_prompt=system_prompt,
            )
            return response
        except LLMException as e:
            logger.error("LLM generation failed", error=str(e))
            raise


async def get_conversation_service(
    db: AsyncSession,
    cache: Optional[CacheManager] = None,
) -> ConversationService:
    """Get conversation service instance."""
    return ConversationService(db, cache_manager=cache)
