# PowerShell script for Windows users
# Docker Rebuild Script - Rebuild and restart all RAG services
# Usage: .\scripts\docker_rebuild.ps1 [-NoCache]

param(
    [switch]$NoCache
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Rebuilding RAG Docker Services" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
try {
    docker info | Out-Null
} catch {
    Write-Host "Error: Docker is not running. Please start Docker Desktop." -ForegroundColor Red
    exit 1
}

if ($NoCache) {
    Write-Host "Building without cache (fresh build)..." -ForegroundColor Yellow
}

# Stop existing services
Write-Host "Stopping existing services..."
docker-compose down

# Remove existing backend image
Write-Host ""
Write-Host "Removing old images..."
docker-compose rm -f backend 2>$null
docker rmi -f rag-backend 2>$null

# Rebuild services
Write-Host ""
Write-Host "Rebuilding services..."
if ($NoCache) {
    docker-compose build --no-cache
} else {
    docker-compose build
}

# Start services
Write-Host ""
Write-Host "Starting services..."
docker-compose up -d

Write-Host ""
Write-Host "Waiting for services to be healthy..."
Start-Sleep -Seconds 5

# Check Ollama health
Write-Host ""
Write-Host "Checking Ollama health..."
$ollamaReady = $false
for ($i = 1; $i -le 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) {
            Write-Host "✓ Ollama is ready" -ForegroundColor Green
            $ollamaReady = $true
            break
        }
    } catch {
        # Keep trying
    }
    Start-Sleep -Seconds 2
}

if (-not $ollamaReady) {
    Write-Host "✗ Ollama failed to start" -ForegroundColor Red
    Write-Host "Showing Ollama logs:" -ForegroundColor Yellow
    docker-compose logs ollama
    exit 1
}

# Check Backend health
Write-Host ""
Write-Host "Checking Backend health..."
$backendReady = $false
for ($i = 1; $i -le 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) {
            Write-Host "✓ Backend is ready" -ForegroundColor Green
            $backendReady = $true
            break
        }
    } catch {
        # Keep trying
    }
    Start-Sleep -Seconds 2
}

if (-not $backendReady) {
    Write-Host "✗ Backend failed to start" -ForegroundColor Red
    Write-Host "Showing Backend logs:" -ForegroundColor Yellow
    docker-compose logs backend
    exit 1
}

Write-Host ""
Write-Host "================================" -ForegroundColor Green
Write-Host "Rebuild completed successfully!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
Write-Host ""
Write-Host "Service Status:" -ForegroundColor Yellow
docker-compose ps
Write-Host ""
Write-Host "View logs with:" -ForegroundColor Yellow
Write-Host "  docker-compose logs -f [service_name]"
Write-Host ""
