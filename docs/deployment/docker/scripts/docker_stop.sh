#!/bin/bash
# Docker Stop Script - Stop all RAG services
# Usage: ./scripts/docker_stop.sh [--remove-volumes]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "================================"
echo "Stopping RAG Docker Services"
echo "================================"
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "Error: Docker is not running."
    exit 1
fi

# Parse arguments
REMOVE_VOLUMES=false
if [[ "$1" == "--remove-volumes" ]]; then
    REMOVE_VOLUMES=true
    echo "Warning: This will remove all Docker volumes (model data will be deleted)"
    read -p "Are you sure? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
fi

# Stop services
echo "Stopping services..."
docker-compose down

# Remove volumes if requested
if [[ "$REMOVE_VOLUMES" == true ]]; then
    echo "Removing volumes..."
    docker-compose down -v
    echo "✓ Volumes removed"
fi

echo ""
echo "================================"
echo "All services stopped successfully!"
echo "================================"
echo ""

# Show any remaining containers
RUNNING=$(docker-compose ps -q 2>/dev/null | wc -l)
if [ "$RUNNING" -gt 0 ]; then
    echo "Warning: Some containers are still running:"
    docker-compose ps
else
    echo "No containers running."
fi

echo ""
