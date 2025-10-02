# Docker Quick Start Guide

Fast deployment guide for the RAG system using Docker.

## Prerequisites

✅ Docker Desktop installed and running
✅ 8GB+ RAM available
✅ 20GB+ disk space

## 30-Second Start

```bash
# Clone and navigate
cd rag/

# Start everything (Linux/Mac)
./scripts/docker_start.sh

# OR Windows
.\scripts\docker_start.ps1

# Access
# API: http://localhost:8000/docs
```

## Common Commands

### Start Services
```bash
# Linux/Mac
./scripts/docker_start.sh

# Windows
.\scripts\docker_start.ps1

# Manual
docker-compose up -d
```

### Stop Services
```bash
# Linux/Mac
./scripts/docker_stop.sh

# Windows
.\scripts\docker_stop.ps1

# Manual
docker-compose down
```

### View Logs
```bash
# All services
docker-compose logs -f

# Backend only
docker-compose logs -f backend

# Ollama only
docker-compose logs -f ollama
```

### Rebuild
```bash
# Linux/Mac
./scripts/docker_rebuild.sh

# Windows
.\scripts\docker_rebuild.ps1
```

### Verify Setup
```bash
./scripts/verify_docker_setup.sh
```

## Test API

```bash
# Health check
curl http://localhost:8000/health

# Query RAG
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the luminosity limit?", "top_k": 5}'

# Interactive docs
# Open: http://localhost:8000/docs
```

## Services

| Service | URL | Description |
|---------|-----|-------------|
| Backend | http://localhost:8000 | RAG API |
| Docs | http://localhost:8000/docs | Interactive API docs |
| Ollama | http://localhost:11434 | LLM backend |

## Troubleshooting

### Docker Not Running
```bash
# Start Docker Desktop manually
# Then try again
```

### Port Already in Use
```bash
# Find process on port 8000
lsof -i :8000  # Linux/Mac
netstat -ano | findstr :8000  # Windows

# Kill or change port in docker-compose.yml
```

### Models Not Downloaded
```bash
# Pull models manually
docker-compose exec ollama ollama pull bge-m3:latest
docker-compose exec ollama ollama pull llama3.1:8b-instruct-q4_k_m
```

### Service Unhealthy
```bash
# Check logs
docker-compose logs backend

# Restart
docker-compose restart backend
```

## File Structure

```
rag/
├── Dockerfile                 # Backend image
├── docker-compose.yml         # Service orchestration
├── .dockerignore             # Build optimization
├── scripts/
│   ├── docker_start.sh       # Start (Linux/Mac)
│   ├── docker_start.ps1      # Start (Windows)
│   ├── docker_stop.sh        # Stop (Linux/Mac)
│   ├── docker_stop.ps1       # Stop (Windows)
│   ├── docker_rebuild.sh     # Rebuild (Linux/Mac)
│   ├── docker_rebuild.ps1    # Rebuild (Windows)
│   └── verify_docker_setup.sh # Verify
├── data/                      # Mounted data
├── configs/                   # Mounted configs
└── logs/                      # Application logs
```

## Environment Variables

Override in `.env` file or docker-compose.yml:

```bash
HOST=0.0.0.0
PORT=8000
OLLAMA_HOST=http://ollama:11434
CORS_ORIGINS=http://localhost:3000
```

## Full Documentation

See `DOCKER_DEPLOYMENT.md` for complete guide including:
- Production deployment
- Security hardening
- Scaling
- Advanced configuration

## Support

- **Issues**: Check `docker-compose logs`
- **Syntax**: Run `./scripts/verify_docker_setup.sh`
- **Full Guide**: Read `DOCKER_DEPLOYMENT.md`

---

**Quick Reference** | Version 1.0.0 | 2025-09-30
