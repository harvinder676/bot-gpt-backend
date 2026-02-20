"""
Core configuration settings for BOT GPT Backend.
Uses pydantic-settings for environment variable management.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="BOT GPT", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    secret_key: str = Field(
        default="development-secret-key-change-in-production",
        description="Secret key for JWT encoding",
    )

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://botgpt:password@localhost:5432/botgpt",
        description="PostgreSQL connection URL",
    )
    database_pool_size: int = Field(default=10, description="Database pool size")
    database_max_overflow: int = Field(
        default=20, description="Database max overflow connections"
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0", description="Redis connection URL"
    )
    redis_ttl_seconds: int = Field(
        default=3600, description="Redis cache TTL in seconds"
    )

    # LLM Configuration
    llm_provider: Literal["groq", "openai", "ollama", "gemini"] = Field(
        default="groq", description="LLM provider to use"
    )
    groq_api_key: str = Field(default="", description="Groq API key")
    groq_model: str = Field(
        default="llama-3.1-70b-versatile", description="Groq model name"
    )
    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_model: str = Field(default="gpt-4", description="OpenAI model name")
    gemini_api_key: str = Field(default="", description="Google Gemini API key")
    gemini_model: str = Field(default="gemini-1.5-flash", description="Gemini model name")

    # Token Management
    max_context_tokens: int = Field(
        default=4096, description="Maximum context window tokens"
    )
    max_response_tokens: int = Field(
        default=1024, description="Maximum response tokens"
    )
    context_window_size: int = Field(
        default=10, description="Number of messages to include in context"
    )

    # RAG Configuration
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2", description="Sentence transformer model"
    )
    rag_chunk_size: int = Field(default=500, description="Document chunk size")
    rag_chunk_overlap: int = Field(
        default=50, description="Overlap between document chunks"
    )
    rag_top_k: int = Field(default=3, description="Number of chunks to retrieve")

    # Rate Limiting
    rate_limit_requests: int = Field(
        default=100, description="Rate limit requests per window"
    )
    rate_limit_window_seconds: int = Field(
        default=60, description="Rate limit window in seconds"
    )

    # Logging
    log_level: str = Field(default="INFO", description="Log level")
    log_format: Literal["json", "text"] = Field(
        default="json", description="Log format"
    )


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
