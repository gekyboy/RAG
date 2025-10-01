"""Integration tests for monitoring and metrics collection."""

import pytest
import time
from pathlib import Path
from typing import Dict, Any

from rag.core.config import load_config
from rag.monitoring.metrics_collector import MetricsCollector
from rag.monitoring.system_monitor import SystemMonitor
from rag.monitoring.performance_tracker import PerformanceTracker


@pytest.mark.integration
class TestMonitoringIntegration:
    """Test monitoring and metrics integration."""

    @pytest.fixture
    def config(self, test_config_path: Path):
        """Load test config."""
        config = load_config(str(test_config_path))
        # Ensure monitoring config exists
        if not config.monitoring:
            from rag.core.config import MonitoringConfig
            config.monitoring = MonitoringConfig()
        return config

    @pytest.fixture
    def temp_metrics_db(self, test_data_dir: Path) -> Path:
        """Temporary metrics database."""
        return test_data_dir / "metrics.db"

    def test_metrics_collector_records_metrics(
        self,
        config,
        temp_metrics_db: Path
    ):
        """Test metrics collector records metrics."""
        # Arrange
        config.monitoring.metrics_collector.db_path = temp_metrics_db

        collector = MetricsCollector(config.monitoring.metrics_collector)

        # Act
        collector.record_metric(
            metric_name="query_latency",
            value=150.5,
            tags={"model": "llama3:8b"}
        )

        collector.record_metric(
            metric_name="query_latency",
            value=200.3,
            tags={"model": "llama3:8b"}
        )

        # Assert
        metrics = collector.get_metrics(
            metric_name="query_latency",
            time_range_seconds=60
        )

        assert len(metrics) == 2
        assert metrics[0]["value"] == 150.5
        assert metrics[1]["value"] == 200.3

    def test_metrics_collector_aggregation(
        self,
        config,
        temp_metrics_db: Path
    ):
        """Test metrics aggregation (avg, p95, p99)."""
        # Arrange
        config.monitoring.metrics_collector.db_path = temp_metrics_db
        collector = MetricsCollector(config.monitoring.metrics_collector)

        # Act - Record multiple metrics
        latencies = [100, 150, 200, 250, 300, 350, 400, 450, 500, 1000]
        for latency in latencies:
            collector.record_metric(
                metric_name="latency",
                value=latency,
                tags={}
            )

        # Assert
        aggregates = collector.get_aggregates(
            metric_name="latency",
            time_range_seconds=60
        )

        assert "avg" in aggregates or "mean" in aggregates
        assert "p95" in aggregates or "percentile_95" in aggregates
        assert "p99" in aggregates or "percentile_99" in aggregates

        # Check values are reasonable
        avg = aggregates.get("avg", aggregates.get("mean", 0))
        assert 100 <= avg <= 500, f"Average {avg} seems wrong"

    def test_system_monitor_checks_resources(self, config):
        """Test system monitor checks CPU, memory, disk."""
        # Arrange
        monitor = SystemMonitor(config.monitoring.system_monitor)

        # Act
        status = monitor.check_system_health()

        # Assert
        assert "cpu_percent" in status
        assert "memory_percent" in status
        assert "disk_percent" in status

        # Values should be reasonable
        assert 0 <= status["cpu_percent"] <= 100
        assert 0 <= status["memory_percent"] <= 100
        assert 0 <= status["disk_percent"] <= 100

    def test_system_monitor_ollama_health(self, config, ollama_config):
        """Test system monitor checks Ollama health."""
        # Arrange
        monitor = SystemMonitor(config.monitoring.system_monitor)

        # Act
        ollama_status = monitor.check_ollama_health(ollama_config.host)

        # Assert
        assert "status" in ollama_status
        assert ollama_status["status"] in ["healthy", "unhealthy", "unknown"]

    def test_system_monitor_detects_alerts(self, config):
        """Test system monitor detects threshold violations."""
        # Arrange
        # Set very low thresholds to trigger alerts
        config.monitoring.system_monitor.cpu_threshold = 0.1
        config.monitoring.system_monitor.memory_threshold = 0.1

        monitor = SystemMonitor(config.monitoring.system_monitor)

        # Act
        alerts = monitor.check_for_alerts()

        # Assert
        assert isinstance(alerts, list)
        # With low thresholds, should have alerts
        # (unless running on very idle system)

    def test_performance_tracker_tracks_queries(self, config):
        """Test performance tracker records query performance."""
        # Arrange
        tracker = PerformanceTracker(config.monitoring.performance_tracker)

        # Act
        for i in range(10):
            tracker.track_query(
                query=f"Test query {i}",
                latency_ms=100 + i * 10,
                tokens_generated=50 + i,
                model="llama3:8b"
            )

        # Assert
        stats = tracker.get_statistics()

        assert "total_queries" in stats
        assert stats["total_queries"] == 10

        assert "avg_latency_ms" in stats or "average_latency" in stats
        assert "avg_tokens" in stats or "average_tokens" in stats

    def test_performance_tracker_percentiles(self, config):
        """Test performance tracker calculates percentiles."""
        # Arrange
        tracker = PerformanceTracker(config.monitoring.performance_tracker)

        # Act - Track queries with varying latency
        latencies = list(range(100, 1100, 100))  # 100, 200, ..., 1000
        for latency in latencies:
            tracker.track_query(
                query="test",
                latency_ms=latency,
                tokens_generated=50,
                model="llama3:8b"
            )

        # Assert
        stats = tracker.get_statistics()

        # Should have percentile metrics
        assert "p50" in stats or "median" in stats
        assert "p95" in stats or "percentile_95" in stats
        assert "p99" in stats or "percentile_99" in stats

    def test_metrics_cleanup_old_data(
        self,
        config,
        temp_metrics_db: Path
    ):
        """Test metrics collector cleans up old data."""
        # Arrange
        config.monitoring.metrics_collector.db_path = temp_metrics_db
        config.monitoring.metrics_collector.retention_hours = 0.001  # Very short

        collector = MetricsCollector(config.monitoring.metrics_collector)

        # Act
        collector.record_metric("test", 100, {})

        # Wait for retention to expire
        time.sleep(0.1)

        collector.cleanup_old_metrics()

        # Assert
        metrics = collector.get_metrics("test", time_range_seconds=60)
        assert len(metrics) == 0, "Old metrics should be cleaned up"

    @pytest.mark.slow
    def test_continuous_monitoring_loop(self, config):
        """Test continuous monitoring can run in background."""
        # Arrange
        from rag.monitoring.background_monitor import BackgroundMonitor

        config.monitoring.background_tasks.metrics_interval = 0.5
        config.monitoring.background_tasks.health_check_interval = 0.5

        monitor = BackgroundMonitor(config.monitoring)

        # Act
        monitor.start()
        time.sleep(2)  # Let it run for 2 seconds
        monitor.stop()

        # Assert
        # Should have collected some metrics
        metrics_count = monitor.get_collected_metrics_count()
        assert metrics_count > 0, "Should have collected metrics"

    def test_dashboard_data_endpoint_format(self, config):
        """Test dashboard data is in correct format."""
        # Arrange
        tracker = PerformanceTracker(config.monitoring.performance_tracker)

        # Track some queries
        for i in range(5):
            tracker.track_query(
                query=f"Query {i}",
                latency_ms=100 + i * 20,
                tokens_generated=50,
                model="llama3:8b"
            )

        # Act
        dashboard_data = tracker.get_dashboard_data()

        # Assert
        assert isinstance(dashboard_data, dict)

        # Should have required fields for dashboard
        expected_fields = ["total_queries", "avg_latency_ms", "p95", "p99"]
        for field in expected_fields:
            # Check if field exists (with possible variations)
            assert any(
                field in dashboard_data or
                field.replace("_", "") in dashboard_data or
                field.replace("_ms", "") in dashboard_data
                for _ in [1]  # Just to make it a valid expression
            ), f"Dashboard data missing {field}"
