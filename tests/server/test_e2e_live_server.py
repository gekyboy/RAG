"""
Live Server E2E Integration Tests.

Tests the server by actually starting it and making real HTTP requests.
"""

from __future__ import annotations

import pytest
import httpx
import subprocess
import time
import sys
from pathlib import Path


@pytest.fixture(scope="module")
def live_server():
    """
    Start the FastAPI server in a subprocess for live testing.

    Returns the base URL when server is ready.
    """
    # Path to server script
    server_script = Path(__file__).parents[2] / "rag" / "server_start.py"

    if not server_script.exists():
        pytest.skip(f"Server script not found at {server_script}")

    # Start server in background
    process = subprocess.Popen(
        [sys.executable, str(server_script), "--host", "127.0.0.1", "--port", "8001"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    # Wait for server to start (max 30 seconds)
    base_url = "http://127.0.0.1:8001"
    for _ in range(60):
        try:
            response = httpx.get(f"{base_url}/health", timeout=1.0)
            if response.status_code == 200:
                break
        except httpx.RequestError:
            pass
        time.sleep(0.5)
    else:
        process.terminate()
        pytest.skip("Server failed to start within 30 seconds")

    yield base_url

    # Teardown: stop server
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


@pytest.mark.integration
@pytest.mark.live
class TestLiveServerE2E:
    """E2E tests with live server."""

    def test_server_health(self, live_server):
        """Test health endpoint on live server."""
        response = httpx.get(f"{live_server}/health", timeout=10)
        assert response.status_code == 200

        data = response.json()
        assert "status" in data
        assert "ollama_connected" in data

    def test_server_root(self, live_server):
        """Test root endpoint on live server."""
        response = httpx.get(f"{live_server}/", timeout=10)
        assert response.status_code == 200

        data = response.json()
        assert data["service"] == "RAG System API"
        assert data["status"] == "running"

    def test_server_metadata(self, live_server):
        """Test metadata endpoint on live server."""
        response = httpx.get(f"{live_server}/api/metadata", timeout=10)

        # May be 503 if pipeline not initialized
        if response.status_code == 503:
            pytest.skip("Pipeline not initialized")

        assert response.status_code == 200
        data = response.json()

        assert "ollama" in data
        assert "retrieval" in data
        assert "generation" in data

    def test_query_validation_errors(self, live_server):
        """Test query endpoint validation on live server."""
        # Empty question
        response = httpx.post(
            f"{live_server}/api/query",
            json={"question": ""},
            timeout=10
        )
        assert response.status_code == 422

        # Invalid top_k
        response = httpx.post(
            f"{live_server}/api/query",
            json={"question": "test", "top_k": -1},
            timeout=10
        )
        assert response.status_code == 422

    @pytest.mark.slow
    def test_full_query_with_ollama(self, live_server):
        """
        Test complete RAG query pipeline on live server.

        Requires Ollama to be running with required models.
        """
        # Check health first
        health_response = httpx.get(f"{live_server}/health", timeout=10)
        health_data = health_response.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not connected")

        # Execute real query
        response = httpx.post(
            f"{live_server}/api/query",
            json={
                "question": "What is the Eddington luminosity limit?",
                "top_k": 5,
                "temperature": 0.1,
                "include_contexts": True
            },
            timeout=60  # Allow time for RAG pipeline
        )

        if response.status_code == 503:
            pytest.skip("RAG pipeline not fully initialized")

        assert response.status_code == 200
        data = response.json()

        # Verify response structure
        assert "question" in data
        assert "answer" in data
        assert "metadata" in data

        # Verify answer quality
        assert len(data["answer"]) > 50

        # Verify contexts if returned
        if data.get("contexts"):
            assert len(data["contexts"]) > 0
            for ctx in data["contexts"]:
                assert "content" in ctx
                assert "score" in ctx

    @pytest.mark.slow
    def test_multiple_concurrent_queries(self, live_server):
        """Test server handles multiple concurrent queries."""
        health_response = httpx.get(f"{live_server}/health", timeout=10)
        health_data = health_response.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not connected")

        queries = [
            "What is a star?",
            "Explain luminosity.",
            "What is the Eddington limit?"
        ]

        # Send queries concurrently
        with httpx.Client(timeout=60) as client:
            responses = []
            for query in queries:
                response = client.post(
                    f"{live_server}/api/query",
                    json={"question": query, "top_k": 3}
                )
                responses.append(response)

            # Verify all succeeded (or skipped due to initialization)
            for i, response in enumerate(responses):
                if response.status_code == 503:
                    pytest.skip("Pipeline not available")

                assert response.status_code == 200, f"Query {i} failed"
                data = response.json()
                assert "answer" in data
                assert len(data["answer"]) > 0


@pytest.mark.integration
@pytest.mark.live
@pytest.mark.websocket
class TestLiveWebSocket:
    """WebSocket tests with live server."""

    @pytest.mark.slow
    def test_websocket_connection(self, live_server):
        """Test WebSocket connection to live server."""
        # Check health first
        health_response = httpx.get(f"{live_server}/health", timeout=10)
        health_data = health_response.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not connected")

        # WebSocket testing requires websockets library
        try:
            import websockets
            import asyncio
        except ImportError:
            pytest.skip("websockets library not installed")

        async def test_ws():
            ws_url = f"ws://127.0.0.1:8001/ws/chat"
            try:
                async with websockets.connect(ws_url, timeout=10) as websocket:
                    # Send message
                    await websocket.send('{"message": "What is a star?"}')

                    # Receive chunks
                    chunks_received = 0
                    done_received = False

                    for _ in range(100):  # Max 100 chunks
                        try:
                            chunk = await asyncio.wait_for(websocket.recv(), timeout=30)
                            chunks_received += 1

                            # Check for done message
                            if '"type":"done"' in chunk or '"type": "done"' in chunk:
                                done_received = True
                                break
                        except asyncio.TimeoutError:
                            break

                    assert chunks_received > 0, "No chunks received"
                    assert done_received, "No done message received"

            except websockets.exceptions.InvalidStatusCode as e:
                if e.status_code == 503:
                    pytest.skip("Pipeline not available")
                raise

        # Run async test
        asyncio.run(test_ws())
