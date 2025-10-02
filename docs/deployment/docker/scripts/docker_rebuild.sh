#!/bin/bash
# Docker Rebuild Script - Rebuild and restart all RAG services
# Usage: ./scripts/docker_rebuild.sh [--no-cache]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "================================"
echo "Rebuilding RAG Docker Services"
echo "================================"
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "Error: Docker is not running. Please start Docker Desktop."
    exit 1
fi

# Parse arguments
NO_CACHE_FLAG=""
if [[ "$1" == "--no-cache" ]]; then
    NO_CACHE_FLAG="--no-cache"
    echo "Building without cache (fresh build)..."
fi

# Stop existing services
echo "Stopping existing services..."
docker-compose down

# Remove existing backend image
echo ""
echo "Removing old images..."
docker-compose rm -f backend 2>/dev/null || true
docker rmi -f rag-backend 2>/dev/null || true

# Rebuild services
echo ""
echo "Rebuilding services..."
if [[ -n "$NO_CACHE_FLAG" ]]; then
    docker-compose build --no-cache
else
    docker-compose build
fi

# Start services
echo ""
echo "Starting services..."
docker-compose up -d

echo ""
echo "Waiting for services to be healthy..."
sleep 5

# Check service health
echo ""
echo "Checking Ollama health..."
for i in {1..30}; do
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "✓ Ollama is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "✗ Ollama failed to start"
        docker-compose logs ollama
        exit 1
    fi
    sleep 2
done

echo ""
echo "Checking Backend health..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✓ Backend is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "✗ Backend failed to start"
        docker-compose logs backend
        exit 1
    fi
    sleep 2
done

echo ""
echo "================================"
echo "Rebuild completed successfully!"
echo "================================"
echo ""
echo "Service Status:"
docker-compose ps
echo ""
echo "View logs with:"
echo "  docker-compose logs -f [service_name]"
echo ""
