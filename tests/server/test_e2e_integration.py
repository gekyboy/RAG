"""
End-to-End Integration Tests for RAG System.

Tests the complete flow: API → RAG Pipeline → Ollama → Response
"""

from __future__ import annotations

import pytest
from pathlib import Path


@pytest.mark.asyncio
@pytest.mark.integration
class TestE2EIntegration:
    """End-to-end integration tests for RAG system."""

    async def test_root_endpoint(self, async_client):
        """Test root endpoint returns API information."""
        resp = await async_client.get("/")
        assert resp.status_code == 200

        data = resp.json()
        assert data["service"] == "RAG System API"
        assert data["version"] == "1.0.0"
        assert data["status"] == "running"
        assert "endpoints" in data

        # Verify all expected endpoints are listed
        endpoints = data["endpoints"]
        assert "/health" in endpoints.values()
        assert "/api/query" in endpoints.values()
        assert "/ws/chat" in endpoints.values()

    async def test_health_endpoint_detailed(self, async_client):
        """Test health endpoint returns detailed status."""
        resp = await async_client.get("/health")
        assert resp.status_code == 200

        data = resp.json()

        # Verify structure
        assert "status" in data
        assert data["status"] in ["ok", "degraded", "error"]

        assert "ollama_connected" in data
        assert isinstance(data["ollama_connected"], bool)

        assert "models_available" in data
        assert isinstance(data["models_available"], list)

        assert "config" in data
        assert isinstance(data["config"], dict)

        # If Ollama is connected, verify config details
        if data["ollama_connected"]:
            config = data["config"]
            assert "embedding_model" in config
            assert "generation_model" in config
            assert "top_k" in config
            assert "temperature" in config

    async def test_metadata_endpoint(self, async_client):
        """Test metadata endpoint returns system configuration."""
        resp = await async_client.get("/api/metadata")

        # May return 503 if pipeline not initialized
        if resp.status_code == 503:
            pytest.skip("Pipeline not initialized - expected in test environment")

        assert resp.status_code == 200
        data = resp.json()

        # Verify configuration sections
        assert "ollama" in data
        assert "retrieval" in data
        assert "generation" in data
        assert "prompt" in data

        # Verify Ollama config
        ollama = data["ollama"]
        assert "host" in ollama
        assert "embedding_model" in ollama
        assert "generation_model" in ollama

        # Verify retrieval config
        retrieval = data["retrieval"]
        assert "top_k" in retrieval
        assert "weights" in retrieval
        weights = retrieval["weights"]
        assert "tfidf" in weights
        assert "bm25" in weights
        assert "embedding" in weights

    async def test_query_endpoint_validation(self, async_client):
        """Test query endpoint input validation."""
        # Test empty question
        resp = await async_client.post(
            "/api/query",
            json={"question": "", "top_k": 5}
        )
        assert resp.status_code == 422  # Validation error

        # Test missing question
        resp = await async_client.post(
            "/api/query",
            json={"top_k": 5}
        )
        assert resp.status_code == 422

        # Test invalid top_k (too large)
        resp = await async_client.post(
            "/api/query",
            json={"question": "test", "top_k": 100}
        )
        assert resp.status_code == 422

        # Test invalid top_k (negative)
        resp = await async_client.post(
            "/api/query",
            json={"question": "test", "top_k": -1}
        )
        assert resp.status_code == 422

        # Test invalid temperature (too high)
        resp = await async_client.post(
            "/api/query",
            json={"question": "test", "temperature": 5.0}
        )
        assert resp.status_code == 422

    async def test_query_endpoint_structure(self, async_client):
        """Test query endpoint response structure (without pipeline execution)."""
        # This test validates the API structure
        # Full RAG execution is tested separately with mocks

        resp = await async_client.post(
            "/api/query",
            json={
                "question": "What is a test question?",
                "top_k": 3,
                "temperature": 0.1,
                "include_contexts": True
            }
        )

        # May return 503 if pipeline not initialized or Ollama not available
        if resp.status_code == 503:
            data = resp.json()
            assert "error" in data or "detail" in data
            pytest.skip("Pipeline/Ollama not available - expected in test environment")

        # If successful, verify response structure
        if resp.status_code == 200:
            data = resp.json()

            assert "question" in data
            assert "answer" in data
            assert "metadata" in data

            metadata = data["metadata"]
            assert "num_contexts" in metadata
            assert "was_regenerated" in metadata
            assert "regeneration_attempts" in metadata
            assert "retriever_config" in metadata

            # If contexts were requested and returned
            if data.get("contexts"):
                for ctx in data["contexts"]:
                    assert "content" in ctx
                    assert "score" in ctx
                    assert "metadata" in ctx

    async def test_query_without_contexts(self, async_client):
        """Test query endpoint with contexts disabled."""
        resp = await async_client.post(
            "/api/query",
            json={
                "question": "What is a test?",
                "include_contexts": False
            }
        )

        # May return 503 if pipeline not initialized
        if resp.status_code == 503:
            pytest.skip("Pipeline not available")

        if resp.status_code == 200:
            data = resp.json()

            # Contexts should be None or not included
            assert data.get("contexts") is None

    async def test_404_on_invalid_route(self, async_client):
        """Test that invalid routes return 404."""
        resp = await async_client.get("/api/invalid_endpoint")
        assert resp.status_code == 404

        resp = await async_client.post("/invalid")
        assert resp.status_code == 404

    async def test_method_not_allowed(self, async_client):
        """Test that wrong HTTP methods return 405."""
        # GET on POST-only endpoint
        resp = await async_client.get("/api/query")
        assert resp.status_code == 405

        # POST on GET-only endpoint
        resp = await async_client.post("/health")
        assert resp.status_code == 405


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.slow
class TestE2EWithOllama:
    """
    Integration tests requiring Ollama connection.

    These tests are marked as 'slow' and may be skipped
    if Ollama is not available.
    """

    async def test_full_query_pipeline(self, async_client):
        """
        Test complete RAG query pipeline with real Ollama connection.

        Requires:
        - Ollama running on localhost:11434
        - Models: bge-m3:latest, llama3:8b
        - Corpus data available
        """
        # First check if system is healthy
        health_resp = await async_client.get("/health")
        health_data = health_resp.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not connected - cannot run full pipeline test")

        # Execute a real query
        resp = await async_client.post(
            "/api/query",
            json={
                "question": "What is the Eddington luminosity limit?",
                "top_k": 5,
                "temperature": 0.1,
                "include_contexts": True
            }
        )

        if resp.status_code == 503:
            pytest.skip("RAG pipeline not fully initialized")

        assert resp.status_code == 200
        data = resp.json()

        # Verify response quality
        assert data["question"] == "What is the Eddington luminosity limit?"
        assert len(data["answer"]) > 50  # Substantive answer

        # Verify contexts
        assert data["contexts"] is not None
        assert len(data["contexts"]) > 0
        assert len(data["contexts"]) <= 5

        # Verify context quality
        for ctx in data["contexts"]:
            assert len(ctx["content"]) > 0
            assert 0.0 <= ctx["score"] <= 1.0

        # Verify metadata
        metadata = data["metadata"]
        assert metadata["num_contexts"] == len(data["contexts"])
        assert isinstance(metadata["was_regenerated"], bool)
        assert metadata["regeneration_attempts"] >= 0

    async def test_query_with_temperature_override(self, async_client):
        """Test query with custom temperature setting."""
        health_resp = await async_client.get("/health")
        health_data = health_resp.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not available")

        # Query with low temperature (more deterministic)
        resp = await async_client.post(
            "/api/query",
            json={
                "question": "What is a star?",
                "temperature": 0.0,
                "top_k": 3
            }
        )

        if resp.status_code == 200:
            data = resp.json()
            assert "answer" in data
            assert len(data["answer"]) > 0

    async def test_multiple_queries_consistency(self, async_client):
        """Test that multiple queries maintain consistent behavior."""
        health_resp = await async_client.get("/health")
        health_data = health_resp.json()

        if not health_data.get("ollama_connected"):
            pytest.skip("Ollama not available")

        queries = [
            "What is the luminosity limit?",
            "Explain the Eddington limit.",
            "What determines stellar brightness?"
        ]

        for query in queries:
            resp = await async_client.post(
                "/api/query",
                json={"question": query, "top_k": 5}
            )

            if resp.status_code == 503:
                pytest.skip("Pipeline not available")

            assert resp.status_code == 200
            data = resp.json()

            # Each query should return valid response
            assert data["question"] == query
            assert len(data["answer"]) > 0
            assert data["metadata"]["num_contexts"] > 0
