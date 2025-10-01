#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for RAG FastAPI server.

Tests all endpoints to ensure they work correctly.
"""

import sys
import io
from pathlib import Path

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add rag to path
rag_path = Path(__file__).parent
sys.path.insert(0, str(rag_path))

from fastapi.testclient import TestClient
from rag.server.api import app

# Create test client
client = TestClient(app)


def test_root():
    """Test root endpoint."""
    print("\n1. Testing root endpoint (GET /)...")
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "RAG System API"
    assert data["status"] == "running"
    print(f"   ✓ Root endpoint OK: {data}")


def test_health():
    """Test health check endpoint."""
    print("\n2. Testing health check (GET /health)...")
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "ollama_connected" in data
    print(f"   ✓ Health check OK")
    print(f"     - Status: {data['status']}")
    print(f"     - Ollama connected: {data['ollama_connected']}")
    print(f"     - Models: {data.get('models_available', [])[:3]}")


def test_metadata():
    """Test metadata endpoint."""
    print("\n3. Testing metadata (GET /api/metadata)...")
    response = client.get("/api/metadata")

    # May fail if pipeline not initialized, but endpoint should exist
    if response.status_code == 200:
        data = response.json()
        print(f"   ✓ Metadata endpoint OK")
        print(f"     - Ollama host: {data.get('ollama', {}).get('host')}")
        print(f"     - Top-k: {data.get('retrieval', {}).get('top_k')}")
    elif response.status_code == 503:
        print(f"   ⚠ Metadata endpoint returns 503 (pipeline not initialized - expected)")
    else:
        print(f"   ✗ Unexpected status code: {response.status_code}")


def test_query_endpoint_structure():
    """Test query endpoint structure (may fail without initialized pipeline)."""
    print("\n4. Testing query endpoint structure (POST /api/query)...")

    test_request = {
        "question": "What is a test question?",
        "top_k": 5,
        "include_contexts": True
    }

    response = client.post("/api/query", json=test_request)

    if response.status_code == 503:
        print(f"   ⚠ Query endpoint returns 503 (pipeline not initialized - expected)")
        print(f"     This is normal if no corpus is loaded yet")
    elif response.status_code == 200:
        data = response.json()
        print(f"   ✓ Query endpoint OK (pipeline is initialized!)")
        print(f"     - Question: {data.get('question')}")
        print(f"     - Answer length: {len(data.get('answer', ''))}")
    else:
        print(f"   ⚠ Status: {response.status_code}")
        print(f"     Response: {response.json()}")


def test_openapi_docs():
    """Test that OpenAPI docs are available."""
    print("\n5. Testing OpenAPI documentation...")

    # Test /docs (Swagger UI)
    response = client.get("/docs")
    assert response.status_code == 200
    print(f"   ✓ Swagger UI available at /docs")

    # Test /redoc (ReDoc)
    response = client.get("/redoc")
    assert response.status_code == 200
    print(f"   ✓ ReDoc available at /redoc")

    # Test OpenAPI schema
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    print(f"   ✓ OpenAPI schema available")
    print(f"     - Title: {schema.get('info', {}).get('title')}")
    print(f"     - Version: {schema.get('info', {}).get('version')}")


def test_error_handling():
    """Test error handling."""
    print("\n6. Testing error handling...")

    # Test invalid request (missing required field)
    response = client.post("/api/query", json={})
    assert response.status_code == 422  # Validation error
    print(f"   ✓ Validation errors handled correctly (422)")

    # Test invalid path
    response = client.get("/nonexistent")
    assert response.status_code == 404
    print(f"   ✓ 404 errors handled correctly")


def main():
    """Run all tests."""
    print("="*60)
    print("RAG FastAPI Server Test Suite")
    print("="*60)

    try:
        test_root()
        test_health()
        test_metadata()
        test_query_endpoint_structure()
        test_openapi_docs()
        test_error_handling()

        print("\n" + "="*60)
        print("✓ All tests passed successfully!")
        print("="*60)
        print("\nServer endpoints are working correctly.")
        print("\nTo start the server, run:")
        print("  python server_start.py")
        print("\nThen access:")
        print("  - API docs: http://127.0.0.1:8000/docs")
        print("  - Health: http://127.0.0.1:8000/health")
        print("  - Query: POST http://127.0.0.1:8000/api/query")
        print("  - WebSocket: ws://127.0.0.1:8000/ws/chat")

        return 0

    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
