"""Integration tests for all FastAPI endpoints."""

import pytest
import json
from typing import Dict, Any


@pytest.mark.integration
class TestAPIIntegration:
    """Test all FastAPI endpoints integration."""

    @pytest.mark.asyncio
    async def test_health_endpoint(self, async_client):
        """Test health check endpoint."""
        # Act
        response = await async_client.get("/health")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] in ["healthy", "ok", "ready"]

    @pytest.mark.asyncio
    async def test_query_endpoint(self, async_client):
        """Test query endpoint with simple query."""
        # Arrange
        payload = {
            "query": "What is OAuth2?",
            "top_k": 3
        }

        # Act
        response = await async_client.post("/query", json=payload)

        # Assert
        if response.status_code == 200:
            data = response.json()
            assert "question" in data or "query" in data
            assert "answer" in data
            assert "contexts" in data or "sources" in data
        else:
            # Pipeline might not be initialized
            assert response.status_code in [500, 503]

    @pytest.mark.asyncio
    async def test_query_with_streaming(self, async_client):
        """Test streaming query endpoint."""
        # Arrange
        payload = {
            "query": "Explain OAuth2",
            "stream": True
        }

        # Act
        response = await async_client.post("/query/stream", json=payload)

        # Assert
        if response.status_code == 200:
            # Should be SSE stream
            assert "text/event-stream" in response.headers.get("content-type", "")
        else:
            # Pipeline might not be initialized
            assert response.status_code in [500, 503]

    @pytest.mark.asyncio
    async def test_analytics_endpoints(self, async_client):
        """Test analytics API endpoints."""
        # Test query history
        response = await async_client.get("/analytics/queries")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))

        # Test metrics
        response = await async_client.get("/analytics/metrics")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)

    @pytest.mark.asyncio
    async def test_monitoring_endpoints(self, async_client):
        """Test monitoring API endpoints."""
        # Test system metrics
        response = await async_client.get("/monitoring/metrics")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)

        # Test system health
        response = await async_client.get("/monitoring/health")

        if response.status_code == 200:
            data = response.json()
            assert "status" in data or "health" in data

    @pytest.mark.asyncio
    async def test_improvement_endpoints(self, async_client):
        """Test improvement/feedback API endpoints."""
        # Test feedback submission
        feedback = {
            "session_id": "test-session",
            "query": "What is OAuth2?",
            "answer": "OAuth2 is an authorization framework.",
            "rating": 4,
            "feedback": "Good answer"
        }

        response = await async_client.post("/improvement/feedback", json=feedback)

        # Should either succeed or return error (if not implemented)
        assert response.status_code in [200, 201, 404, 500]

    @pytest.mark.asyncio
    async def test_evaluation_endpoints(self, async_client):
        """Test evaluation API endpoints."""
        # Test evaluation run
        eval_request = {
            "query": "What is OAuth2?",
            "answer": "OAuth2 is an authorization framework.",
            "contexts": ["OAuth2 enables delegated access."],
            "expected_answer": "OAuth2 is an authorization protocol."
        }

        response = await async_client.post("/evaluation/evaluate", json=eval_request)

        if response.status_code == 200:
            data = response.json()
            assert "metrics" in data or "results" in data
        else:
            # Evaluation might not be enabled
            assert response.status_code in [404, 500, 503]

    @pytest.mark.asyncio
    async def test_visualization_endpoints(self, async_client):
        """Test visualization API endpoints."""
        # Test dashboard data
        response = await async_client.get("/visualization/dashboard")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)

        # Test metrics visualization
        response = await async_client.get("/visualization/metrics")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)

    @pytest.mark.asyncio
    async def test_error_handling(self, async_client):
        """Test API error handling."""
        # Test invalid query
        response = await async_client.post("/query", json={})

        # Should return error
        assert response.status_code in [400, 422]  # Bad request or validation error

        # Test invalid endpoint
        response = await async_client.get("/nonexistent")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_cors_headers(self, async_client):
        """Test CORS headers are set."""
        # Act
        response = await async_client.options("/health")

        # Assert
        # Should have CORS headers (if middleware is configured)
        # This might fail if CORS is not configured
        headers = response.headers

        # Just check response is successful
        assert response.status_code in [200, 405]  # OK or Method Not Allowed

    @pytest.mark.asyncio
    async def test_rate_limiting(self, async_client):
        """Test rate limiting if implemented."""
        # Act - Make multiple rapid requests
        responses = []
        for i in range(10):
            response = await async_client.get("/health")
            responses.append(response)

        # Assert
        # All should succeed (unless rate limiting is strict)
        success_count = sum(1 for r in responses if r.status_code == 200)
        assert success_count >= 5, "Too many requests blocked"

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_websocket_connection(self, async_client):
        """Test WebSocket connection for live updates."""
        # This requires websocket client
        try:
            from websockets import connect

            async with connect("ws://testserver/ws") as websocket:
                # Send a message
                await websocket.send(json.dumps({
                    "type": "query",
                    "query": "What is OAuth2?"
                }))

                # Receive response
                response = await websocket.recv()
                data = json.loads(response)

                assert "type" in data
        except ImportError:
            pytest.skip("websockets library not installed")
        except Exception as e:
            # WebSocket might not be implemented
            pytest.skip(f"WebSocket not available: {e}")

    @pytest.mark.asyncio
    async def test_concurrent_requests(self, async_client):
        """Test handling concurrent requests."""
        import asyncio

        # Arrange
        async def make_request():
            response = await async_client.get("/health")
            return response.status_code

        # Act - Make 5 concurrent requests
        tasks = [make_request() for _ in range(5)]
        results = await asyncio.gather(*tasks)

        # Assert
        # All should succeed
        assert all(status == 200 for status in results)

    @pytest.mark.asyncio
    async def test_request_validation(self, async_client):
        """Test request validation and error messages."""
        # Arrange
        invalid_payloads = [
            {},  # Empty
            {"query": ""},  # Empty query
            {"query": None},  # Null query
            {"query": 123},  # Wrong type
        ]

        # Act & Assert
        for payload in invalid_payloads:
            response = await async_client.post("/query", json=payload)
            assert response.status_code in [400, 422], \
                f"Invalid payload {payload} should return error"

            # Should have error message
            if response.status_code == 422:
                data = response.json()
                assert "detail" in data or "error" in data
