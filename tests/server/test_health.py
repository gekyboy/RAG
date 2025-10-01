from __future__ import annotations

import pytest

# Uses async_client from tests/python/conftest.py


@pytest.mark.asyncio
async def test_health_ok(async_client):
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, dict)
    assert data.get("status") in ["ok", "degraded", "error"]
    # Should have ollama_connected field
    assert "ollama_connected" in data
    assert isinstance(data["ollama_connected"], bool)
