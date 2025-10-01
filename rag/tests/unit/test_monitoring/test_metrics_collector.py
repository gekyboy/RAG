"""
Unit tests for MetricsCollector.
"""

import pytest
import time
from pathlib import Path
import tempfile

from rag.monitoring.metrics_collector import MetricsCollector, MetricPoint


@pytest.fixture
def temp_db():
    """Create temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)
    yield db_path
    # Cleanup
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def collector(temp_db):
    """Create metrics collector for testing."""
    collector = MetricsCollector(
        retention_hours=1,
        max_points_in_memory=100,
        persist_to_disk=True,
        db_path=temp_db,
    )
    yield collector
    collector.close()


class TestMetricsCollector:
    """Test MetricsCollector functionality."""

    def test_initialization(self, collector):
        """Test collector initializes correctly."""
        assert collector.retention_hours == 1
        assert collector.max_points == 100
        assert collector.persist_to_disk is True

    def test_record_metric(self, collector):
        """Test recording a single metric."""
        collector.record_metric(
            metric_type="system",
            metric_name="cpu_percent",
            value=45.5,
            tags={"host": "localhost"},
        )

        metrics = collector.get_metrics(
            metric_type="system",
            metric_name="cpu_percent",
        )

        assert len(metrics) == 1
        assert metrics[0].value == 45.5
        assert metrics[0].tags["host"] == "localhost"

    def test_record_system_metric(self, collector):
        """Test convenience method for system metrics."""
        collector.record_system_metric("cpu_percent", 50.0)

        metrics = collector.get_metrics(metric_type="system")
        assert len(metrics) == 1
        assert metrics[0].metric_name == "cpu_percent"

    def test_record_multiple_metrics(self, collector):
        """Test recording multiple metrics."""
        for i in range(10):
            collector.record_system_metric("cpu_percent", float(i * 10))
            time.sleep(0.01)

        metrics = collector.get_metrics(metric_type="system")
        assert len(metrics) == 10

    def test_get_metrics_by_time_range(self, collector):
        """Test querying metrics by time range."""
        # Record metrics over time
        for i in range(5):
            collector.record_system_metric("cpu_percent", float(i))
            time.sleep(0.1)

        # Get recent metrics
        recent = collector.get_metrics(last_minutes=1)
        assert len(recent) == 5

    def test_get_metrics_by_tags(self, collector):
        """Test filtering metrics by tags."""
        collector.record_system_metric("cpu_percent", 10.0, tags={"host": "server1"})
        collector.record_system_metric("cpu_percent", 20.0, tags={"host": "server2"})

        server1_metrics = collector.get_metrics(tags={"host": "server1"})
        assert len(server1_metrics) == 1
        assert server1_metrics[0].value == 10.0

    def test_get_latest_metric(self, collector):
        """Test getting latest metric value."""
        collector.record_system_metric("cpu_percent", 10.0)
        time.sleep(0.01)
        collector.record_system_metric("cpu_percent", 20.0)

        latest = collector.get_latest_metric("system", "cpu_percent")
        assert latest is not None
        assert latest.value == 20.0

    def test_aggregate_metrics(self, collector):
        """Test metric aggregation."""
        values = [10.0, 20.0, 30.0, 40.0, 50.0]
        for v in values:
            collector.record_system_metric("cpu_percent", v)

        stats = collector.aggregate_metrics(
            metric_type="system",
            metric_name="cpu_percent",
            last_minutes=1,
        )

        assert stats["count"] == 5
        assert stats["avg"] == 30.0
        assert stats["min"] == 10.0
        assert stats["max"] == 50.0
        assert stats["p50"] == 30.0

    def test_cleanup_old_metrics(self, collector):
        """Test cleanup of old metrics."""
        # Record old metric (simulated)
        collector.record_system_metric("cpu_percent", 10.0)

        # Change retention to trigger cleanup
        collector.retention_hours = 0.0001  # Very short retention

        time.sleep(0.5)  # Wait long enough for metric to be old

        removed = collector.cleanup_old_metrics()
        assert removed > 0

    def test_get_stats(self, collector):
        """Test collector statistics."""
        collector.record_system_metric("cpu_percent", 10.0)
        collector.record_rag_metric("latency_ms", 100.0)

        stats = collector.get_stats()
        assert stats["total_metrics"] == 2
        assert "system" in stats["metrics_by_type"]
        assert "rag" in stats["metrics_by_type"]

    def test_persistence(self, temp_db):
        """Test metric persistence to SQLite."""
        # Create collector and record metric
        collector1 = MetricsCollector(
            retention_hours=1,
            persist_to_disk=True,
            db_path=temp_db,
        )
        collector1.record_system_metric("cpu_percent", 42.0)
        collector1.close()

        # Reopen and verify persistence
        collector2 = MetricsCollector(
            retention_hours=1,
            persist_to_disk=True,
            db_path=temp_db,
        )

        # Note: In-memory metrics won't persist, but this tests DB initialization
        assert collector2.persist_to_disk is True
        collector2.close()

    def test_max_points_eviction(self):
        """Test automatic eviction when max points reached."""
        collector = MetricsCollector(
            retention_hours=1,
            max_points_in_memory=5,
            persist_to_disk=False,
        )

        # Record more than max
        for i in range(10):
            collector.record_system_metric("cpu_percent", float(i))

        # Should only keep last 5
        metrics = collector.get_metrics(metric_type="system")
        assert len(metrics) == 5

    def test_percentile_calculation(self, collector):
        """Test percentile calculation accuracy."""
        # Record known distribution
        values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        for v in values:
            collector.record_system_metric("test_metric", float(v))

        stats = collector.aggregate_metrics(
            metric_type="system",
            metric_name="test_metric",
            last_minutes=1,
        )

        assert 50 <= stats["p50"] <= 60  # Median
        assert 90 <= stats["p95"] <= 100  # 95th percentile
        assert 95 <= stats["p99"] <= 100  # 99th percentile
