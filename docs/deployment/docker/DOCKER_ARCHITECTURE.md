# Docker Architecture Diagram

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        HOST MACHINE                              │
│                                                                   │
│  ┌────────────────────────────────────────────────────────┐    │
│  │              Docker Engine                              │    │
│  │                                                          │    │
│  │  ┌────────────────────────────────────────────────┐   │    │
│  │  │         rag-network (Bridge Network)           │   │    │
│  │  │                                                 │   │    │
│  │  │  ┌──────────────────┐    ┌─────────────────┐ │   │    │
│  │  │  │  Ollama Service  │    │ Backend Service │ │   │    │
│  │  │  │                  │    │                 │ │   │    │
│  │  │  │ ollama/ollama    │◄───┤   rag-backend   │ │   │    │
│  │  │  │                  │    │                 │ │   │    │
│  │  │  │ Port: 11434      │    │  Port: 8000     │ │   │    │
│  │  │  │                  │    │                 │ │   │    │
│  │  │  │ GPU: Optional    │    │  User: raguser  │ │   │    │
│  │  │  │                  │    │  UID: 1000      │ │   │    │
│  │  │  └────────┬─────────┘    └────────┬────────┘ │   │    │
│  │  │           │                       │          │   │    │
│  │  │  ┌────────▼─────────┐    ┌───────▼────────┐ │   │    │
│  │  │  │ Named Volume     │    │ Bind Mounts    │ │   │    │
│  │  │  │ ollama_data      │    │ - ./data       │ │   │    │
│  │  │  │ /root/.ollama    │    │ - ./configs:ro │ │   │    │
│  │  │  │                  │    │ - ./logs       │ │   │    │
│  │  │  │ Models:          │    │                │ │   │    │
│  │  │  │ - bge-m3         │    │                │ │   │    │
│  │  │  │ - llama3.1:8b    │    │                │ │   │    │
│  │  │  └──────────────────┘    └────────────────┘ │   │    │
│  │  │                                              │   │    │
│  │  │  ┌───────────────────────────────────────┐  │   │    │
│  │  │  │       Model Init Service              │  │   │    │
│  │  │  │       (One-time execution)            │  │   │    │
│  │  │  │  - Pulls bge-m3:latest                │  │   │    │
│  │  │  │  - Pulls llama3.1:8b-instruct-q4_k_m  │  │   │    │
│  │  │  │  - restart: "no"                      │  │   │    │
│  │  │  └───────────────────────────────────────┘  │   │    │
│  │  │                                              │   │    │
│  │  └──────────────────────────────────────────────┘   │    │
│  │                                                      │    │
│  │         Port Mappings:                              │    │
│  │         11434:11434 → Ollama                        │    │
│  │         8000:8000   → Backend                       │    │
│  └──────────────────────────────────────────────────────┘    │
│                           │                                   │
│                           ▼                                   │
│         ┌─────────────────────────────────┐                  │
│         │    Host Network Interface       │                  │
│         │  localhost:11434 → Ollama       │                  │
│         │  localhost:8000  → Backend API  │                  │
│         └─────────────────────────────────┘                  │
└───────────────────────────────────────────────────────────────┘
```

## Container Communication Flow

```
┌──────────────┐
│    Client    │ (Browser, curl, etc.)
└──────┬───────┘
       │
       │ HTTP Request
       │
       ▼
┌────────────────────────────────────┐
│  localhost:8000                    │
│  (Host Port Mapping)               │
└────────┬───────────────────────────┘
         │
         │ Port Forward
         │
         ▼
┌─────────────────────────────────────┐
│  Backend Container                  │
│  rag-backend:8000                   │
│                                     │
│  ┌────────────────────────────┐    │
│  │  FastAPI Application       │    │
│  │  - Query endpoint          │    │
│  │  - Health check            │    │
│  │  - WebSocket chat          │    │
│  └────────┬───────────────────┘    │
│           │                         │
│           │ Need embeddings/LLM    │
│           ▼                         │
│  ┌────────────────────────────┐    │
│  │  Ollama Client             │    │
│  │  http://ollama:11434       │    │
│  └────────┬───────────────────┘    │
└───────────┼─────────────────────────┘
            │
            │ Internal Docker Network
            │ (rag-network)
            │
            ▼
┌─────────────────────────────────────┐
│  Ollama Container                   │
│  ollama:11434                       │
│                                     │
│  ┌────────────────────────────┐    │
│  │  Ollama Service            │    │
│  │  - Embedding API           │    │
│  │  - Generation API          │    │
│  │  - Model management        │    │
│  └────────┬───────────────────┘    │
│           │                         │
│           │ Load models from        │
│           ▼                         │
│  ┌────────────────────────────┐    │
│  │  /root/.ollama             │    │
│  │  (Named Volume)            │    │
│  │  - bge-m3:latest           │    │
│  │  - llama3.1:8b-q4          │    │
│  └────────────────────────────┘    │
└─────────────────────────────────────┘
```

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────┐
│                    RAG Query Flow                       │
└─────────────────────────────────────────────────────────┘

1. Client Request
   │
   ├─► POST /api/query
   │   {"question": "What is X?", "top_k": 5}
   │
   ▼
2. Backend Container (rag-backend)
   │
   ├─► Load corpus from /app/data/enriched/
   │   (Bind mount: ./data → /app/data)
   │
   ├─► Hybrid Retrieval
   │   ├─► TF-IDF (local)
   │   ├─► BM25 (local)
   │   └─► Embeddings ──┐
   │                     │
   │                     ▼
   │              Ollama Container
   │              POST /api/embeddings
   │              Model: bge-m3:latest
   │              (From: ollama_data volume)
   │                     │
   ├─► Get top contexts  │
   │   ◄─────────────────┘
   │
   ├─► Build prompt with contexts
   │
   ├─► Generate answer ──┐
   │                     │
   │                     ▼
   │              Ollama Container
   │              POST /api/generate
   │              Model: llama3.1:8b
   │              (From: ollama_data volume)
   │                     │
   ├─► Validate response │
   │   ◄─────────────────┘
   │
   └─► Return to client
       {"answer": "...", "contexts": [...]}
```

## Volume Mount Details

```
Host File System                   Container File System
─────────────────                  ─────────────────────

./data/
├── corpus/                    →  /app/data/corpus/
│   └── documents.jsonl           (Read/Write)
│
├── enriched/                  →  /app/data/enriched/
│   └── corpus.enriched.jsonl     (Read/Write)
│
└── indices/                   →  /app/data/indices/
    └── vector.faiss              (Read/Write)

./configs/
├── default.yaml               →  /app/configs/default.yaml
├── fast.yaml                     (Read-Only :ro)
└── quality.yaml

./logs/                        →  /app/logs/
└── app.log                       (Read/Write)


Docker Volume                     Container File System
─────────────                     ─────────────────────

ollama_data                    →  /root/.ollama/
├── models/                       (Ollama Container)
│   ├── blobs/
│   │   ├── bge-m3-*
│   │   └── llama3.1-*
│   └── manifests/
└── .ollama/
```

## Health Check Flow

```
┌────────────────────────────────────────────┐
│          Health Check System               │
└────────────────────────────────────────────┘

Every 30 seconds:

Backend Container
├─► curl http://localhost:8000/health
│   │
│   ├─► Check pipeline initialized
│   │
│   ├─► Check Ollama connectivity
│   │   └─► curl http://ollama:11434/api/tags
│   │
│   └─► Return status
│       {"status": "ok", "ollama_connected": true}
│
└─► Docker marks container as healthy/unhealthy

Ollama Container
└─► curl http://localhost:11434/api/tags
    └─► Return available models
        Docker marks container as healthy/unhealthy
```

## Build Process (Multi-Stage)

```
┌──────────────────────────────────────────┐
│        Stage 1: Builder                  │
│        (python:3.11-slim)                │
│                                          │
│  1. Install build dependencies           │
│     - gcc, g++, git                      │
│                                          │
│  2. Copy source code                     │
│     - requirements.txt                   │
│     - setup.py                           │
│     - rag/ package                       │
│                                          │
│  3. Install Python packages              │
│     - pip install -e .                   │
│     - All dependencies                   │
│                                          │
│  Size: ~2GB (with build tools)           │
└──────────────┬───────────────────────────┘
               │
               │ Copy only installed packages
               │
               ▼
┌──────────────────────────────────────────┐
│        Stage 2: Runtime                  │
│        (python:3.11-slim)                │
│                                          │
│  1. Install runtime dependencies only    │
│     - curl (for health checks)           │
│                                          │
│  2. Copy from builder:                   │
│     - /usr/local/lib/python3.11/...      │
│     - /usr/local/bin/...                 │
│                                          │
│  3. Copy application code                │
│     - rag/ package                       │
│     - configs/                           │
│     - scripts/                           │
│                                          │
│  4. Create non-root user                 │
│     - raguser (UID 1000)                 │
│                                          │
│  5. Set permissions                      │
│     - chown -R raguser:raguser /app      │
│                                          │
│  Final Size: ~800MB (optimized)          │
└──────────────────────────────────────────┘
```

## Startup Sequence

```
1. docker-compose up -d
   │
   ├─► Create network: rag-network
   │
   ├─► Create volume: ollama_data
   │
   ├─► Start Ollama container
   │   ├─► Pull image: ollama/ollama:latest
   │   ├─► Mount volume: ollama_data
   │   ├─► Expose port: 11434
   │   ├─► Wait for health check (30s intervals)
   │   └─► Status: healthy
   │
   ├─► Start Backend container
   │   ├─► Build image from Dockerfile
   │   │   ├─► Stage 1: Install dependencies
   │   │   └─► Stage 2: Create runtime image
   │   ├─► Mount volumes:
   │   │   ├─► ./data → /app/data
   │   │   ├─► ./configs → /app/configs:ro
   │   │   └─► ./logs → /app/logs
   │   ├─► Set environment variables
   │   ├─► Expose port: 8000
   │   ├─► depends_on: ollama (healthy)
   │   ├─► Wait for health check (30s intervals)
   │   └─► Status: healthy
   │
   └─► Start Model Init container
       ├─► Pull image: ollama/ollama:latest
       ├─► depends_on: ollama (healthy)
       ├─► Run once:
       │   ├─► ollama pull bge-m3:latest
       │   └─► ollama pull llama3.1:8b-instruct-q4_k_m
       └─► Exit (restart: no)

2. All services ready
   │
   ├─► Ollama: http://localhost:11434 ✓
   ├─► Backend: http://localhost:8000 ✓
   └─► Models: bge-m3, llama3.1 ✓
```

## Security Architecture

```
┌────────────────────────────────────────────┐
│          Security Layers                   │
└────────────────────────────────────────────┘

1. Network Isolation
   │
   ├─► External access only via exposed ports
   ├─► Internal services use bridge network
   └─► Service-to-service communication isolated

2. User Permissions
   │
   ├─► Backend runs as non-root (raguser, UID 1000)
   ├─► File permissions set to 1000:1000
   └─► Read-only config mounts (:ro)

3. CORS Protection
   │
   ├─► Configured allowed origins
   ├─► Credentials handling
   └─► Method/header restrictions

4. Health Monitoring
   │
   ├─► Continuous health checks
   ├─► Automatic restart on failure
   └─► Logging all requests

5. Data Isolation
   │
   ├─► Volumes for persistent data
   ├─► Bind mounts for controlled access
   └─► No sensitive data in images
```

## Scaling Architecture (Future)

```
┌────────────────────────────────────────────┐
│      Horizontal Scaling (Future)           │
└────────────────────────────────────────────┘

                 ┌─────────────┐
                 │  Load       │
                 │  Balancer   │
                 │  (nginx)    │
                 └──────┬──────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
   ┌────▼────┐    ┌────▼────┐    ┌────▼────┐
   │ Backend │    │ Backend │    │ Backend │
   │ (1)     │    │ (2)     │    │ (3)     │
   └────┬────┘    └────┬────┘    └────┬────┘
        │               │               │
        └───────────────┼───────────────┘
                        │
                   ┌────▼────┐
                   │ Ollama  │
                   │ (Shared)│
                   └─────────┘
```

---

**Architecture Version**: 1.0.0
**Last Updated**: 2025-09-30
**Docker Compose Version**: 3.8
