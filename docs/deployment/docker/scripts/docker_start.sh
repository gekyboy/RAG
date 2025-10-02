#!/bin/bash
# Docker Start Script - Start all RAG services
# Usage: ./scripts/docker_start.sh [--build]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "================================"
echo "Starting RAG Docker Services"
echo "================================"
echo ""

# Parse arguments
BUILD_FLAG=""
if [[ "$1" == "--build" ]]; then
    BUILD_FLAG="--build"
    echo "Building images before starting..."
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "Error: Docker is not running. Please start Docker Desktop."
    exit 1
fi

# Create necessary directories
echo "Creating required directories..."
mkdir -p data/corpus data/enriched data/indices logs

# Start services
echo ""
echo "Starting Docker Compose services..."
if [[ -n "$BUILD_FLAG" ]]; then
    docker-compose up -d --build
else
    docker-compose up -d
fi

echo ""
echo "Waiting for services to be healthy..."
sleep 5

# Check service health
echo ""
echo "Service Status:"
echo "---------------"
docker-compose ps

echo ""
echo "Checking Ollama health..."
for i in {1..30}; do
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "✓ Ollama is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "✗ Ollama failed to start"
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
        exit 1
    fi
    sleep 2
done

echo ""
echo "================================"
echo "All services started successfully!"
echo "================================"
echo ""
echo "Access points:"
echo "  - Backend API: http://localhost:8000"
echo "  - API Docs: http://localhost:8000/docs"
echo "  - Ollama: http://localhost:11434"
echo ""
echo "View logs with:"
echo "  docker-compose logs -f [service_name]"
echo ""
echo "Stop services with:"
echo "  ./scripts/docker_stop.sh"
echo ""
