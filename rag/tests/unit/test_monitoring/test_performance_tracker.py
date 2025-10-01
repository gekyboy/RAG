"""
Unit tests for PerformanceTracker.
"""

import pytest
import time

from rag.monitoring.metrics_collector import MetricsCollector
from rag.monitoring.performance_tracker import PerformanceTracker, QueryPerformance


@pytest.fixture
def collector():
    """Create metrics collector for testing."""
    collector = MetricsCollector(
        retention_hours=1,
        max_points_in_memory=1000,
        persist_to_disk=False,
    )
    yield collector
    collector.close()


@pytest.fixture
def tracker(collector):
    """Create performance tracker for testing."""
    return PerformanceTracker(
        metrics_collector=collector,
        max_queries_tracked=100,
    )


class TestPerformanceTracker:
    """Test PerformanceTracker functionality."""

    def test_initialization(self, tracker):
        """Test tracker initializes correctly."""
        assert tracker.max_queries == 100
        assert len(tracker._active_queries) == 0
        assert len(tracker._completed_queries) == 0

    def test_start_query(self, tracker):
        """Test starting query tracking."""
        query_id = tracker.start_query("test-1", "/api/query")

        assert query_id == "test-1"
        assert "test-1" in tracker._active_queries
        assert tracker._active_queries["test-1"].endpoint == "/api/query"

    def test_end_query_success(self, tracker):
        """Test ending query with success."""
        query_id = tracker.start_query("test-1", "/api/query")
        time.sleep(0.01)
        tracker.end_query(query_id, status="success")

        assert query_id not in tracker._active_queries
        assert len(tracker._completed_queries) == 1

        query = tracker._completed_queries[0]
        assert query.status == "success"
        assert query.duration_ms is not None
        assert query.duration_ms > 0

    def test_end_query_error(self, tracker):
        """Test ending query with error."""
        query_id = tracker.start_query("test-1", "/api/query")
        tracker.end_query(query_id, status="error", error="Test error")

        query = tracker._completed_queries[0]
        assert query.status == "error"
        assert query.error == "Test error"

    def test_record_retrieval(self, tracker):
        """Test recording retrieval metrics."""
        query_id = tracker.start_query("test-1", "/api/query")
        tracker.record_retrieval(
            query_id,
            retrieval_time_ms=150.0,
            num_contexts=5,
            cache_hit=True,
        )

        query = tracker._active_queries[query_id]
        assert query.retrieval_time_ms == 150.0
        assert query.num_contexts == 5
        assert query.cache_hit is True

    def test_record_generation(self, tracker):
        """Test recording generation metrics."""
        query_id = tracker.start_query("test-1", "/api/query")
        tracker.record_generation(
            query_id,
            generation_time_ms=800.0,
            ttft_ms=50.0,
            tokens_per_sec=25.0,
            prompt_tokens=100,
            completion_tokens=200,
        )

        query = tracker._active_queries[query_id]
        assert query.generation_time_ms == 800.0
        assert query.ttft_ms == 50.0
        assert query.tokens_per_sec == 25.0
        assert query.prompt_tokens == 100
        assert query.completion_tokens == 200

    def test_record_quality(self, tracker):
        """Test recording quality metrics."""
        query_id = tracker.start_query("test-1", "/api/query")
        tracker.record_quality(
            query_id,
            ragas_score=0.85,
            citation_accuracy=0.90,
        )

        query = tracker._active_queries[query_id]
        assert query.ragas_score == 0.85
        assert query.citation_accuracy == 0.90

    def test_get_performance_stats(self, tracker):
        """Test getting performance statistics."""
        # Record multiple queries
        for i in range(5):
            query_id = tracker.start_query(f"test-{i}", "/api/query")
            time.sleep(0.01)
            status = "success" if i < 4 else "error"
            error = None if status == "success" else "Test error"
            tracker.end_query(query_id, status=status, error=error)

        stats = tracker.get_performance_stats(last_minutes=1)

        assert stats.total_requests == 5
        assert stats.successful_requests == 4
        assert stats.failed_requests == 1
        assert stats.error_rate == 20.0  # 1/5 = 20%
        assert stats.avg_latency_ms > 0

    def test_get_performance_stats_empty(self, tracker):
        """Test stats with no queries."""
        stats = tracker.get_performance_stats(last_minutes=1)

        assert stats.total_requests == 0
        assert stats.error_rate == 0.0
        assert stats.avg_latency_ms == 0.0

    def test_get_slowest_queries(self, tracker):
        """Test getting slowest queries."""
        # Record queries with different durations
        for i in range(5):
            query_id = tracker.start_query(f"test-{i}", "/api/query")
            time.sleep(0.01 * (i + 1))  # Increasing duration
            tracker.end_query(query_id, status="success")

        slowest = tracker.get_slowest_queries(limit=3)

        assert len(slowest) == 3
        # Should be ordered slowest first
        assert slowest[0].duration_ms >= slowest[1].duration_ms
        assert slowest[1].duration_ms >= slowest[2].duration_ms

    def test_get_failed_queries(self, tracker):
        """Test getting failed queries."""
        # Record mixed queries
        for i in range(5):
            query_id = tracker.start_query(f"test-{i}", "/api/query")
            status = "error" if i < 2 else "success"
            error = f"Error {i}" if status == "error" else None
            tracker.end_query(query_id, status=status, error=error)

        failed = tracker.get_failed_queries(limit=10)

        assert len(failed) == 2
        assert all(q.status == "error" for q in failed)

    def test_get_endpoint_stats(self, tracker):
        """Test per-endpoint statistics."""
        # Record queries to different endpoints
        endpoints = ["/api/query", "/api/query", "/api/health"]

        for i, endpoint in enumerate(endpoints):
            query_id = tracker.start_query(f"test-{i}", endpoint)
            tracker.end_query(query_id, status="success")

        stats = tracker.get_endpoint_stats()

        assert "/api/query" in stats
        assert "/api/health" in stats
        assert stats["/api/query"]["total"] == 2
        assert stats["/api/health"]["total"] == 1

    def test_get_tracker_stats(self, tracker):
        """Test tracker internal statistics."""
        # Start some queries
        tracker.start_query("test-1", "/api/query")
        tracker.start_query("test-2", "/api/query")

        # Complete one
        tracker.end_query("test-1", status="success")

        stats = tracker.get_tracker_stats()

        assert stats["active_queries"] == 1
        assert stats["completed_queries"] == 1
        assert stats["max_queries_tracked"] == 100

    def test_max_queries_eviction(self):
        """Test automatic eviction when max queries reached."""
        collector = MetricsCollector(retention_hours=1, persist_to_disk=False)
        tracker = PerformanceTracker(
            metrics_collector=collector,
            max_queries_tracked=5,
        )

        # Record more than max
        for i in range(10):
            query_id = tracker.start_query(f"test-{i}", "/api/query")
            tracker.end_query(query_id, status="success")

        # Should only keep last 5
        assert len(tracker._completed_queries) == 5
        collector.close()

    def test_time_window_filtering(self, tracker):
        """Test filtering by time window."""
        # Record old queries (simulated by backdating end_time)
        for i in range(3):
            query_id = tracker.start_query(f"old-{i}", "/api/query")
            tracker.end_query(query_id, status="success")
            # Backdate the completed query
            tracker._completed_queries[-1].end_time = time.time() - 3600  # 1 hour ago

        # Record recent queries
        for i in range(2):
            query_id = tracker.start_query(f"recent-{i}", "/api/query")
            tracker.end_query(query_id, status="success")

        # Get stats for last 5 minutes
        stats = tracker.get_performance_stats(last_minutes=5)

        # Should only count recent queries
        assert stats.total_requests == 2

    def test_metrics_recording(self, tracker, collector):
        """Test that metrics are recorded to collector."""
        query_id = tracker.start_query("test-1", "/api/query")

        tracker.record_retrieval(
            query_id,
            retrieval_time_ms=100.0,
            num_contexts=5,
        )

        tracker.end_query(query_id, status="success")

        # Check metrics were recorded
        rag_metrics = collector.get_metrics(metric_type="rag")
        retrieval_metrics = collector.get_metrics(metric_type="retrieval")

        assert len(rag_metrics) > 0
        assert len(retrieval_metrics) > 0
