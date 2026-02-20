"""
Unit tests for BOT GPT API endpoints.
"""

import pytest
from httpx import AsyncClient


class TestHealthEndpoint:
    """Tests for health check endpoint."""

    @pytest.mark.asyncio
    async def test_health_check(self, client: AsyncClient):
        """Test health check endpoint returns expected response."""
        response = await client.get("/api/v1/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "version" in data
        assert "database" in data
        assert "redis" in data
        assert "llm_provider" in data


class TestConversationEndpoints:
    """Tests for conversation endpoints."""

    @pytest.mark.asyncio
    async def test_create_conversation_validation_error(self, client: AsyncClient):
        """Test creating conversation with invalid data returns validation error."""
        # Missing required field
        response = await client.post(
            "/api/v1/conversations",
            json={"title": "Test"},  # Missing first_message
        )
        
        assert response.status_code == 422
        data = response.json()
        assert "error" in data

    @pytest.mark.asyncio
    async def test_list_conversations_empty(self, client: AsyncClient):
        """Test listing conversations returns empty list for new user."""
        response = await client.get("/api/v1/conversations")
        
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 0

    @pytest.mark.asyncio
    async def test_get_conversation_not_found(self, client: AsyncClient):
        """Test getting non-existent conversation returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000099"
        response = await client.get(f"/api/v1/conversations/{fake_id}")
        
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_delete_conversation_not_found(self, client: AsyncClient):
        """Test deleting non-existent conversation returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000099"
        response = await client.delete(f"/api/v1/conversations/{fake_id}")
        
        assert response.status_code == 404


class TestDocumentEndpoints:
    """Tests for document endpoints."""

    @pytest.mark.asyncio
    async def test_list_documents_empty(self, client: AsyncClient):
        """Test listing documents returns empty list for new user."""
        response = await client.get("/api/v1/documents")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    @pytest.mark.asyncio
    async def test_get_document_not_found(self, client: AsyncClient):
        """Test getting non-existent document returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000099"
        response = await client.get(f"/api/v1/documents/{fake_id}")
        
        assert response.status_code == 404


class TestRootEndpoint:
    """Tests for root endpoint."""

    @pytest.mark.asyncio
    async def test_root_endpoint(self, client: AsyncClient):
        """Test root endpoint returns API information."""
        response = await client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert "docs" in data
