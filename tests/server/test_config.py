from __future__ import annotations

import pytest

from apps.server.config import get_settings


# Uses async_client from tests/python/conftest.py


@pytest.mark.asyncio
async def test_config_endpoint_coherence(async_client):
    resp = await async_client.get("/api/config")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, dict)

    s = get_settings()

    # Top-level flags
    assert data["profile_switch"] == s.profile_switch
    assert data["enable_sources_panel"] == s.enable_sources_panel
    assert data["enable_conv_sidebar"] == s.enable_conv_sidebar
    assert data["dev_mode_mocks"] == s.dev_mode_mocks
    assert data["enable_local_telemetry"] == s.enable_local_telemetry
    assert data["enable_uploads_placeholder"] == s.enable_uploads_placeholder

    # Uploads block
    uploads = data.get("uploads")
    assert isinstance(uploads, dict)
    assert uploads["maxFiles"] == s.max_pdf_files
    assert uploads["maxPdfSizeBytes"] == s.max_pdf_size_bytes
    assert uploads["allowedMimeTypes"] == s.allowed_mime_types

    # Server block
    server = data.get("server")
    assert isinstance(server, dict)
    assert server["host"] == s.host
    assert server["port"] == s.port
    assert server["cors"] == s.cors_origins
    assert server["apiBase"] == s.api_base
    assert server["baseUrl"] == f"http://{s.host}:{s.port}"
