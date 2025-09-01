from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List

import os
from pydantic import BaseModel


class Settings(BaseModel):
    # Server
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))

    # CORS
    cors_origins: List[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
        if o.strip()
    ]

    # Feature flags
    dev_mode_mocks: bool = os.getenv("DEV_MODE_MOCKS", "0") == "1"
    enable_local_telemetry: bool = os.getenv("ENABLE_LOCAL_TELEMETRY", "0") == "1"
    enable_uploads_placeholder: bool = os.getenv("ENABLE_UPLOADS_PLACEHOLDER", "1") == "1"
    profile_switch: bool = os.getenv("PROFILE_SWITCH", "1") == "1"
    enable_sources_panel: bool = os.getenv("ENABLE_SOURCES_PANEL", "1") == "1"
    enable_conv_sidebar: bool = os.getenv("ENABLE_CONV_SIDEBAR", "1") == "1"

    # Upload constraints
    max_pdf_files: int = int(os.getenv("UPLOADS_MAX_FILES", "10"))
    max_pdf_size_bytes: int = int(os.getenv("UPLOADS_MAX_PDF_SIZE_MB", "25")) * 1024 * 1024
    allowed_mime_types: List[str] = ["application/pdf"]

    # Paths
    staging_dir: str = os.getenv("STAGING_DIR", "./staging")
    logs_dir: str = os.getenv("LOGS_DIR", "./logs")

    # API
    api_base: str = "/api"


class HealthResponse(BaseModel):
    status: str
    time: float


class PublicConfig(BaseModel):
    profile_switch: bool
    enable_sources_panel: bool
    enable_conv_sidebar: bool
    dev_mode_mocks: bool
    enable_local_telemetry: bool
    enable_uploads_placeholder: bool
    uploads: Dict[str, Any]
    server: Dict[str, Any]


@lru_cache()
def get_settings() -> Settings:
    # Cached settings (immutable for process lifetime)
    return Settings()


def build_public_config(settings: Settings | None = None) -> PublicConfig:
    s = settings or get_settings()
    return PublicConfig(
        profile_switch=s.profile_switch,
        enable_sources_panel=s.enable_sources_panel,
        enable_conv_sidebar=s.enable_conv_sidebar,
        dev_mode_mocks=s.dev_mode_mocks,
        enable_local_telemetry=s.enable_local_telemetry,
        enable_uploads_placeholder=s.enable_uploads_placeholder,
        uploads={
            "maxFiles": s.max_pdf_files,
            "maxPdfSizeBytes": s.max_pdf_size_bytes,
            "allowedMimeTypes": s.allowed_mime_types,
        },
        server={
            "host": s.host,
            "port": s.port,
            "cors": s.cors_origins,
            "baseUrl": f"http://{s.host}:{s.port}",
            "apiBase": s.api_base,
        },
    )
