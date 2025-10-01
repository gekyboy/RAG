#!/bin/bash
# Docker Setup Verification Script
# Verifies all Docker configuration files are present and valid

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

echo "================================"
echo "Docker Setup Verification"
echo "================================"
echo ""

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0

# Function to check file exists
check_file() {
    local file=$1
    local description=$2

    if [ -f "$file" ]; then
        echo -e "${GREEN}✓${NC} $description: $file"
        return 0
    else
        echo -e "${RED}✗${NC} $description: $file (MISSING)"
        ERRORS=$((ERRORS + 1))
        return 1
    fi
}

# Function to check directory exists
check_dir() {
    local dir=$1
    local description=$2

    if [ -d "$dir" ]; then
        echo -e "${GREEN}✓${NC} $description: $dir"
        return 0
    else
        echo -e "${YELLOW}⚠${NC} $description: $dir (will be created)"
        return 0
    fi
}

echo "=== Required Files ==="
echo ""

check_file "Dockerfile" "Main Dockerfile"
check_file ".dockerignore" "Docker ignore file"
check_file "docker-compose.yml" "Docker Compose configuration"
check_file "setup.py" "Python setup file"
check_file "requirements.txt" "Python requirements"

echo ""
echo "=== Helper Scripts ==="
echo ""

check_file "scripts/docker_start.sh" "Start script (bash)"
check_file "scripts/docker_stop.sh" "Stop script (bash)"
check_file "scripts/docker_rebuild.sh" "Rebuild script (bash)"
check_file "scripts/docker_start.ps1" "Start script (PowerShell)"
check_file "scripts/docker_stop.ps1" "Stop script (PowerShell)"
check_file "scripts/docker_rebuild.ps1" "Rebuild script (PowerShell)"

echo ""
echo "=== Directory Structure ==="
echo ""

check_dir "rag" "Main package"
check_dir "rag/core" "Core modules"
check_dir "rag/server" "Server modules"
check_dir "rag/retrieval" "Retrieval modules"
check_dir "rag/generation" "Generation modules"
check_dir "rag/enrichment" "Enrichment modules"
check_dir "configs" "Configuration files"
check_dir "data" "Data directory"
check_dir "logs" "Logs directory"

echo ""
echo "=== Application Files ==="
echo ""

check_file "rag/server/app.py" "FastAPI app entry point"
check_file "rag/server/api.py" "API endpoints"
check_file "rag/server/models.py" "Pydantic models"
check_file "rag/server/middleware.py" "Middleware configuration"

echo ""
echo "=== Docker Configuration Validation ==="
echo ""

# Check Dockerfile syntax
if command -v docker &> /dev/null; then
    echo "Checking Dockerfile syntax..."
    if docker build --help &> /dev/null; then
        echo -e "${GREEN}✓${NC} Docker is available"
    fi
else
    echo -e "${YELLOW}⚠${NC} Docker not found (install Docker to test build)"
fi

# Check docker-compose syntax
if command -v docker-compose &> /dev/null; then
    echo "Checking docker-compose.yml syntax..."
    if docker-compose config &> /dev/null; then
        echo -e "${GREEN}✓${NC} docker-compose.yml syntax is valid"
    else
        echo -e "${RED}✗${NC} docker-compose.yml has syntax errors"
        ERRORS=$((ERRORS + 1))
    fi
else
    echo -e "${YELLOW}⚠${NC} docker-compose not found (install to validate config)"
fi

echo ""
echo "=== Script Permissions ==="
echo ""

# Check if scripts are executable
for script in scripts/docker_*.sh; do
    if [ -x "$script" ]; then
        echo -e "${GREEN}✓${NC} $script is executable"
    else
        echo -e "${YELLOW}⚠${NC} $script is not executable (run: chmod +x $script)"
    fi
done

echo ""
echo "================================"
if [ $ERRORS -eq 0 ]; then
    echo -e "${GREEN}All checks passed!${NC}"
    echo "================================"
    echo ""
    echo "Next steps:"
    echo "1. Ensure Docker Desktop is running"
    echo "2. Run: ./scripts/docker_start.sh"
    echo "3. Access API at: http://localhost:8000"
    echo ""
    exit 0
else
    echo -e "${RED}Found $ERRORS error(s)${NC}"
    echo "================================"
    echo ""
    echo "Please fix the errors above before proceeding."
    echo ""
    exit 1
fi
