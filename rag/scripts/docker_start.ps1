# PowerShell script for Windows users
# Docker Start Script - Start all RAG services
# Usage: .\scripts\docker_start.ps1 [-Build]

param(
    [switch]$Build
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Starting RAG Docker Services" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
try {
    docker info | Out-Null
} catch {
    Write-Host "Error: Docker is not running. Please start Docker Desktop." -ForegroundColor Red
    exit 1
}

# Create necessary directories
Write-Host "Creating required directories..."
New-Item -ItemType Directory -Force -Path "data\corpus" | Out-Null
New-Item -ItemType Directory -Force -Path "data\enriched" | Out-Null
New-Item -ItemType Directory -Force -Path "data\indices" | Out-Null
New-Item -ItemType Directory -Force -Path "logs" | Out-Null

# Start services
Write-Host ""
if ($Build) {
    Write-Host "Building images before starting..."
    docker-compose up -d --build
} else {
    Write-Host "Starting Docker Compose services..."
    docker-compose up -d
}

Write-Host ""
Write-Host "Waiting for services to be healthy..."
Start-Sleep -Seconds 5

# Check service health
Write-Host ""
Write-Host "Service Status:" -ForegroundColor Yellow
Write-Host "---------------"
docker-compose ps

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
        # Ignore errors, keep trying
    }
    Start-Sleep -Seconds 2
}

if (-not $ollamaReady) {
    Write-Host "✗ Ollama failed to start" -ForegroundColor Red
    exit 1
}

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
        # Ignore errors, keep trying
    }
    Start-Sleep -Seconds 2
}

if (-not $backendReady) {
    Write-Host "✗ Backend failed to start" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "================================" -ForegroundColor Green
Write-Host "All services started successfully!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
Write-Host ""
Write-Host "Access points:" -ForegroundColor Yellow
Write-Host "  - Backend API: http://localhost:8000"
Write-Host "  - API Docs: http://localhost:8000/docs"
Write-Host "  - Ollama: http://localhost:11434"
Write-Host ""
Write-Host "View logs with:" -ForegroundColor Yellow
Write-Host "  docker-compose logs -f [service_name]"
Write-Host ""
Write-Host "Stop services with:" -ForegroundColor Yellow
Write-Host "  .\scripts\docker_stop.ps1"
Write-Host ""
