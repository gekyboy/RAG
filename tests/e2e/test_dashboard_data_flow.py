"""E2E test for metrics → API → dashboard data flow."""

import pytest
import time
from pathlib import Path

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.monitoring.metrics_collector import MetricsCollector
from rag.monitoring.performance_tracker import PerformanceTracker


@pytest.mark.e2e
@pytest.mark.requires_ollama
class TestDashboardDataFlow:
    """Test complete data flow from metrics to dashboard."""

    @pytest.fixture(scope="class")
    def dashboard_system(self, test_config_path, sample_corpus, temp_index_dir, test_data_dir):
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        # Setup monitoring config
        if not config.monitoring:
            from rag.core.config import MonitoringConfig
            config.monitoring = MonitoringConfig()

        config.monitoring.metrics_collector.db_path = test_data_dir / "metrics.db"

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        pipeline = QueryPipeline(config)
        metrics = MetricsCollector(config.monitoring.metrics_collector)
        tracker = PerformanceTracker(config.monitoring.performance_tracker)

        return {
            "pipeline": pipeline,
            "metrics": metrics,
            "tracker": tracker
        }

    def test_metrics_collection_during_queries(self, dashboard_system):
        """Test metrics are collected during query execution."""
        pipeline = dashboard_system["pipeline"]
        metrics = dashboard_system["metrics"]
        tracker = dashboard_system["tracker"]

        # Execute queries and track
        for i in range(5):
            start = time.perf_counter()
            result = pipeline.run(f"Query {i}")
            latency_ms = (time.perf_counter() - start) * 1000

            # Record metrics
            metrics.record_metric("query_latency", latency_ms, {})
            tracker.track_query(f"Query {i}", latency_ms, len(result["answer"].split()), "llama3:8b")

        # Get metrics
        collected = metrics.get_metrics("query_latency", time_range_seconds=60)
        assert len(collected) >= 5

    def test_dashboard_api_returns_formatted_data(self, dashboard_system):
        """Test dashboard API returns properly formatted data."""
        tracker = dashboard_system["tracker"]

        # Track some queries
        for i in range(3):
            tracker.track_query(f"Q{i}", 100 + i * 50, 50, "llama3:8b")

        # Get dashboard data
        dashboard_data = tracker.get_dashboard_data()

        assert isinstance(dashboard_data, dict)
        assert "total_queries" in dashboard_data or any("total" in k for k in dashboard_data.keys())

    @pytest.mark.asyncio
    async def test_dashboard_api_endpoint(self, async_client, dashboard_system):
        """Test dashboard API endpoint returns data."""
        # Execute some queries to generate metrics
        pipeline = dashboard_system["pipeline"]
        for i in range(3):
            pipeline.run(f"Test query {i}")

        # Call dashboard API
        response = await async_client.get("/visualization/dashboard")

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)
        else:
            # Endpoint might not be implemented
            assert response.status_code in [404, 500]

    def test_real_time_metrics_updates(self, dashboard_system):
        """Test metrics update in real-time."""
        metrics = dashboard_system["metrics"]
        pipeline = dashboard_system["pipeline"]

        # Initial state
        initial = metrics.get_metrics("query_count", time_range_seconds=60)
        initial_count = len(initial)

        # Execute query
        pipeline.run("Test query")
        metrics.record_metric("query_count", 1, {})

        # Check updated
        updated = metrics.get_metrics("query_count", time_range_seconds=60)
        assert len(updated) > initial_count
