"""Database module initialization."""

from app.db.redis import (
    CacheManager,
    check_redis_connection,
    close_redis,
    conversation_context_key,
    conversation_summary_key,
    document_chunks_key,
    get_cache_manager,
    get_redis,
    user_conversations_key,
)
from app.db.session import (
    async_session_factory,
    check_db_connection,
    close_db,
    engine,
    get_db,
    get_db_context,
    init_db,
)

__all__ = [
    # Session
    "get_db",
    "get_db_context",
    "init_db",
    "close_db",
    "check_db_connection",
    "engine",
    "async_session_factory",
    # Redis
    "get_redis",
    "close_redis",
    "check_redis_connection",
    "CacheManager",
    "get_cache_manager",
    "conversation_context_key",
    "conversation_summary_key",
    "user_conversations_key",
    "document_chunks_key",
]
