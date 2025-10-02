# Docker Deployment Guide

Complete guide for deploying the RAG system using Docker and docker-compose.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Architecture](#architecture)
- [Services](#services)
- [Configuration](#configuration)
- [Helper Scripts](#helper-scripts)
- [Troubleshooting](#troubleshooting)
- [Production Deployment](#production-deployment)

## Prerequisites

### Required Software

- **Docker**: 20.10+ or Docker Desktop
- **Docker Compose**: 2.0+ (included with Docker Desktop)
- **Git**: For cloning the repository

### System Requirements

- **RAM**: Minimum 8GB, Recommended 16GB
- **Disk**: 20GB free space for models and data
- **CPU**: 4+ cores recommended
- **GPU**: Optional but recommended (NVIDIA with CUDA support)

### Verify Installation

```bash
# Check Docker version
docker --version
# Expected: Docker version 20.10.0 or higher

# Check Docker Compose version
docker-compose --version
# Expected: Docker Compose version 2.0.0 or higher

# Verify Docker is running
docker info
```

## Quick Start

### 1. Clone Repository

```bash
git clone <repository-url>
cd ragprojectovv/rag
```

### 2. Start Services

**Linux/Mac:**
```bash
./scripts/docker_start.sh
```

**Windows:**
```powershell
.\scripts\docker_start.ps1
```

**Manual (any platform):**
```bash
docker-compose up -d
```

### 3. Verify Services

The start script automatically checks service health. Manually verify:

```bash
# Check all services are running
docker-compose ps

# Check Ollama
curl http://localhost:11434/api/tags

# Check Backend
curl http://localhost:8000/health
```

### 4. Access Services

- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Ollama**: http://localhost:11434

## Architecture

### Service Overview

```
┌─────────────────────────────────────────┐
│         Docker Network (rag-network)    │
├─────────────────────────────────────────┤
│                                         │
│  ┌──────────┐      ┌──────────────┐   │
│  │  Ollama  │◄─────┤   Backend    │   │
│  │  :11434  │      │    :8000     │   │
│  └─────┬────┘      └──────┬───────┘   │
│        │                  │            │
│  ┌─────▼──────┐    ┌─────▼──────┐    │
│  │   Models   │    │    Data    │    │
│  │  (Volume)  │    │  (Mount)   │    │
│  └────────────┘    └────────────┘    │
└─────────────────────────────────────────┘
```

### Container Communication

- **Backend → Ollama**: Internal Docker network (http://ollama:11434)
- **Host → Backend**: Port mapping (localhost:8000)
- **Host → Ollama**: Port mapping (localhost:11434)

## Services

### 1. Ollama Service

**Purpose**: LLM inference backend for embeddings and generation

**Configuration:**
```yaml
image: ollama/ollama:latest
ports:
  - "11434:11434"
volumes:
  - ollama_data:/root/.ollama
```

**Features:**
- Persistent model storage
- GPU acceleration support
- Health checks
- Auto-restart

### 2. Backend Service

**Purpose**: RAG API server (FastAPI)

**Configuration:**
```yaml
build:
  context: .
  dockerfile: Dockerfile
ports:
  - "8000:8000"
volumes:
  - ./data:/app/data
  - ./configs:/app/configs:ro
  - ./logs:/app/logs
```

**Features:**
- Multi-stage build for optimization
- Non-root user execution
- Health checks
- Volume mounts for data persistence
- Auto-restart

### 3. Model Initialization Service

**Purpose**: One-time model download

**Configuration:**
```yaml
image: ollama/ollama:latest
depends_on:
  - ollama
restart: "no"
```

**Models Pulled:**
- `bge-m3:latest` - Embedding model
- `llama3.1:8b-instruct-q4_k_m` - Generation model

## Configuration

### Environment Variables

Create a `.env` file in the rag directory:

```bash
# Server Configuration
HOST=0.0.0.0
PORT=8000

# Ollama Configuration
OLLAMA_HOST=http://ollama:11434
OLLAMA_TIMEOUT=30
OLLAMA_MAX_RETRIES=3

# CORS Configuration
CORS_ORIGINS=http://localhost:3000,http://localhost:8000

# Feature Flags
DEV_MODE_MOCKS=0
ENABLE_LOCAL_TELEMETRY=1

# Logging
LOG_LEVEL=INFO
```

### Volume Mounts

**Data Directory:**
```
./data/
├── corpus/          # Source documents
├── enriched/        # Enriched corpus
└── indices/         # Vector indices
```

**Config Directory:**
```
./configs/
├── default.yaml     # Default configuration
├── fast.yaml        # Speed-optimized
└── quality.yaml     # Quality-optimized
```

**Logs Directory:**
```
./logs/
└── app.log         # Application logs
```

### GPU Support (Optional)

To enable GPU acceleration for Ollama:

**Docker Compose Modification:**
```yaml
ollama:
  image: ollama/ollama:latest
  runtime: nvidia  # Enable NVIDIA runtime
  deploy:
    resources:
      reservations:
        devices:
          - driver: nvidia
            count: all
            capabilities: [gpu]
```

**Prerequisites:**
- NVIDIA GPU with CUDA support
- NVIDIA Docker runtime installed
- nvidia-docker2 package

## Helper Scripts

### docker_start.sh / docker_start.ps1

Start all services with health checks.

**Usage:**
```bash
# Linux/Mac
./scripts/docker_start.sh [--build]

# Windows
.\scripts\docker_start.ps1 [-Build]
```

**Options:**
- `--build` / `-Build`: Rebuild images before starting

**What it does:**
1. Checks Docker is running
2. Creates necessary directories
3. Starts all services
4. Waits for health checks
5. Verifies connectivity

### docker_stop.sh / docker_stop.ps1

Stop all services.

**Usage:**
```bash
# Linux/Mac
./scripts/docker_stop.sh [--remove-volumes]

# Windows
.\scripts\docker_stop.ps1 [-RemoveVolumes]
```

**Options:**
- `--remove-volumes` / `-RemoveVolumes`: Delete volumes (WARNING: removes model data)

**What it does:**
1. Stops all containers
2. Optionally removes volumes
3. Shows remaining containers

### docker_rebuild.sh / docker_rebuild.ps1

Rebuild and restart services.

**Usage:**
```bash
# Linux/Mac
./scripts/docker_rebuild.sh [--no-cache]

# Windows
.\scripts\docker_rebuild.ps1 [-NoCache]
```

**Options:**
- `--no-cache` / `-NoCache`: Build without cache (fresh build)

**What it does:**
1. Stops existing services
2. Removes old images
3. Rebuilds containers
4. Starts services
5. Verifies health

## Common Operations

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend
docker-compose logs -f ollama

# Last 100 lines
docker-compose logs --tail=100 backend
```

### Execute Commands in Container

```bash
# Backend container
docker-compose exec backend bash

# Run RAG query
docker-compose exec backend python -m rag.scripts.query_rag \
  --corpus data/enriched/corpus.enriched.jsonl \
  --question "What is the luminosity limit?"

# Check installed packages
docker-compose exec backend pip list
```

### Update Configuration

```bash
# Edit configuration
nano configs/default.yaml

# Restart backend to apply changes
docker-compose restart backend
```

### Backup Data

```bash
# Backup data directory
tar -czf rag-data-backup.tar.gz data/

# Backup Ollama models
docker run --rm -v rag_ollama_data:/data -v $(pwd):/backup \
  alpine tar -czf /backup/ollama-models-backup.tar.gz -C /data .
```

## Troubleshooting

### Service Not Starting

**Check logs:**
```bash
docker-compose logs backend
docker-compose logs ollama
```

**Common issues:**
1. Port already in use
   ```bash
   # Find process using port 8000
   lsof -i :8000  # Linux/Mac
   netstat -ano | findstr :8000  # Windows
   ```

2. Insufficient memory
   ```bash
   # Check Docker resources
   docker stats
   ```

3. Ollama not ready
   ```bash
   # Check Ollama health
   curl http://localhost:11434/api/tags
   ```

### Models Not Loading

**Manual model pull:**
```bash
# Enter Ollama container
docker-compose exec ollama bash

# Pull models manually
ollama pull bge-m3:latest
ollama pull llama3.1:8b-instruct-q4_k_m

# Verify models
ollama list
```

### Backend Health Check Failing

**Check configuration:**
```bash
# Verify configs exist
docker-compose exec backend ls -la configs/

# Check Ollama connectivity from backend
docker-compose exec backend curl http://ollama:11434/api/tags
```

### Permission Issues

**Fix data directory permissions:**
```bash
# Linux/Mac
sudo chown -R 1000:1000 data/ logs/

# Inside container
docker-compose exec backend whoami
docker-compose exec backend ls -la /app/data
```

### Reset Everything

**Complete cleanup:**
```bash
# Stop all services
docker-compose down -v

# Remove all images
docker rmi rag-backend ollama/ollama

# Clean data (WARNING: deletes all data)
rm -rf data/* logs/*

# Rebuild from scratch
./scripts/docker_rebuild.sh --no-cache
```

## Production Deployment

### Security Hardening

1. **Use secrets for sensitive data:**
   ```yaml
   services:
     backend:
       secrets:
         - ollama_key
   secrets:
     ollama_key:
       file: ./secrets/ollama_key.txt
   ```

2. **Limit container capabilities:**
   ```yaml
   backend:
     cap_drop:
       - ALL
     cap_add:
       - NET_BIND_SERVICE
   ```

3. **Use read-only root filesystem:**
   ```yaml
   backend:
     read_only: true
     tmpfs:
       - /tmp
   ```

### Resource Limits

```yaml
backend:
  deploy:
    resources:
      limits:
        cpus: '4'
        memory: 8G
      reservations:
        cpus: '2'
        memory: 4G
```

### Logging Configuration

```yaml
backend:
  logging:
    driver: "json-file"
    options:
      max-size: "10m"
      max-file: "3"
```

### Monitoring

**Prometheus metrics:**
```yaml
backend:
  ports:
    - "8000:8000"
    - "9090:9090"  # Metrics endpoint
```

**Health checks:**
```bash
# Configure external monitoring
curl http://production-server:8000/health
```

### Scaling

**Multiple backend replicas:**
```bash
docker-compose up -d --scale backend=3
```

**Load balancer (nginx):**
```yaml
nginx:
  image: nginx:alpine
  ports:
    - "80:80"
  volumes:
    - ./nginx.conf:/etc/nginx/nginx.conf:ro
  depends_on:
    - backend
```

## Advanced Topics

### Custom Dockerfile Modifications

The Dockerfile uses multi-stage builds:

```dockerfile
# Stage 1: Builder (installs dependencies)
FROM python:3.11-slim AS builder
# ... build steps

# Stage 2: Runtime (minimal image)
FROM python:3.11-slim
# ... runtime setup
```

**Benefits:**
- Smaller final image
- Faster deployments
- Better security

### Network Configuration

**Custom network:**
```yaml
networks:
  rag-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.20.0.0/16
```

### Data Migration

**Export data from container:**
```bash
docker cp rag-backend:/app/data ./data-backup
```

**Import data to container:**
```bash
docker cp ./data-backup/. rag-backend:/app/data
```

## FAQ

**Q: How do I update to a new version?**
```bash
git pull origin main
./scripts/docker_rebuild.sh --no-cache
```

**Q: Can I use external Ollama instead of Docker?**

Yes, modify `docker-compose.yml`:
```yaml
backend:
  environment:
    - OLLAMA_HOST=http://host.docker.internal:11434
```

Then remove the ollama service and start external Ollama.

**Q: How do I add a new model?**
```bash
docker-compose exec ollama ollama pull <model-name>
```

**Q: What if I don't have GPU?**

The system works fine on CPU. Remove GPU-related config from docker-compose.yml.

**Q: How do I enable HTTPS?**

Use a reverse proxy (nginx, traefik) with SSL certificates.

## Support

- **Issues**: Create GitHub issue
- **Logs**: Always include `docker-compose logs` output
- **System Info**: Run `docker info` and `docker-compose version`

## License

See main project LICENSE file.

---

**Generated**: 2025-09-30
**Version**: 1.0.0
**Docker Compose Version**: 3.8
