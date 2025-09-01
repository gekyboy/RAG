from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, status

from .config import get_settings

router = APIRouter()
settings = get_settings()
API_BASE = settings.api_base

# Configure local-only telemetry logger (rotating) when enabled
_logger: logging.Logger | None = None

if settings.enable_local_telemetry:
    logs_dir = Path(settings.logs_dir)
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "telemetry.ndjson"

    _logger = logging.getLogger("local_telemetry")
    _logger.setLevel(logging.INFO)
    # Avoid duplicate handlers if reloaded
    if not any(isinstance(h, RotatingFileHandler) for h in _logger.handlers):
        handler = RotatingFileHandler(str(log_path), maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        # We log JSON strings directly
        formatter = logging.Formatter("%(message)s")
        handler.setFormatter(formatter)
        _logger.addHandler(handler)


@router.post(f"{API_BASE}/telemetry/local")
async def telemetry_local(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """
    Accepts arbitrary JSON payload and writes it as a JSON line into ./logs/telemetry.ndjson
    ONLY when ENABLE_LOCAL_TELEMETRY=1. Otherwise returns 404.
    """
    if not settings.enable_local_telemetry or _logger is None:
        # Explicitly hide endpoint when disabled
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Telemetry disabled")

    try:
        _logger.info(json.dumps(payload, ensure_ascii=False))
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
