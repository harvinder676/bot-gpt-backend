# BOT GPT API Specification

## Base URL
```
http://localhost:8000/api/v1
```

## Authentication
Currently using a demo user. Production will use JWT tokens.

---

## Conversations API

### Create Conversation

**Endpoint:** `POST /conversations`

**Description:** Start a new conversation with the first message.

**Request Body:**
```json
{
  "first_message": "string (required, 1-50000 chars)",
  "title": "string (optional, max 255 chars)",
  "mode": "open | rag (default: open)",
  "system_prompt": "string (optional, max 10000 chars)",
  "document_ids": ["uuid"] 
}
```

**Response (201):**
```json
{
  "conversation_id": "uuid",
  "message": {
    "id": "uuid",
    "conversation_id": "uuid",
    "role": "user",
    "content": "string",
    "sequence_number": 1,
    "token_count": 0,
    "created_at": "datetime"
  },
  "assistant_response": {
    "id": "uuid",
    "conversation_id": "uuid",
    "role": "assistant",
    "content": "string",
    "sequence_number": 2,
    "token_count": 150,
    "created_at": "datetime"
  }
}
```

**Errors:**
- `422 Validation Error` - Invalid input
- `503 Service Unavailable` - LLM provider error

---

### List Conversations

**Endpoint:** `GET /conversations`

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| page | int | 1 | Page number (≥1) |
| page_size | int | 20 | Items per page (1-100) |
| include_archived | bool | false | Include archived conversations |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "title": "string",
      "mode": "open",
      "status": "active",
      "total_tokens": 500,
      "message_count": 10,
      "last_message_preview": "string (100 chars max)...",
      "created_at": "datetime",
      "updated_at": "datetime"
    }
  ],
  "total": 50,
  "page": 1,
  "page_size": 20,
  "total_pages": 3,
  "has_next": true,
  "has_previous": false
}
```

---

### Get Conversation

**Endpoint:** `GET /conversations/{conversation_id}`

**Path Parameters:**
- `conversation_id` (uuid, required)

**Response (200):**
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "title": "string",
  "mode": "open",
  "status": "active",
  "system_prompt": "string",
  "summary": "string",
  "total_tokens": 500,
  "model_used": "llama-3.1-70b-versatile",
  "messages": [
    {
      "id": "uuid",
      "conversation_id": "uuid",
      "role": "user",
      "content": "string",
      "sequence_number": 1,
      "token_count": 25,
      "created_at": "datetime"
    }
  ],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

**Errors:**
- `404 Not Found` - Conversation doesn't exist

---

### Add Message

**Endpoint:** `POST /conversations/{conversation_id}/messages`

**Path Parameters:**
- `conversation_id` (uuid, required)

**Request Body:**
```json
{
  "message": "string (required, 1-50000 chars)"
}
```

**Response (200):**
```json
{
  "conversation_id": "uuid",
  "user_message": {
    "id": "uuid",
    "role": "user",
    "content": "string",
    "sequence_number": 3,
    "token_count": 0,
    "created_at": "datetime"
  },
  "assistant_message": {
    "id": "uuid",
    "role": "assistant",
    "content": "string",
    "sequence_number": 4,
    "token_count": 200,
    "created_at": "datetime"
  },
  "tokens_used": 350,
  "model_used": "llama-3.1-70b-versatile"
}
```

**Errors:**
- `404 Not Found` - Conversation doesn't exist
- `503 Service Unavailable` - LLM provider error

---

### Update Conversation

**Endpoint:** `PATCH /conversations/{conversation_id}`

**Path Parameters:**
- `conversation_id` (uuid, required)

**Request Body:**
```json
{
  "title": "string (optional)",
  "status": "active | archived (optional)",
  "system_prompt": "string (optional)"
}
```

**Response (200):** Full conversation object

**Errors:**
- `404 Not Found` - Conversation doesn't exist

---

### Delete Conversation

**Endpoint:** `DELETE /conversations/{conversation_id}`

**Path Parameters:**
- `conversation_id` (uuid, required)

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| hard_delete | bool | false | Permanently delete |

**Response (204):** No content

**Errors:**
- `404 Not Found` - Conversation doesn't exist

---

## Documents API

### Upload Document

**Endpoint:** `POST /documents`

**Request Body:**
```json
{
  "filename": "string (required, max 255 chars)",
  "content": "string (required, raw text content)"
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "filename": "string",
  "file_type": "txt",
  "file_size": 1500,
  "chunk_count": 5,
  "is_processed": true,
  "created_at": "datetime"
}
```

**Errors:**
- `400 Bad Request` - Duplicate document

---

### List Documents

**Endpoint:** `GET /documents`

**Response (200):**
```json
[
  {
    "id": "uuid",
    "filename": "string",
    "file_type": "txt",
    "file_size": 1500,
    "chunk_count": 5,
    "is_processed": true,
    "created_at": "datetime"
  }
]
```

---

### Get Document

**Endpoint:** `GET /documents/{document_id}`

**Response (200):** Document object

**Errors:**
- `404 Not Found`

---

### Get Document Chunks

**Endpoint:** `GET /documents/{document_id}/chunks`

**Response (200):**
```json
[
  {
    "id": "uuid",
    "document_id": "uuid",
    "chunk_index": 0,
    "content": "string",
    "token_count": 125
  }
]
```

---

### Delete Document

**Endpoint:** `DELETE /documents/{document_id}`

**Response (204):** No content

---

## Health API

### Health Check

**Endpoint:** `GET /health`

**Response (200):**
```json
{
  "status": "healthy | degraded",
  "version": "1.0.0",
  "database": "healthy | unhealthy",
  "redis": "healthy | unhealthy",
  "llm_provider": "groq"
}
```

---

### LLM Health Check

**Endpoint:** `GET /health/llm`

**Response (200):**
```json
{
  "status": "healthy | unhealthy",
  "provider": "groq",
  "model": "llama-3.1-70b-versatile"
}
```

---

## Error Responses

All errors follow this format:

```json
{
  "error": "Error Type",
  "detail": "Detailed message or array of validation errors",
  "code": "ERROR_CODE"
}
```

### Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 422 | Request validation failed |
| `NOT_FOUND` | 404 | Resource not found |
| `DUPLICATE` | 400 | Resource already exists |
| `LLM_ERROR` | 503 | LLM provider error |
| `LLM_TIMEOUT` | 503 | LLM request timed out |
| `RATE_LIMIT_EXCEEDED` | 503 | LLM rate limit hit |
| `TOKEN_LIMIT_EXCEEDED` | 400 | Context too long |
| `INTERNAL_ERROR` | 500 | Unexpected server error |
