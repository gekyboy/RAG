from __future__ import annotations

import time
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import (
    HealthResponse,
    PublicConfig,
    build_public_config,
    get_settings,
)
from .routes_chat import router as chat_router
from .routes_uploads import router as uploads_router
from .routes_telemetry import router as telemetry_router

# Load settings once (cached via get_settings)
_settings = get_settings()
API_BASE = _settings.api_base

app = FastAPI(
    title="RAG Local Server",
    description="FastAPI service wrapping local RAG pipeline with SSE and utilities",
    version="0.1.0",
    docs_url=f"{API_BASE}/docs",
    openapi_url=f"{API_BASE}/openapi.json",
    redoc_url=f"{API_BASE}/redoc",
)

# CORS: restricted to configured origins (default http://localhost:3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get(f"{API_BASE}/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", time=time.time())


@app.get(f"{API_BASE}/config", response_model=PublicConfig)
def public_config() -> PublicConfig:
    # Exposes only safe, UI-needed flags and server info
    return build_public_config(_settings)


# Include routers
app.include_router(chat_router)
app.include_router(uploads_router)
app.include_router(telemetry_router)

# Optional: allow running directly for local dev
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=_settings.host,  # defaults to 127.0.0.1
        port=_settings.port,  # defaults to 8000
        reload=True,
    )
