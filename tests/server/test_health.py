from __future__ import annotations

import pytest

# Uses async_client from tests/python/conftest.py


@pytest.mark.asyncio
async def test_health_ok(async_client):
    resp = await async_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, dict)
    assert data.get("status") == "ok"
    # time should be a float timestamp (>= 0)
    assert isinstance(data.get("time"), (int, float))
    assert data["time"] >= 0
