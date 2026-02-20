"""
BOT GPT Backend - Main Application Entry Point

A production-grade conversational AI backend supporting:
- Open chat mode (general conversation)
- RAG mode (document-grounded conversation)
- Multiple LLM providers (Groq, OpenAI, Ollama)
- Context management and token optimization
- Conversation persistence
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.db import close_db, close_redis, init_db
from app.schemas import ErrorResponse, ValidationErrorResponse

# Initialize logging
setup_logging()
logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Application lifespan handler."""
    # Startup
    logger.info(
        "Starting BOT GPT Backend",
        version=settings.app_version,
        llm_provider=settings.llm_provider,
    )
    
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        # Continue anyway - might be using external managed DB
    
    yield
    
    # Shutdown
    logger.info("Shutting down BOT GPT Backend")
    await close_db()
    await close_redis()


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="""
    BOT GPT - A production-grade conversational AI backend.
    
    ## Features
    
    - **Open Chat**: General conversation with LLM
    - **RAG Mode**: Document-grounded conversations
    - **Context Management**: Smart token optimization
    - **Multi-Provider**: Support for Groq, OpenAI, Ollama
    
    ## API Overview
    
    - `POST /api/v1/conversations` - Start a new conversation
    - `GET /api/v1/conversations` - List your conversations
    - `GET /api/v1/conversations/{id}` - Get conversation details
    - `POST /api/v1/conversations/{id}/messages` - Add a message
    - `DELETE /api/v1/conversations/{id}` - Delete a conversation
    - `POST /api/v1/documents` - Upload a document for RAG
    """,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle validation errors."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ValidationErrorResponse(
            error="Validation Error",
            detail=errors,
            code="VALIDATION_ERROR",
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def generic_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.error(
        "Unhandled exception",
        error=str(exc),
        path=request.url.path,
        method=request.method,
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="Internal Server Error",
            detail="An unexpected error occurred",
            code="INTERNAL_ERROR",
        ).model_dump(),
    )


# Include API router
app.include_router(api_router)


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
