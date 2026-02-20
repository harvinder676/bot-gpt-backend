# BOT GPT API - Postman Collection Guide

## Overview

This directory contains a comprehensive Postman collection for testing the BOT GPT API. The collection includes automated tests for all endpoints and demonstrates both Open Chat and RAG modes.

## Contents

- **BOT_GPT_API_Collection.postman_collection.json**: Complete API test suite with 14 endpoints
- **BOT_GPT_Local.postman_environment.json**: Environment configuration for local testing

## Quick Start

### Prerequisites

1. **Postman** installed (Desktop or Web)
2. **BOT GPT Backend** running locally on `http://localhost:8000`
3. **PostgreSQL and Redis** services running
4. Valid **LLM API key** configured (Groq, OpenAI, Gemini, or Ollama)

### Installation Steps

1. **Import Collection**:
   - Open Postman
   - Click **Import** button
   - Select `BOT_GPT_API_Collection.postman_collection.json`
   - Click **Import**

2. **Import Environment**:
   - Click **Import** button again
   - Select `BOT_GPT_Local.postman_environment.json`
   - Click **Import**

3. **Activate Environment**:
   - From the top-right environment dropdown
   - Select **BOT GPT Local**

4. **Verify Configuration**:
   - Click the environment quick look icon (eye icon)
   - Verify `base_url` is set to `http://localhost:8000`

## Collection Structure

### Folders

```
BOT GPT API Collection
├── Health Checks (2 requests)
│   ├── System Health Check
│   └── LLM Health Check
├── Conversations (7 requests)
│   ├── Create Conversation (Open Mode)
│   ├── Create Conversation (RAG Mode)
│   ├── List Conversations
│   ├── Get Conversation Details
│   ├── Continue Conversation
│   ├── Update Conversation
│   └── Delete Conversation
└── Documents (5 requests)
    ├── Upload Document
    ├── List Documents
    ├── Get Document Details
    ├── Get Document Chunks
    └── Delete Document
```

## Running Tests

### Individual Requests

1. Select any request from the collection
2. Click **Send**
3. View the response and test results in the **Test Results** tab

### Run Entire Collection

1. Right-click on **BOT GPT API Collection**
2. Select **Run collection**
3. Configure run settings:
   - **Iterations**: 1 (default)
   - **Delay**: 500ms (recommended for rate limiting)
   - **Data**: None (optional: CSV for data-driven testing)
4. Click **Run BOT GPT API Collection**
5. View test results summary

### Recommended Test Sequence

For best results, run requests in this order:

1. **System Health Check** - Verify system is running
2. **LLM Health Check** - Verify LLM provider is configured
3. **Upload Document** - Create test documents for RAG mode
4. **List Documents** - Verify document was uploaded
5. **Get Document Chunks** - Verify chunking and embeddings
6. **Create Conversation (Open Mode)** - Test basic conversation
7. **List Conversations** - Verify conversation was created
8. **Get Conversation Details** - View full conversation history
9. **Continue Conversation** - Add more messages
10. **Create Conversation (RAG Mode)** - Test document-grounded chat

## Automated Test Scripts

Every request includes automated test scripts that validate:

### Health Checks
- ✅ Response status code (200 or 503)
- ✅ Response structure validation
- ✅ Database and Redis connectivity
- ✅ LLM provider status
- ✅ Response time under 5000ms

### Conversations
- ✅ Response status codes (200, 201, 204)
- ✅ Conversation ID format (UUID)
- ✅ Message structure validation
- ✅ Sequence number ordering
- ✅ Token count tracking
- ✅ Role validation (user/assistant)
- ✅ Pagination metadata
- ✅ Auto-save conversation_id to environment

### Documents
- ✅ Response status codes (200, 201, 204)
- ✅ Document ID format (UUID)
- ✅ File metadata validation
- ✅ Chunk count verification
- ✅ Processing status (is_processed)
- ✅ Duplicate prevention
- ✅ Auto-save document_id to environment

## Test Results

### Understanding Test Output

**✅ Green checkmarks**: Tests passed  
**❌ Red X**: Tests failed

Example successful test:
```
✅ Status code is 200
✅ Response has conversation_id
✅ Messages are in correct order
✅ Token count is greater than 0
```

### Common Test Failures

| Error | Cause | Solution |
|-------|-------|----------|
| Status code is 503 | Service unavailable | Check if server is running |
| Response time > 5000ms | Slow LLM response | Normal for first request; check LLM provider |
| Conversation not found | Invalid ID | Run "Create Conversation" first |
| Document not found | Invalid ID | Run "Upload Document" first |
| Validation error | Invalid request body | Check request body format |

## Environment Variables

The collection uses these variables (automatically managed):

| Variable | Description | Example |
|----------|-------------|---------|
| `base_url` | API base URL | `http://localhost:8000` |
| `conversation_id` | Current conversation ID | Auto-populated after creation |
| `document_id` | Current document ID | Auto-populated after upload |

### Manually Update Variables

1. Click the environment quick look icon (eye icon)
2. Click **Edit** next to the environment
3. Modify variable values
4. Click **Save**

## Advanced Usage

### Data-Driven Testing

Create a CSV file with test data:

```csv
first_message,expected_words
What is Python?,programming
Explain AI,intelligence
```

1. In Collection Runner, click **Select File**
2. Choose your CSV file
3. Use `{{first_message}}` in request body
4. Assertions can reference `{{expected_words}}`

### Newman (CLI Testing)

Run tests from command line:

```bash
# Install Newman
npm install -g newman

# Run collection
newman run BOT_GPT_API_Collection.postman_collection.json \
  -e BOT_GPT_Local.postman_environment.json \
  --delay-request 500 \
  --reporters cli,html \
  --reporter-html-export results.html

# Run with JSON output
newman run BOT_GPT_API_Collection.postman_collection.json \
  -e BOT_GPT_Local.postman_environment.json \
  --reporters cli,json \
  --reporter-json-export results.json
```

### CI/CD Integration

#### GitHub Actions Example

```yaml
name: API Tests
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      
      - name: Start services
        run: docker compose up -d
      
      - name: Install Newman
        run: npm install -g newman
      
      - name: Run Postman tests
        run: |
          newman run postman/BOT_GPT_API_Collection.postman_collection.json \
            -e postman/BOT_GPT_Local.postman_environment.json \
            --reporters cli,junit \
            --reporter-junit-export results.xml
      
      - name: Publish test results
        uses: EnricoMi/publish-unit-test-result-action@v1
        with:
          files: results.xml
```

## Troubleshooting

### Issue: "Could not send request"

**Symptoms**: Connection refused or timeout

**Solutions**:
1. Verify server is running: `curl http://localhost:8000/api/v1/health`
2. Check Docker services: `docker compose ps`
3. Check firewall settings
4. Verify base_url in environment

### Issue: "LLM Health Check fails"

**Symptoms**: 503 status or provider error

**Solutions**:
1. Check `.env` file for API keys
2. Verify `LLM_PROVIDER` is set correctly
3. Test API key directly with provider
4. Check provider status page

### Issue: "RAG Mode conversations fail"

**Symptoms**: Error mentioning "greenlet_spawn"

**Known Issue**: Async database operations in RAG mode  
**Workaround**: Use Open Mode for testing; RAG fix in progress

### Issue: "Document upload fails with 400"

**Symptoms**: "Document with this filename already exists"

**Solutions**:
1. Use unique filenames
2. Delete existing document first
3. Check file content is not empty

### Issue: "Tests pass but no data visible"

**Symptoms**: 204 response but conversation not in list

**Solutions**:
1. Check conversation status (might be deleted)
2. Verify user_id matches demo user
3. Check pagination parameters

## Best Practices

### 1. Clean Up Test Data

After testing, delete test conversations and documents:
- Run "Delete Conversation" for all test conversations
- Run "Delete Document" for all test documents

### 2. Monitor Token Usage

- Check `total_tokens` in conversation details
- Monitor LLM provider dashboard for quota
- Use shorter messages for testing

### 3. Test Error Scenarios

Modify requests to test error handling:
- Invalid UUIDs → 404 errors
- Missing required fields → 400 errors
- Large content → Token limit errors

### 4. Version Control

- Keep collection and environment in git
- Update version comments in collection
- Document breaking changes

## Performance Benchmarking

### Response Time Guidelines

| Endpoint | Expected Time | Acceptable Max |
|----------|---------------|----------------|
| Health checks | < 100ms | 500ms |
| List operations | < 200ms | 1000ms |
| Create conversation | 500-2000ms | 5000ms |
| Continue conversation | 500-2000ms | 5000ms |
| Document upload | 200-1000ms | 3000ms |

### Load Testing with Newman

```bash
# Run 10 iterations with 100ms delay
newman run BOT_GPT_API_Collection.postman_collection.json \
  -e BOT_GPT_Local.postman_environment.json \
  -n 10 \
  --delay-request 100 \
  --reporters cli,html
```

## Support

For issues or questions:
- API Documentation: [../docs/API_DOCUMENTATION.md](../docs/API_DOCUMENTATION.md)
- Design Document: [../docs/DESIGN_DOCUMENT.md](../docs/DESIGN_DOCUMENT.md)
- README: [../README.md](../README.md)

## Changelog

### Version 1.0.0 (2026-02-19)
- Initial Postman collection release
- 14 endpoints with automated tests
- Environment configuration
- Test scripts for all requests
- Documentation and usage guide
