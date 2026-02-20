"""API v1 endpoints initialization."""

from app.api.v1.endpoints.conversations import router as conversations_router
from app.api.v1.endpoints.documents import router as documents_router
from app.api.v1.endpoints.health import router as health_router

__all__ = ["conversations_router", "documents_router", "health_router"]
