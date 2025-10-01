# Multi-stage Dockerfile for RAG Backend Service
# Stage 1: Build stage with all dependencies
FROM python:3.11-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY requirements.txt setup.py ./
COPY rag/ ./rag/

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e . && \
    pip install --no-cache-dir pytest pytest-asyncio pytest-cov

# Stage 2: Runtime stage (minimal)
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies only
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd -m -u 1000 raguser && \
    chown -R raguser:raguser /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY --chown=raguser:raguser rag/ ./rag/
COPY --chown=raguser:raguser configs/ ./configs/
COPY --chown=raguser:raguser scripts/ ./scripts/
COPY --chown=raguser:raguser setup.py ./

# Create necessary directories
RUN mkdir -p /app/data/corpus /app/data/enriched /app/data/indices /app/logs && \
    chown -R raguser:raguser /app/data /app/logs

# Switch to non-root user
USER raguser

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    OLLAMA_HOST=http://host.docker.internal:11434

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command: Run FastAPI server
CMD ["uvicorn", "rag.server.app:app", "--host", "0.0.0.0", "--port", "8000"]
