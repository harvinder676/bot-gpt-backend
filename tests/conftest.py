"""
Pytest configuration and fixtures for BOT GPT tests.
"""

import asyncio
import os
from typing import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.main import app
from app.models.database import Base

# Use SQLite for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Override settings for testing
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["LLM_PROVIDER"] = "groq"
os.environ["GROQ_API_KEY"] = "test-api-key"


# Create test engine
test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    future=True,
)

test_session_factory = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh database session for each test."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async with test_session_factory() as session:
        yield session
        await session.rollback()
    
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create test client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def test_user_id():
    """Generate a test user ID."""
    return uuid4()


@pytest.fixture
def sample_conversation_data():
    """Sample data for creating a conversation."""
    return {
        "first_message": "Hello, how can you help me today?",
        "title": "Test Conversation",
        "mode": "open",
    }


@pytest.fixture
def sample_document_data():
    """Sample data for creating a document."""
    return {
        "filename": "test_document.txt",
        "content": "This is a test document with some content for RAG testing. "
                   "It contains multiple sentences that can be chunked. "
                   "The chunking algorithm should split this appropriately. "
                   "Each chunk will be embedded for semantic search.",
    }


@pytest.fixture
def sample_rag_conversation_data(sample_document_data):
    """Sample data for creating a RAG conversation."""
    return {
        "first_message": "What is in the document?",
        "title": "RAG Test Conversation",
        "mode": "rag",
    }
