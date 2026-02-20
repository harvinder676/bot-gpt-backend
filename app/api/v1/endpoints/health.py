"""
Health check endpoint for BOT GPT.
"""

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db import check_db_connection, check_redis_connection
from app.schemas import HealthResponse
from app.services import get_llm_provider

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    
    Returns the status of the application and its dependencies.
    """
    # Check database
    db_healthy = await check_db_connection()
    db_status = "healthy" if db_healthy else "unhealthy"
    
    # Check Redis
    redis_healthy = await check_redis_connection()
    redis_status = "healthy" if redis_healthy else "unhealthy"
    
    # Overall status
    overall_status = "healthy" if db_healthy and redis_healthy else "degraded"
    
    return HealthResponse(
        status=overall_status,
        version=settings.app_version,
        database=db_status,
        redis=redis_status,
        llm_provider=settings.llm_provider,
    )


@router.get("/health/llm")
async def llm_health_check():
    """
    LLM provider health check.
    
    Tests connectivity to the configured LLM provider.
    """
    try:
        provider = get_llm_provider()
        healthy = await provider.health_check()
        
        return {
            "status": "healthy" if healthy else "unhealthy",
            "provider": settings.llm_provider,
            "model": settings.groq_model if settings.llm_provider == "groq" else settings.openai_model,
        }
    except Exception as e:
        logger.error("LLM health check failed", error=str(e))
        return {
            "status": "unhealthy",
            "provider": settings.llm_provider,
            "error": str(e),
        }
