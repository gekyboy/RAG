# PowerShell script for Windows users
# Docker Stop Script - Stop all RAG services
# Usage: .\scripts\docker_stop.ps1 [-RemoveVolumes]

param(
    [switch]$RemoveVolumes
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot

Write-Host "================================" -ForegroundColor Cyan
Write-Host "Stopping RAG Docker Services" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
try {
    docker info | Out-Null
} catch {
    Write-Host "Error: Docker is not running." -ForegroundColor Red
    exit 1
}

# Handle volume removal
if ($RemoveVolumes) {
    Write-Host "Warning: This will remove all Docker volumes (model data will be deleted)" -ForegroundColor Yellow
    $confirmation = Read-Host "Are you sure? (y/N)"
    if ($confirmation -ne 'y' -and $confirmation -ne 'Y') {
        Write-Host "Aborted." -ForegroundColor Yellow
        exit 0
    fi
}

# Stop services
Write-Host "Stopping services..."
if ($RemoveVolumes) {
    docker-compose down -v
    Write-Host "✓ Volumes removed" -ForegroundColor Green
} else {
    docker-compose down
}

Write-Host ""
Write-Host "================================" -ForegroundColor Green
Write-Host "All services stopped successfully!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
Write-Host ""

# Show any remaining containers
$running = (docker-compose ps -q 2>$null | Measure-Object).Count
if ($running -gt 0) {
    Write-Host "Warning: Some containers are still running:" -ForegroundColor Yellow
    docker-compose ps
} else {
    Write-Host "No containers running." -ForegroundColor Green
}

Write-Host ""
