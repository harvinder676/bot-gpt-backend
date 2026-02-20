"""
Context management service for BOT GPT.
Handles conversation context construction, token management, and summarization.
"""

from typing import List, Optional, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db import CacheManager, conversation_context_key, conversation_summary_key
from app.models import Message, MessageRole
from app.schemas import MessageInContext
from app.services.llm_service import BaseLLMProvider, LLMException

logger = get_logger(__name__)
settings = get_settings()


class ContextManager:
    """
    Manages conversation context for LLM calls.
    
    Implements strategies for:
    - Sliding window context
    - Token limit management
    - Context summarization
    - RAG context injection
    """

    def __init__(
        self,
        llm_provider: BaseLLMProvider,
        cache_manager: Optional[CacheManager] = None,
    ):
        self.llm = llm_provider
        self.cache = cache_manager
        self.max_context_tokens = settings.max_context_tokens
        self.context_window_size = settings.context_window_size

    async def build_context(
        self,
        messages: List[Message],
        current_message: str,
        system_prompt: Optional[str] = None,
        rag_context: Optional[str] = None,
        conversation_summary: Optional[str] = None,
    ) -> Tuple[List[MessageInContext], int]:
        """
        Build context for LLM call with token management.
        
        Returns:
            Tuple of (context messages, total token count)
        """
        context: List[MessageInContext] = []
        total_tokens = 0

        # Add system prompt tokens
        if system_prompt:
            system_tokens = await self.llm.count_tokens(system_prompt)
            total_tokens += system_tokens

        # Add RAG context if provided
        if rag_context:
            rag_tokens = await self.llm.count_tokens(rag_context)
            total_tokens += rag_tokens

        # Add current message tokens
        current_tokens = await self.llm.count_tokens(current_message)
        total_tokens += current_tokens

        # Reserve tokens for response
        available_tokens = self.max_context_tokens - settings.max_response_tokens - total_tokens

        # Strategy 1: Use summary if available and context is large
        if conversation_summary and len(messages) > self.context_window_size * 2:
            summary_tokens = await self.llm.count_tokens(conversation_summary)
            if summary_tokens < available_tokens // 2:
                context.append(
                    MessageInContext(
                        role="system",
                        content=f"Previous conversation summary: {conversation_summary}",
                    )
                )
                available_tokens -= summary_tokens
                logger.info("Using conversation summary for context compression")

        # Strategy 2: Sliding window - take most recent messages
        messages_to_include = []
        running_tokens = 0

        # Process messages from newest to oldest
        for msg in reversed(messages[-self.context_window_size * 2:]):
            msg_tokens = await self.llm.count_tokens(msg.content)
            
            if running_tokens + msg_tokens > available_tokens:
                logger.info(
                    "Token limit reached, truncating context",
                    included_messages=len(messages_to_include),
                    total_messages=len(messages),
                )
                break
            
            messages_to_include.insert(0, msg)
            running_tokens += msg_tokens

        # Convert to MessageInContext
        for msg in messages_to_include:
            context.append(
                MessageInContext(
                    role=msg.role.value,
                    content=msg.content,
                )
            )

        # Add current user message
        context.append(MessageInContext(role="user", content=current_message))

        return context, total_tokens + running_tokens

    async def build_rag_context(
        self,
        query: str,
        retrieved_chunks: List[str],
        max_chunk_tokens: Optional[int] = None,
    ) -> str:
        """
        Build RAG context from retrieved document chunks.
        
        Args:
            query: The user's query
            retrieved_chunks: List of relevant document chunks
            max_chunk_tokens: Maximum tokens to use for chunks
        
        Returns:
            Formatted RAG context string
        """
        if not retrieved_chunks:
            return ""

        max_tokens = max_chunk_tokens or (self.max_context_tokens // 3)
        
        # Build context with chunks
        context_parts = ["Relevant context from documents:"]
        current_tokens = await self.llm.count_tokens(context_parts[0])

        for i, chunk in enumerate(retrieved_chunks, 1):
            chunk_text = f"\n[Document {i}]: {chunk}"
            chunk_tokens = await self.llm.count_tokens(chunk_text)
            
            if current_tokens + chunk_tokens > max_tokens:
                logger.info(
                    "RAG context token limit reached",
                    chunks_included=i - 1,
                    total_chunks=len(retrieved_chunks),
                )
                break
            
            context_parts.append(chunk_text)
            current_tokens += chunk_tokens

        return "\n".join(context_parts)

    async def generate_summary(
        self,
        messages: List[Message],
        existing_summary: Optional[str] = None,
    ) -> str:
        """
        Generate a summary of the conversation for context compression.
        
        This is used when conversation history exceeds token limits.
        """
        if len(messages) < self.context_window_size:
            return ""

        # Build summary prompt
        summary_prompt = """You are a helpful assistant that summarizes conversations.
        Create a concise summary of the key points, decisions, and important context 
        from the conversation. Focus on information that would be useful for 
        continuing the conversation."""

        # Take older messages not in the sliding window
        messages_to_summarize = messages[:-self.context_window_size]
        
        if not messages_to_summarize:
            return existing_summary or ""

        # Build context for summarization
        context_text = []
        if existing_summary:
            context_text.append(f"Previous summary: {existing_summary}")
        
        for msg in messages_to_summarize:
            context_text.append(f"{msg.role.value}: {msg.content}")

        summary_request = "\n".join(context_text)
        summary_request += "\n\nPlease provide an updated summary:"

        try:
            response = await self.llm.generate(
                messages=[MessageInContext(role="user", content=summary_request)],
                system_prompt=summary_prompt,
                max_tokens=500,
                temperature=0.3,  # Lower temperature for more consistent summaries
            )
            return response.content
        except LLMException as e:
            logger.error("Failed to generate summary", error=str(e))
            return existing_summary or ""

    async def should_summarize(self, messages: List[Message]) -> bool:
        """
        Determine if conversation should be summarized.
        
        Returns True if:
        - Message count exceeds threshold
        - Estimated tokens exceed limit
        """
        if len(messages) < self.context_window_size * 2:
            return False

        # Estimate total tokens
        total_tokens = 0
        for msg in messages:
            total_tokens += await self.llm.count_tokens(msg.content)

        return total_tokens > self.max_context_tokens * 0.7

    async def get_cached_context(self, conversation_id: str) -> Optional[List[dict]]:
        """Get cached conversation context."""
        if not self.cache:
            return None
        
        key = conversation_context_key(conversation_id)
        return await self.cache.get(key)

    async def cache_context(
        self,
        conversation_id: str,
        context: List[MessageInContext],
    ) -> None:
        """Cache conversation context."""
        if not self.cache:
            return
        
        key = conversation_context_key(conversation_id)
        context_data = [{"role": m.role, "content": m.content} for m in context]
        await self.cache.set(key, context_data, ttl=300)  # 5 minute TTL

    async def invalidate_cache(self, conversation_id: str) -> None:
        """Invalidate cached context for a conversation."""
        if not self.cache:
            return
        
        await self.cache.delete(conversation_context_key(conversation_id))
        await self.cache.delete(conversation_summary_key(conversation_id))
