from __future__ import annotations

import sys
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import FastAPI
import httpx

# Ensure repository root is on sys.path for imports (pytest can run from various cwd)
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Add rag package to path
_RAG_PATH = _REPO_ROOT / "rag"
if str(_RAG_PATH) not in sys.path:
    sys.path.insert(0, str(_RAG_PATH))

# Import FastAPI app from correct location
from rag.server.api import app as fastapi_app  # noqa: E402


@pytest.fixture(scope="session")
def app() -> FastAPI:
    """Provide the FastAPI application for ASGI tests."""
    return fastapi_app


@pytest_asyncio.fixture
async def async_client(app: FastAPI):
    """
    Async HTTPX client wired to the FastAPI ASGI app.
    Use this to perform requests without network I/O.
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
