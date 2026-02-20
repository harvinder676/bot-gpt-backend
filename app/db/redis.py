"""
Redis cache management for BOT GPT.
Provides caching for conversation context and frequently accessed data.
"""

import json
from typing import Any, Optional

import redis.asyncio as redis

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# Redis client
_redis_client: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """Get Redis client instance."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def close_redis() -> None:
    """Close Redis connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis connection closed")


async def check_redis_connection() -> bool:
    """Check if Redis connection is healthy."""
    try:
        client = await get_redis()
        await client.ping()
        return True
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        return False


class CacheManager:
    """Cache manager for handling Redis operations."""

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.default_ttl = settings.redis_ttl_seconds

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        try:
            value = await self.redis.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error("Cache get error", key=key, error=str(e))
            return None

    async def set(
        self, key: str, value: Any, ttl: Optional[int] = None
    ) -> bool:
        """Set value in cache."""
        try:
            ttl = ttl or self.default_ttl
            await self.redis.setex(key, ttl, json.dumps(value))
            return True
        except Exception as e:
            logger.error("Cache set error", key=key, error=str(e))
            return False

    async def delete(self, key: str) -> bool:
        """Delete value from cache."""
        try:
            await self.redis.delete(key)
            return True
        except Exception as e:
            logger.error("Cache delete error", key=key, error=str(e))
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching pattern."""
        try:
            keys = await self.redis.keys(pattern)
            if keys:
                return await self.redis.delete(*keys)
            return 0
        except Exception as e:
            logger.error("Cache delete pattern error", pattern=pattern, error=str(e))
            return 0

    async def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        try:
            return await self.redis.exists(key) > 0
        except Exception as e:
            logger.error("Cache exists error", key=key, error=str(e))
            return False


async def get_cache_manager() -> CacheManager:
    """Get cache manager instance."""
    client = await get_redis()
    return CacheManager(client)


# Cache key generators
def conversation_context_key(conversation_id: str) -> str:
    """Generate cache key for conversation context."""
    return f"conv:context:{conversation_id}"


def conversation_summary_key(conversation_id: str) -> str:
    """Generate cache key for conversation summary."""
    return f"conv:summary:{conversation_id}"


def user_conversations_key(user_id: str) -> str:
    """Generate cache key for user's conversations list."""
    return f"user:conversations:{user_id}"


def document_chunks_key(document_id: str) -> str:
    """Generate cache key for document chunks."""
    return f"doc:chunks:{document_id}"
