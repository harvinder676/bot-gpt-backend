"""API v1 router initialization."""

from fastapi import APIRouter

from app.api.v1.endpoints import conversations_router, documents_router, health_router

api_router = APIRouter(prefix="/api/v1")

# Include routers
api_router.include_router(health_router)
api_router.include_router(conversations_router)
api_router.include_router(documents_router)
