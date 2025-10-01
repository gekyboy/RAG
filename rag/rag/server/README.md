# RAG System FastAPI Server

Production-ready FastAPI backend server for the RAG (Retrieval-Augmented Generation) system.

## Features

- **REST API** endpoints for RAG queries
- **WebSocket** support for streaming chat responses
- **CORS** enabled for frontend integration
- **Request logging** middleware
- **Error handling** with detailed responses
- **OpenAPI documentation** (Swagger UI + ReDoc)
- **Health checks** and system metadata
- **Connection pooling** for Ollama

## Quick Start

### 1. Install Dependencies

```bash
cd rag
pip install -e .
# or
pip install -r requirements.txt
```

Required packages:
- `fastapi>=0.104.0`
- `uvicorn[standard]>=0.24.0`
- `websockets>=12.0`

### 2. Start the Server

```bash
# Basic startup
python server_start.py

# Development mode with auto-reload
python server_start.py --reload

# Custom host and port
python server_start.py --host 0.0.0.0 --port 8080

# Production with multiple workers
python server_start.py --workers 4
```

### 3. Access the API

Once running:
- **API Documentation**: http://127.0.0.1:8000/docs (Swagger UI)
- **Alternative Docs**: http://127.0.0.1:8000/redoc (ReDoc)
- **Health Check**: http://127.0.0.1:8000/health
- **Root**: http://127.0.0.1:8000/

## API Endpoints

### 1. Root Information

```bash
GET /
```

Returns service information and available endpoints.

**Response:**
```json
{
  "service": "RAG System API",
  "version": "1.0.0",
  "status": "running",
  "endpoints": {
    "health": "/health",
    "query": "/api/query",
    "metadata": "/api/metadata",
    "chat": "/ws/chat",
    "docs": "/docs"
  }
}
```

### 2. Health Check

```bash
GET /health
```

Check system health and Ollama connectivity.

**Response:**
```json
{
  "status": "ok",
  "ollama_connected": true,
  "models_available": ["llama3:8b", "bge-m3:latest"],
  "config": {
    "embedding_model": "bge-m3:latest",
    "generation_model": "llama3:8b",
    "top_k": 5,
    "temperature": 0.1
  }
}
```

### 3. Query RAG System

```bash
POST /api/query
```

Execute RAG query and get answer with contexts.

**Request:**
```json
{
  "question": "What is the luminosity limit?",
  "top_k": 5,
  "temperature": 0.1,
  "include_contexts": true
}
```

**Response:**
```json
{
  "question": "What is the luminosity limit?",
  "answer": "The luminosity limit is approximately 10^38 erg/s...",
  "contexts": [
    {
      "content": "The Eddington luminosity limit...",
      "score": 0.92,
      "metadata": {"doc_id": "doc_123"}
    }
  ],
  "metadata": {
    "num_contexts": 5,
    "was_regenerated": false,
    "regeneration_attempts": 0,
    "retriever_config": {
      "top_k": 5,
      "weights": {
        "tfidf": 0.3,
        "bm25": 0.3,
        "embedding": 0.4
      }
    }
  }
}
```

### 4. System Metadata

```bash
GET /api/metadata
```

Get current system configuration and settings.

**Response:**
```json
{
  "ollama": {
    "host": "http://localhost:11434",
    "embedding_model": "bge-m3:latest",
    "generation_model": "llama3:8b",
    "timeout": 30,
    "max_retries": 3
  },
  "retrieval": {
    "top_k": 5,
    "weights": {
      "tfidf": 0.3,
      "bm25": 0.3,
      "embedding": 0.4
    }
  },
  "generation": {
    "temperature": 0.1,
    "top_p": 0.9,
    "max_tokens": 500,
    "validation_enabled": true
  }
}
```

### 5. WebSocket Chat (Streaming)

```bash
WS /ws/chat
```

WebSocket endpoint for streaming RAG responses.

**Client Message:**
```json
{
  "message": "What is gravitational redshift?",
  "session_id": "optional-session-id"
}
```

**Server Chunks:**

```json
// Status update
{"type": "status", "content": "Retrieving documents..."}

// Contexts retrieved
{"type": "contexts", "content": "Retrieved 5 documents", "data": {...}}

// Generation started
{"type": "status", "content": "Generating answer..."}

// Token by token
{"type": "token", "content": "The "}
{"type": "token", "content": "answer "}
{"type": "token", "content": "is..."}

// Completion
{
  "type": "done",
  "content": "Query completed",
  "data": {
    "question": "...",
    "answer": "...",
    "num_contexts": 5,
    "message_count": 1
  }
}

// Error (if any)
{"type": "error", "content": "Error message", "data": {...}}
```

## Architecture

```
rag/server/
├── __init__.py          # Package exports
├── api.py               # FastAPI app with REST endpoints
├── websocket.py         # WebSocket handler for streaming
├── models.py            # Pydantic request/response models
├── middleware.py        # CORS, logging, error handling
└── README.md            # This file
```

### Design Principles

1. **Clean Architecture**: Server is just an adapter layer
2. **No Business Logic**: Uses existing `QueryPipeline` from `rag.pipeline`
3. **Type Safety**: Pydantic models for all requests/responses
4. **Error Handling**: Graceful degradation with detailed errors
5. **Production Ready**: CORS, logging, connection pooling

## Testing

### Unit Tests

```bash
# Test with TestClient (no server needed)
python test_server.py
```

This tests:
- ✓ Root endpoint
- ✓ Health check
- ✓ Metadata endpoint
- ✓ Query endpoint structure
- ✓ OpenAPI documentation
- ✓ Error handling

### Integration Tests

```bash
# Start server in one terminal
python server_start.py

# In another terminal, test with curl
bash test_server_curl.sh

# Or use Python client
python examples/test_api_client.py
```

## Configuration

The server uses configuration from `configs/default.yaml`:

```yaml
ollama:
  host: http://localhost:11434
  embedding_model: bge-m3:latest
  generation_model: llama3:8b

retrieval:
  top_k: 5
  weights:
    tfidf: 0.3
    bm25: 0.3
    embedding: 0.4

generation:
  llm:
    temperature: 0.1
    top_p: 0.9
    max_tokens: 500
```

### Environment Variables

```bash
# CORS origins (comma-separated)
export CORS_ORIGINS="http://localhost:3000,http://localhost:5173"
```

## Development

### Development Mode

```bash
# Auto-reload on code changes
python server_start.py --reload --log-level debug
```

### Adding New Endpoints

1. Define request/response models in `models.py`
2. Add endpoint to `api.py`
3. Add tests to `test_server.py`
4. Update this README

Example:

```python
# models.py
class NewRequest(BaseModel):
    param: str

# api.py
@app.post("/api/new-endpoint")
async def new_endpoint(request: NewRequest):
    pipeline = get_pipeline()
    result = pipeline.some_method(request.param)
    return {"result": result}
```

## Production Deployment

### Using Uvicorn

```bash
# Single worker
uvicorn rag.server.api:app --host 0.0.0.0 --port 8000

# Multiple workers
uvicorn rag.server.api:app --host 0.0.0.0 --port 8000 --workers 4
```

### Using Gunicorn + Uvicorn Workers

```bash
gunicorn rag.server.api:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

### Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN pip install -e .

CMD ["uvicorn", "rag.server.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Troubleshooting

### Server won't start

```
Error: RAG pipeline not initialized
```

**Solution**: Check that:
1. Ollama is running: `ollama serve`
2. Required models are pulled: `ollama pull bge-m3:latest`
3. Config file exists: `configs/default.yaml`

### Ollama connection errors

```
Error: Ollama service error
```

**Solution**:
1. Check Ollama is running: `curl http://localhost:11434/api/tags`
2. Verify Ollama host in config
3. Check firewall settings

### 503 Service Unavailable

This is expected if:
- No corpus has been loaded yet
- Pipeline initialization failed

Check server logs for details.

## API Client Examples

### Python (httpx)

```python
import httpx

async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/api/query",
        json={"question": "What is the answer?", "top_k": 5}
    )
    data = response.json()
    print(data["answer"])
```

### JavaScript (fetch)

```javascript
const response = await fetch('http://localhost:8000/api/query', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    question: "What is the answer?",
    top_k: 5
  })
});
const data = await response.json();
console.log(data.answer);
```

### WebSocket (Python)

```python
import websockets
import json

async with websockets.connect('ws://localhost:8000/ws/chat') as ws:
    await ws.send(json.dumps({"message": "Hello"}))

    async for message in ws:
        chunk = json.loads(message)
        if chunk["type"] == "token":
            print(chunk["content"], end="")
        elif chunk["type"] == "done":
            break
```

## Performance

- **Latency**: < 100ms for health checks
- **Query Time**: 2-5s depending on corpus size and LLM
- **Streaming**: Real-time token delivery via WebSocket
- **Concurrency**: Supports multiple concurrent requests
- **Connection Pooling**: Reuses Ollama connections

## Security

Current security features:
- ✓ CORS restrictions
- ✓ Input validation (Pydantic)
- ✓ Error message sanitization

Production recommendations:
- [ ] Add API key authentication
- [ ] Add rate limiting
- [ ] Use HTTPS
- [ ] Add trusted host middleware
- [ ] Implement request size limits

## License

Same as parent RAG project.

## Support

For issues or questions:
1. Check server logs
2. Review API documentation: `/docs`
3. Test with example scripts
4. Check Ollama connectivity
