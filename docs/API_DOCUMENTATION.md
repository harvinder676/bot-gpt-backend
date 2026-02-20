# BOT GPT API Documentation

## Overview

BOT GPT Backend is a production-grade conversational AI platform that supports:
- **Open Chat Mode**: General conversational AI without document context
- **RAG Mode**: Document-grounded conversations using Retrieval-Augmented Generation
- **Multiple LLM Providers**: Groq, OpenAI, Gemini, Ollama
- **Context Management**: Intelligent token and conversation history management
- **Document Processing**: Automatic chunking and embedding generation

**Base URL**: `http://localhost:8000`  
**API Version**: v1  
**Current Version**: 1.0.0

---

## Authentication

**Note**: The current implementation uses a demo user ID for simplicity. In production, this should be replaced with JWT-based authentication.

Default User ID: `00000000-0000-0000-0000-000000000001`

---

## API Endpoints

### 1. Health Checks

#### 1.1 System Health Check

**Endpoint**: `GET /api/v1/health`

**Description**: Check the overall health status of the API, including database, Redis, and LLM provider connectivity.

**Response**:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "healthy",
  "redis": "healthy",
  "llm_provider": "groq"
}
```

**Status Codes**:
- `200 OK`: System is healthy
- `503 Service Unavailable`: One or more components are degraded

---

#### 1.2 LLM Health Check

**Endpoint**: `GET /api/v1/health/llm`

**Description**: Check the health status specifically for the LLM provider.

**Response**:
```json
{
  "provider": "groq",
  "model": "llama-3.1-8b-instant",
  "status": "healthy",
  "latency_ms": 250
}
```

**Status Codes**:
- `200 OK`: LLM provider is accessible
- `503 Service Unavailable`: LLM provider is not available

---

### 2. Conversations

#### 2.1 Create Conversation

**Endpoint**: `POST /api/v1/conversations`

**Description**: Create a new conversation with the first message. Supports both Open Chat and RAG modes.

**Request Body**:
```json
{
  "first_message": "Hello! What is 2+2?",
  "mode": "open",
  "title": "Math Questions",
  "system_prompt": "You are a helpful math tutor.",
  "document_ids": []
}
```

**Parameters**:
- `first_message` (string, required): The initial message to start the conversation
- `mode` (string, required): `"open"` or `"rag"`
  - `open`: General conversation without document context
  - `rag`: Document-grounded conversation using specified documents
- `title` (string, optional): Custom title for the conversation
- `system_prompt` (string, optional): Custom system prompt to guide the LLM behavior
- `document_ids` (array, optional): List of document IDs for RAG mode

**Response** (201 Created):
```json
{
  "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
  "message": {
    "id": "d6c24cdc-165e-4ca0-8fb6-064187ab50f1",
    "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
    "role": "user",
    "content": "Hello! What is 2+2?",
    "sequence_number": 1,
    "token_count": 0,
    "created_at": "2026-02-19T09:38:43.000042Z"
  },
  "assistant_response": {
    "id": "b37c0757-4e94-450e-b931-47ff0d026e5e",
    "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
    "role": "assistant",
    "content": "2 + 2 = 4.",
    "sequence_number": 2,
    "token_count": 60,
    "created_at": "2026-02-19T09:38:43.000042Z"
  }
}
```

**Error Responses**:
- `400 Bad Request`: Invalid input data
- `503 Service Unavailable`: LLM provider is not available

**Example cURL**:
```bash
curl -X POST http://localhost:8000/api/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{
    "first_message": "Hello! What is 2+2?",
    "mode": "open"
  }'
```

---

#### 2.2 List Conversations

**Endpoint**: `GET /api/v1/conversations`

**Description**: Get a paginated list of all conversations for the current user.

**Query Parameters**:
- `page` (integer, optional, default: 1): Page number
- `page_size` (integer, optional, default: 20): Number of items per page
- `status` (string, optional): Filter by status (`active`, `archived`, `deleted`)

**Response** (200 OK):
```json
{
  "items": [
    {
      "id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
      "title": null,
      "mode": "open",
      "status": "active",
      "total_tokens": 60,
      "message_count": 2,
      "last_message_preview": "2 + 2 = 4.",
      "created_at": "2026-02-19T09:38:43.000042Z",
      "updated_at": "2026-02-19T09:38:43.000042Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1,
  "has_next": false,
  "has_previous": false
}
```

**Example cURL**:
```bash
curl -X GET "http://localhost:8000/api/v1/conversations?page=1&page_size=20"
```

---

#### 2.3 Get Conversation Detail

**Endpoint**: `GET /api/v1/conversations/{conversation_id}`

**Description**: Get full conversation details including all messages.

**Path Parameters**:
- `conversation_id` (UUID, required): The conversation ID

**Response** (200 OK):
```json
{
  "id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
  "user_id": "00000000-0000-0000-0000-000000000001",
  "title": null,
  "mode": "open",
  "status": "active",
  "system_prompt": null,
  "summary": null,
  "total_tokens": 145,
  "model_used": "llama-3.1-8b-instant",
  "messages": [
    {
      "id": "d6c24cdc-165e-4ca0-8fb6-064187ab50f1",
      "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
      "role": "user",
      "content": "Hello! What is 2+2?",
      "sequence_number": 1,
      "token_count": 0,
      "created_at": "2026-02-19T09:38:43.000042Z"
    },
    {
      "id": "b37c0757-4e94-450e-b931-47ff0d026e5e",
      "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
      "role": "assistant",
      "content": "2 + 2 = 4.",
      "sequence_number": 2,
      "token_count": 60,
      "created_at": "2026-02-19T09:38:43.000042Z"
    },
    {
      "id": "3e3de69c-2e28-4890-905f-3458b4722ec2",
      "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
      "role": "user",
      "content": "What about 5+5?",
      "sequence_number": 3,
      "token_count": 0,
      "created_at": "2026-02-19T09:40:08.220676Z"
    },
    {
      "id": "5eab2014-0138-47e0-8549-621c3cce24e2",
      "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
      "role": "assistant",
      "content": "5 + 5 = 10.",
      "sequence_number": 4,
      "token_count": 85,
      "created_at": "2026-02-19T09:40:08.220676Z"
    }
  ],
  "created_at": "2026-02-19T09:38:43.000042Z",
  "updated_at": "2026-02-19T09:40:08.220676Z"
}
```

**Error Responses**:
- `404 Not Found`: Conversation not found

**Example cURL**:
```bash
curl -X GET http://localhost:8000/api/v1/conversations/1ede7c86-4a06-4324-a582-ee91b9c22240
```

---

#### 2.4 Continue Conversation

**Endpoint**: `POST /api/v1/conversations/{conversation_id}/messages`

**Description**: Add a new message to an existing conversation and get the LLM response.

**Path Parameters**:
- `conversation_id` (UUID, required): The conversation ID

**Request Body**:
```json
{
  "message": "What about 5+5?"
}
```

**Response** (200 OK):
```json
{
  "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
  "user_message": {
    "id": "3e3de69c-2e28-4890-905f-3458b4722ec2",
    "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
    "role": "user",
    "content": "What about 5+5?",
    "sequence_number": 3,
    "token_count": 0,
    "created_at": "2026-02-19T09:40:08.220676Z"
  },
  "assistant_message": {
    "id": "5eab2014-0138-47e0-8549-621c3cce24e2",
    "conversation_id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
    "role": "assistant",
    "content": "5 + 5 = 10.",
    "sequence_number": 4,
    "token_count": 85,
    "created_at": "2026-02-19T09:40:08.220676Z"
  },
  "tokens_used": 85,
  "model_used": "llama-3.1-8b-instant"
}
```

**Error Responses**:
- `404 Not Found`: Conversation not found
- `503 Service Unavailable`: LLM provider is not available

**Example cURL**:
```bash
curl -X POST http://localhost:8000/api/v1/conversations/1ede7c86-4a06-4324-a582-ee91b9c22240/messages \
  -H "Content-Type: application/json" \
  -d '{"message": "What about 5+5?"}'
```

---

#### 2.5 Update Conversation

**Endpoint**: `PATCH /api/v1/conversations/{conversation_id}`

**Description**: Update conversation metadata like title or status.

**Path Parameters**:
- `conversation_id` (UUID, required): The conversation ID

**Request Body**:
```json
{
  "title": "Updated Title",
  "status": "archived"
}
```

**Parameters**:
- `title` (string, optional): New title for the conversation
- `status` (string, optional): New status (`active`, `archived`)
- `system_prompt` (string, optional): Updated system prompt

**Response** (200 OK):
```json
{
  "id": "1ede7c86-4a06-4324-a582-ee91b9c22240",
  "title": "Updated Title",
  "status": "archived",
  "updated_at": "2026-02-19T10:00:00.000000Z"
}
```

**Error Responses**:
- `404 Not Found`: Conversation not found

---

#### 2.6 Delete Conversation

**Endpoint**: `DELETE /api/v1/conversations/{conversation_id}`

**Description**: Delete a conversation and all its messages. By default, this is a soft delete (status changed to `deleted`). Use `?hard_delete=true` for permanent deletion.

**Path Parameters**:
- `conversation_id` (UUID, required): The conversation ID

**Query Parameters**:
- `hard_delete` (boolean, optional, default: false): Permanently delete the conversation

**Response** (204 No Content)

**Error Responses**:
- `404 Not Found`: Conversation not found

**Example cURL**:
```bash
curl -X DELETE http://localhost:8000/api/v1/conversations/1ede7c86-4a06-4324-a582-ee91b9c22240
```

---

### 3. Documents

#### 3.1 Upload Document

**Endpoint**: `POST /api/v1/documents`

**Description**: Upload a document for RAG. The document will be automatically chunked and embedded using the configured embedding model.

**Request Body**:
```json
{
  "filename": "python_guide.txt",
  "content": "Python is a high-level programming language. It was created by Guido van Rossum and first released in 1991..."
}
```

**Parameters**:
- `filename` (string, required): The document filename
- `content` (string, required): The document content as text

**Response** (201 Created):
```json
{
  "id": "06f69c75-2463-413e-bfd7-680b122d483a",
  "filename": "python_guide.txt",
  "file_type": "txt",
  "file_size": 276,
  "chunk_count": 1,
  "is_processed": true,
  "created_at": "2026-02-19T09:45:35.058024Z"
}
```

**Error Responses**:
- `400 Bad Request`: Duplicate document or invalid content
- `500 Internal Server Error`: Processing failed

**Example cURL**:
```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{
    "filename": "python_guide.txt",
    "content": "Python is a high-level programming language..."
  }'
```

---

#### 3.2 List Documents

**Endpoint**: `GET /api/v1/documents`

**Description**: Get a list of all uploaded documents for the current user.

**Response** (200 OK):
```json
[
  {
    "id": "06f69c75-2463-413e-bfd7-680b122d483a",
    "filename": "python_guide.txt",
    "file_type": "txt",
    "file_size": 276,
    "chunk_count": 1,
    "is_processed": true,
    "created_at": "2026-02-19T09:45:35.058024Z"
  },
  {
    "id": "dce8aaf4-e50d-490c-a49d-ef8e339e977a",
    "filename": "python.txt",
    "file_type": "txt",
    "file_size": 69,
    "chunk_count": 1,
    "is_processed": true,
    "created_at": "2026-02-19T09:53:32.498987Z"
  }
]
```

**Example cURL**:
```bash
curl -X GET http://localhost:8000/api/v1/documents
```

---

#### 3.3 Get Document Detail

**Endpoint**: `GET /api/v1/documents/{document_id}`

**Description**: Get detailed information about a specific document.

**Path Parameters**:
- `document_id` (UUID, required): The document ID

**Response** (200 OK):
```json
{
  "id": "06f69c75-2463-413e-bfd7-680b122d483a",
  "filename": "python_guide.txt",
  "file_type": "txt",
  "file_size": 276,
  "chunk_count": 1,
  "is_processed": true,
  "content_hash": "abc123...",
  "created_at": "2026-02-19T09:45:35.058024Z"
}
```

**Error Responses**:
- `404 Not Found`: Document not found

---

#### 3.4 Get Document Chunks

**Endpoint**: `GET /api/v1/documents/{document_id}/chunks`

**Description**: Get all chunks for a specific document, including their content and metadata.

**Path Parameters**:
- `document_id` (UUID, required): The document ID

**Response** (200 OK):
```json
[
  {
    "id": "9f40ac61-305d-473a-9e32-272d52160480",
    "document_id": "dce8aaf4-e50d-490c-a49d-ef8e339e977a",
    "chunk_index": 0,
    "content": "Python is a programming language created by Guido van Rossum in 1991.",
    "token_count": 17
  }
]
```

**Note**: Embeddings are stored but not returned in the response to reduce payload size.

**Example cURL**:
```bash
curl -X GET http://localhost:8000/api/v1/documents/dce8aaf4-e50d-490c-a49d-ef8e339e977a/chunks
```

---

#### 3.5 Delete Document

**Endpoint**: `DELETE /api/v1/documents/{document_id}`

**Description**: Delete a document and all its chunks.

**Path Parameters**:
- `document_id` (UUID, required): The document ID

**Response** (204 No Content)

**Error Responses**:
- `404 Not Found`: Document not found

**Example cURL**:
```bash
curl -X DELETE http://localhost:8000/api/v1/documents/dce8aaf4-e50d-490c-a49d-ef8e339e977a
```

---

## Error Responses

All error responses follow this format:

```json
{
  "error": "Error message",
  "code": "ERROR_CODE",
  "detail": []
}
```

### Common Error Codes

- `VALIDATION_ERROR`: Input validation failed
- `INTERNAL_ERROR`: Internal server error
- `LLM_ERROR`: LLM provider error
- `TOKEN_LIMIT_EXCEEDED`: Token limit exceeded
- `RATE_LIMIT_EXCEEDED`: Rate limit exceeded
- `DUPLICATE`: Duplicate resource
- `NOT_FOUND`: Resource not found

---

## Rate Limiting

**Current Implementation**: No rate limiting (configured but not enforced)

**Configuration** (from `.env`):
- `RATE_LIMIT_REQUESTS`: 100 requests per window
- `RATE_LIMIT_WINDOW_SECONDS`: 60 seconds

---

## Context Management

### Token Limits

The system automatically manages token limits to prevent exceeding the LLM context window:

- `MAX_CONTEXT_TOKENS`: 4096 (configurable)
- `MAX_RESPONSE_TOKENS`: 1024 (configurable)
- `CONTEXT_WINDOW_SIZE`: 10 messages (configurable)

### Strategies

1. **Sliding Window**: Only the most recent N messages are included
2. **Token Counting**: Messages are counted and truncated if they exceed limits
3. **Summarization**: (Future) Old messages can be summarized to save tokens

---

## LLM Providers

### Supported Providers

1. **Groq** (Default)
   - Model: `llama-3.1-8b-instant`
   - Fast inference, generous free tier

2. **OpenAI**
   - Model: `gpt-4o-mini` (configurable)
   - High quality responses

3. **Gemini**
   - Model: `gemini-2.0-flash` (configurable)
   - Google's latest model

4. **Ollama**
   - Model: `llama3` (configurable)
   - Local inference

### Configuration

Set in `.env`:
```env
LLM_PROVIDER=groq
GROQ_API_KEY=your-api-key
GROQ_MODEL=llama-3.1-8b-instant
```

---

## RAG (Retrieval-Augmented Generation)

### Document Processing Pipeline

1. **Upload**: Document is uploaded via API
2. **Chunking**: Document is split into chunks (500 tokens with 50 token overlap)
3. **Embedding**: Each chunk is embedded using `all-MiniLM-L6-v2`
4. **Storage**: Chunks and embeddings are stored in PostgreSQL
5. **Retrieval**: When a question is asked, relevant chunks are retrieved using similarity search
6. **Generation**: Retrieved chunks are added to the LLM context

### Configuration

```env
EMBEDDING_MODEL=all-MiniLM-L6-v2
RAG_CHUNK_SIZE=500
RAG_CHUNK_OVERLAP=50
RAG_TOP_K=3
```

---

## Testing

### Using Postman

1. Import the collection: `postman/BOT_GPT_API_Collection.postman_collection.json`
2. Import the environment: `postman/BOT_GPT_Local.postman_environment.json`
3. Select the "BOT GPT Local" environment
4. Run tests individually or use Newman for automation

### Using cURL

See examples in each endpoint section above.

### Using Swagger/OpenAPI

Access interactive documentation at: `http://localhost:8000/docs`

---

## Deployment

### Local Development

```bash
# Start services
docker compose up -d postgres redis

# Run server
python -m uvicorn app.main:app --reload
```

### Docker

```bash
# Build and run all services
docker compose up -d
```

### Environment Variables

See [.env.example](../.env.example) for all configuration options.

---

## Support

For issues or questions, please refer to:
- [API Specification](API_SPECIFICATION.md)
- [Design Document](DESIGN_DOCUMENT.md)
- [README](../README.md)

---

## Changelog

### Version 1.0.0 (2026-02-19)
- Initial release
- Open Chat mode
- RAG mode with document upload
- Multiple LLM provider support
- Context management
- Token tracking
- Redis caching
