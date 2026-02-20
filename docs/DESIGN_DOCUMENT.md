# BOT GPT Backend - Design Document

**Version:** 1.0  
**Date:** February 2026  
**Author:** AI Engineer Candidate  

---

## 1. Executive Summary

This document outlines the architecture and design decisions for BOT GPT, a production-grade conversational AI backend that powers internal assistants, customer-facing chatbots, and multi-turn enterprise workflows. The system supports both open chat mode and RAG (Retrieval-Augmented Generation) mode for document-grounded conversations.

---

## 2. Architecture Overview

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Clients                                   │
│              (Web / Mobile / API Consumers)                       │
└─────────────────────────┬───────────────────────────────────────┘
                          │ HTTPS / REST
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Load Balancer (Nginx/ALB)                      │
└─────────────────────────┬───────────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────────┐
│                       API Layer                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    FastAPI Application                       │ │
│  │  ┌──────────┐  ┌───────────────┐  ┌───────────────────────┐ │ │
│  │  │ Health   │  │ Conversations │  │ Documents             │ │ │
│  │  │ Endpoint │  │ CRUD API      │  │ Upload/Manage API     │ │ │
│  │  └──────────┘  └───────────────┘  └───────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────┬───────────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────────┐
│                     Service Layer                                 │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────────┐  │
│  │ Conversation   │  │ Context        │  │ RAG                │  │
│  │ Service        │  │ Manager        │  │ Service            │  │
│  └────────┬───────┘  └───────┬────────┘  └─────────┬──────────┘  │
│           └──────────────────┼─────────────────────┘             │
│                              │                                    │
│  ┌───────────────────────────▼──────────────────────────────────┐│
│  │                    LLM Integration Layer                      ││
│  │    ┌──────────┐    ┌──────────┐    ┌──────────┐              ││
│  │    │  Groq    │    │ OpenAI   │    │ Ollama   │              ││
│  │    │ Provider │    │ Provider │    │ Provider │              ││
│  │    └──────────┘    └──────────┘    └──────────┘              ││
│  └──────────────────────────────────────────────────────────────┘│
└─────────────────────────┬───────────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────────┐
│                   Persistence Layer                               │
│  ┌──────────────────────┐       ┌────────────────────────────┐   │
│  │     PostgreSQL       │       │         Redis              │   │
│  │  ┌───────────────┐   │       │  ┌──────────────────────┐  │   │
│  │  │ Users         │   │       │  │ Context Cache        │  │   │
│  │  │ Conversations │   │       │  │ Session Data         │  │   │
│  │  │ Messages      │   │       │  │ Rate Limit Counters  │  │   │
│  │  │ Documents     │   │       │  └──────────────────────┘  │   │
│  │  │ Chunks        │   │       │                            │   │
│  │  └───────────────┘   │       │                            │   │
│  └──────────────────────┘       └────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Responsibilities

| Component | Responsibility |
|-----------|----------------|
| **API Layer** | Request routing, validation, authentication, response formatting |
| **Conversation Service** | CRUD operations, message orchestration, response generation |
| **Context Manager** | Token counting, history management, summarization |
| **RAG Service** | Document chunking, embedding, semantic retrieval |
| **LLM Integration** | Provider abstraction, retry logic, error handling |
| **PostgreSQL** | Persistent storage of all entities |
| **Redis** | Caching, session management, rate limiting |

---

## 3. Tech Stack Justification

### 3.1 Chosen Stack

| Component | Technology | Alternatives Considered |
|-----------|------------|------------------------|
| **Framework** | FastAPI | Django REST, Flask |
| **Database** | PostgreSQL | MongoDB, MySQL |
| **Cache** | Redis | Memcached |
| **ORM** | SQLAlchemy 2.0 | Django ORM, Tortoise |
| **LLM** | Groq (primary) | OpenAI, Ollama |
| **Embeddings** | Sentence Transformers | OpenAI Embeddings |

### 3.2 Justification

**FastAPI over Django/Flask:**
- Native async/await support for I/O-bound LLM calls
- Automatic OpenAPI documentation
- Pydantic integration for request/response validation
- Type hints improve code quality and IDE support
- High performance (comparable to Node.js)

**PostgreSQL over MongoDB:**
- ACID compliance critical for conversation integrity
- Strong consistency for message ordering
- JSON/JSONB support when flexibility needed
- Better for relational data (users → conversations → messages)
- Proven scalability with read replicas

**Redis for Caching:**
- Sub-millisecond response times
- TTL support for automatic cache invalidation
- Future-ready for pub/sub (real-time features)
- Rate limiting support

**Groq LLM:**
- Free tier available (cost-effective for development)
- Fast inference (Llama models optimized)
- Simple API compatible with OpenAI format
- Easy switching to other providers

---

## 4. Data Model & Storage Design

### 4.1 Entity Relationship Diagram

```
┌─────────────────┐     1:N      ┌────────────────────┐
│      User       │─────────────>│   Conversation     │
├─────────────────┤              ├────────────────────┤
│ id (UUID, PK)   │              │ id (UUID, PK)      │
│ email           │              │ user_id (FK)       │
│ username        │              │ title              │
│ hashed_password │              │ mode (open/rag)    │
│ is_active       │              │ status             │
│ created_at      │              │ system_prompt      │
│ updated_at      │              │ summary            │
└─────────────────┘              │ total_tokens       │
        │                        │ model_used         │
        │                        │ created_at         │
        │ 1:N                    │ updated_at         │
        ▼                        └────────────────────┘
┌─────────────────┐                      │
│    Document     │                      │ 1:N
├─────────────────┤                      ▼
│ id (UUID, PK)   │              ┌────────────────────┐
│ user_id (FK)    │              │     Message        │
│ filename        │              ├────────────────────┤
│ file_type       │              │ id (UUID, PK)      │
│ file_size       │              │ conversation_id(FK)│
│ content_hash    │              │ role (enum)        │
│ raw_content     │              │ content            │
│ chunk_count     │              │ sequence_number    │
│ is_processed    │              │ token_count        │
│ created_at      │              │ model_used         │
└─────────────────┘              │ latency_ms         │
        │                        │ created_at         │
        │ 1:N                    └────────────────────┘
        ▼
┌─────────────────┐
│ DocumentChunk   │     M:N ┌─────────────────────────┐
├─────────────────┤◄────────┤ conversation_documents  │
│ id (UUID, PK)   │         │ (junction table)        │
│ document_id(FK) │         │                         │
│ chunk_index     │         │ conversation_id (FK)    │
│ content         │         │ document_id (FK)        │
│ token_count     │         └─────────────────────────┘
│ embedding[]     │
│ metadata        │
│ created_at      │
└─────────────────┘
```

### 4.2 Message Ordering Strategy

Messages use `sequence_number` to maintain strict ordering:
- Auto-incrementing per conversation
- Enables efficient pagination
- Supports editing (future feature) without reordering
- Query: `ORDER BY sequence_number ASC`

### 4.3 Why PostgreSQL for Embeddings?

Instead of a dedicated vector database:
- Simplicity: Single database for all data
- `ARRAY(Float)` column stores embeddings efficiently
- Cosine similarity computed in application layer
- For scale: Easy migration to pgvector extension

---

## 5. REST API Design

### 5.1 Endpoint Specification

#### Create Conversation
```
POST /api/v1/conversations

Request:
{
  "first_message": "Hello, what is AI?",
  "title": "AI Discussion",
  "mode": "open",
  "system_prompt": "You are a helpful assistant",
  "document_ids": []  // For RAG mode
}

Response (201 Created):
{
  "conversation_id": "uuid",
  "message": {...},
  "assistant_response": {...}
}
```

#### List Conversations
```
GET /api/v1/conversations?page=1&page_size=20

Response (200 OK):
{
  "items": [...],
  "total": 100,
  "page": 1,
  "page_size": 20,
  "total_pages": 5,
  "has_next": true,
  "has_previous": false
}
```

#### Get Conversation
```
GET /api/v1/conversations/{id}

Response (200 OK):
{
  "id": "uuid",
  "title": "...",
  "mode": "open",
  "messages": [...]
}
```

#### Add Message (Continue Conversation)
```
POST /api/v1/conversations/{id}/messages

Request:
{
  "message": "Tell me more about neural networks"
}

Response (200 OK):
{
  "conversation_id": "uuid",
  "user_message": {...},
  "assistant_message": {...},
  "tokens_used": 150,
  "model_used": "llama-3.1-70b"
}
```

#### Delete Conversation
```
DELETE /api/v1/conversations/{id}?hard_delete=false

Response (204 No Content)
```

### 5.2 HTTP Status Codes

| Code | Meaning | Use Case |
|------|---------|----------|
| 200 | OK | Successful GET/PATCH |
| 201 | Created | Successful POST |
| 204 | No Content | Successful DELETE |
| 400 | Bad Request | Invalid input |
| 404 | Not Found | Resource doesn't exist |
| 422 | Unprocessable | Validation failed |
| 503 | Service Unavailable | LLM down |
| 500 | Server Error | Unexpected error |

---

## 6. LLM Context & Cost Management

### 6.1 Context Construction Strategy

```
┌─────────────────────────────────────────────────────────────┐
│                  Total Context Budget: 4096 tokens           │
├─────────────────────────────────────────────────────────────┤
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ System Prompt                              (~200 tokens) │ │
│ └─────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ RAG Context (if RAG mode)                 (~1000 tokens) │ │
│ │ "Relevant context from documents: [Doc 1] ... [Doc 3]"   │ │
│ └─────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Conversation Summary (if truncated)        (~200 tokens) │ │
│ │ "Previous conversation summary: ..."                     │ │
│ └─────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Recent Messages (Sliding Window)          (~1500 tokens) │ │
│ │ [User: ...] [Assistant: ...] [User: ...]                 │ │
│ └─────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Current User Query                         (~100 tokens) │ │
│ └─────────────────────────────────────────────────────────┘ │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Reserved for Response                     (1024 tokens)  │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### 6.2 Token Limit Handling

When context exceeds limits:

1. **Sliding Window**: Keep last N messages (configurable)
2. **Summarization**: Generate summary of older messages
3. **Storage**: Cache summary in `conversation.summary`
4. **Logging**: Record truncation for analytics

### 6.3 Cost Optimization Strategies

| Strategy | Implementation | Savings |
|----------|----------------|---------|
| **Caching** | Redis cache for repeated queries | ~30% |
| **Summarization** | Compress old context | ~40% tokens |
| **Sliding Window** | Limit history size | ~50% tokens |
| **Model Selection** | Use smaller models when appropriate | ~80% cost |
| **Batch Processing** | (Future) Combine similar requests | ~20% |

---

## 7. RAG Architecture

### 7.1 Document Processing Pipeline

```
Document Upload
      │
      ▼
┌─────────────────┐
│  Text Extraction │
│  (PDF → Text)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Chunking      │
│   (500 chars,   │
│    50 overlap)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Embedding     │
│ (all-MiniLM)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Storage       │
│ (PostgreSQL)    │
└─────────────────┘
```

### 7.2 Retrieval Flow

```
User Query: "What does the document say about X?"
                    │
                    ▼
         ┌─────────────────┐
         │  Query Embedding│
         └────────┬────────┘
                  │
                  ▼
         ┌─────────────────┐
         │ Cosine Similarity│
         │  vs All Chunks   │
         └────────┬────────┘
                  │
                  ▼
         ┌─────────────────┐
         │  Top-K Selection │
         │    (k=3)         │
         └────────┬────────┘
                  │
                  ▼
         ┌─────────────────┐
         │ Context Injection│
         │  → System Prompt │
         └─────────────────┘
```

### 7.3 RAG Configuration

```python
RAG_CHUNK_SIZE = 500      # Characters per chunk
RAG_CHUNK_OVERLAP = 50    # Overlap for continuity
RAG_TOP_K = 3             # Chunks to retrieve
EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # 384 dimensions
```

---

## 8. Error Handling & Resilience

### 8.1 Failure Points

| Failure | Detection | Recovery |
|---------|-----------|----------|
| LLM Timeout | `httpx.TimeoutException` | Retry 3x with exponential backoff |
| LLM Rate Limit | 429 response | Wait & retry, return 503 |
| DB Connection | SQLAlchemy exception | Connection pool auto-recovery |
| Redis Down | Connection exception | Graceful degradation (no cache) |
| Token Overflow | Pre-call check | Truncate + summarize |

### 8.2 Retry Strategy

```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((LLMTimeoutError, ConnectionError))
)
async def generate_response(...):
    ...
```

### 8.3 Graceful Degradation

When Redis is unavailable:
- Continue without caching
- Log warning
- Increase DB query timeout

When LLM is unavailable:
- Return 503 with retry-after header
- Queue request for later (future)

---

## 9. Scalability Considerations

### 9.1 Bottleneck Analysis at 1M Users

| Layer | Bottleneck | Solution |
|-------|------------|----------|
| **API** | Request handling | Horizontal scaling (K8s HPA) |
| **Database** | Connection limits | Connection pooling, read replicas |
| **LLM API** | Rate limits | Multiple API keys, provider rotation |
| **Embeddings** | CPU-bound | GPU instance, batch processing |
| **Storage** | Disk I/O | SSD, table partitioning |

### 9.2 Scaling Architecture

```
                    ┌─────────────────┐
                    │   Load Balancer │
                    │    (ALB/Nginx)  │
                    └────────┬────────┘
                             │
           ┌─────────────────┼─────────────────┐
           │                 │                 │
     ┌─────▼─────┐     ┌─────▼─────┐     ┌─────▼─────┐
     │  API Pod  │     │  API Pod  │     │  API Pod  │
     │    (1)    │     │    (2)    │     │    (3)    │
     └─────┬─────┘     └─────┬─────┘     └─────┬─────┘
           │                 │                 │
           └────────────┬────┴────────────────┘
                        │
         ┌──────────────┼──────────────┐
         │              │              │
   ┌─────▼─────┐  ┌─────▼─────┐  ┌─────▼─────┐
   │ PostgreSQL│  │  Redis    │  │ LLM APIs  │
   │  Primary  │  │  Cluster  │  │ (Groq/    │
   │  + Reads  │  │           │  │  OpenAI)  │
   └───────────┘  └───────────┘  └───────────┘
```

### 9.3 Database Scaling

- **Connection Pooling**: 10 connections per pod, max 200 total
- **Read Replicas**: For list operations
- **Partitioning**: Messages by created_at (monthly)
- **Indexing**: user_id, conversation_id, sequence_number

---

## 10. Security Considerations

### 10.1 Authentication (Future)
- JWT tokens with refresh mechanism
- OAuth2 integration ready

### 10.2 Data Protection
- Passwords hashed with bcrypt
- API keys stored as environment variables
- HTTPS enforced in production

### 10.3 Input Validation
- Pydantic schemas validate all input
- Content length limits prevent abuse
- SQL injection prevented by ORM

---

## 11. Deployment

### 11.1 Docker

```dockerfile
FROM python:3.11-slim
# Multi-stage build for optimization
# Non-root user for security
# Health check endpoint
```

### 11.2 CI/CD Pipeline

```yaml
Stages:
1. Lint (Ruff)
2. Type Check (MyPy)
3. Test (Pytest + Coverage)
4. Security Scan (Safety)
5. Build Docker Image
6. Push to Registry
```

### 11.3 Health Checks

```
GET /api/v1/health → Database, Redis, LLM status
GET /api/v1/health/llm → Dedicated LLM connectivity test
```

---

## 12. Future Enhancements

1. **Streaming Responses**: Server-sent events for real-time typing
2. **Multi-tenancy**: Organization-level isolation
3. **Analytics Dashboard**: Token usage, latency metrics
4. **Advanced RAG**: Hybrid search, re-ranking
5. **Conversation Branching**: Fork conversations
6. **Voice Integration**: Speech-to-text, text-to-speech

---

## 13. Conclusion

This design provides a scalable, maintainable, and production-ready conversational AI backend. The architecture prioritizes:

- **Flexibility**: Easy provider switching, extensible design
- **Reliability**: Error handling, retries, graceful degradation
- **Performance**: Caching, connection pooling, async operations
- **Maintainability**: Clean code, comprehensive testing, documentation
- **Cost Efficiency**: Token optimization, smart context management

The implementation follows software engineering best practices and is ready for iterative enhancement based on production feedback.
