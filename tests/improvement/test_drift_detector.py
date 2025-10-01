"""
Unit tests for DriftDetector.

Tests drift detection, alert generation, and metric trend analysis.
"""

import pytest
from pathlib import Path
from datetime import datetime, timedelta
import tempfile
import shutil

from rag.improvement.drift_detector import (
    DriftDetector,
    DriftReport,
    DriftAlert,
    TimeWindow,
)


@pytest.fixture
def temp_storage():
    """Create temporary storage for drift data."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir)


@pytest.fixture
def drift_detector(temp_storage):
    """Create DriftDetector instance."""
    return DriftDetector(
        storage_path=temp_storage,
        quality_degradation_threshold=0.05,
        performance_degradation_threshold=0.20,
    )


class TestDriftDetector:
    """Test suite for DriftDetector."""

    def test_initialization(self, drift_detector, temp_storage):
        """Test drift detector initialization."""
        assert drift_detector.storage_path == temp_storage
        assert drift_detector.quality_threshold == 0.05
        assert drift_detector.performance_threshold == 0.20

    def test_record_metrics(self, drift_detector):
        """Test recording metrics."""
        # Arrange
        metrics = {
            "faithfulness": 0.85,
            "answer_relevancy": 0.90,
            "avg_latency_ms": 250.0,
        }

        # Act
        drift_detector.record_metrics(
            timestamp=datetime.now(),
            metrics=metrics,
            sample_size=10,
        )

        # Assert
        assert drift_detector.metrics_file.exists()

    def test_load_metrics(self, drift_detector):
        """Test loading metrics."""
        # Arrange - record some metrics
        now = datetime.now()
        for i in range(5):
            drift_detector.record_metrics(
                timestamp=now - timedelta(hours=i),
                metrics={"faithfulness": 0.8 + i * 0.02},
                sample_size=10,
            )

        # Act
        records = drift_detector.load_metrics()

        # Assert
        assert len(records) == 5

    def test_aggregate_window(self, drift_detector):
        """Test metric aggregation for time window."""
        # Arrange - record metrics over time
        now = datetime.now()
        for i in range(10):
            drift_detector.record_metrics(
                timestamp=now - timedelta(hours=i),
                metrics={
                    "faithfulness": 0.8,
                    "answer_relevancy": 0.85,
                },
                sample_size=5,
            )

        # Act
        window = drift_detector.aggregate_window(
            start_date=now - timedelta(hours=24),
            end_date=now,
        )

        # Assert
        assert window is not None
        assert "faithfulness" in window.metrics
        assert "answer_relevancy" in window.metrics
        assert window.metrics["faithfulness"] == pytest.approx(0.8, abs=0.01)
        assert window.sample_size == 50  # 10 records * 5 samples

    def test_detect_drift_no_data(self, drift_detector):
        """Test drift detection with no data."""
        # Act
        report = drift_detector.detect_drift(baseline_days=7, current_days=1)

        # Assert
        assert report.status == "UNKNOWN"

    def test_detect_drift_no_degradation(self, drift_detector):
        """Test drift detection with stable metrics."""
        # Arrange - record stable metrics
        now = datetime.now()

        # Baseline period (stable)
        for i in range(14):
            drift_detector.record_metrics(
                timestamp=now - timedelta(days=15 - i),
                metrics={
                    "faithfulness": 0.85,
                    "answer_relevancy": 0.90,
                    "avg_latency_ms": 250.0,
                },
                sample_size=10,
            )

        # Current period (stable)
        drift_detector.record_metrics(
            timestamp=now,
            metrics={
                "faithfulness": 0.86,  # Slight improvement
                "answer_relevancy": 0.91,
                "avg_latency_ms": 245.0,
            },
            sample_size=10,
        )

        # Act
        report = drift_detector.detect_drift(baseline_days=14, current_days=1)

        # Assert
        assert report.status in ["HEALTHY", "DEGRADED"]  # Should be healthy or minimal degradation
        # No critical alerts for stable metrics
        critical_alerts = [a for a in report.alerts if a.severity == "CRITICAL"]
        assert len(critical_alerts) == 0

    def test_detect_drift_quality_degradation(self, drift_detector):
        """Test detection of quality metric degradation."""
        # Arrange
        now = datetime.now()

        # Baseline period (good quality)
        for i in range(14):
            drift_detector.record_metrics(
                timestamp=now - timedelta(days=15 - i),
                metrics={
                    "faithfulness": 0.85,
                    "avg_latency_ms": 250.0,
                },
                sample_size=10,
            )

        # Current period (degraded quality > 10% degradation)
        drift_detector.record_metrics(
            timestamp=now,
            metrics={
                "faithfulness": 0.70,  # 17.6% degradation
                "avg_latency_ms": 250.0,
            },
            sample_size=10,
        )

        # Act
        report = drift_detector.detect_drift(baseline_days=14, current_days=1)

        # Assert
        assert report.status in ["DEGRADED", "CRITICAL"]
        assert len(report.alerts) > 0

        # Check for faithfulness alert
        faithfulness_alert = next(
            (a for a in report.alerts if a.metric_name == "faithfulness"),
            None,
        )
        assert faithfulness_alert is not None
        assert faithfulness_alert.alert_type == "DEGRADATION"

    def test_detect_drift_performance_degradation(self, drift_detector):
        """Test detection of performance degradation."""
        # Arrange
        now = datetime.now()

        # Baseline period (fast)
        for i in range(14):
            drift_detector.record_metrics(
                timestamp=now - timedelta(days=15 - i),
                metrics={"avg_latency_ms": 200.0},
                sample_size=10,
            )

        # Current period (slow - 50% slower)
        drift_detector.record_metrics(
            timestamp=now,
            metrics={"avg_latency_ms": 300.0},
            sample_size=10,
        )

        # Act
        report = drift_detector.detect_drift(baseline_days=14, current_days=1)

        # Assert
        latency_alert = next(
            (a for a in report.alerts if a.metric_name == "avg_latency_ms"),
            None,
        )
        assert latency_alert is not None
        assert latency_alert.alert_type == "DEGRADATION"
        assert latency_alert.delta > 0  # Latency increased

    def test_root_cause_suggestions(self, drift_detector):
        """Test root cause and recommendation generation."""
        # Arrange
        now = datetime.now()

        # Create degradation scenario
        for i in range(14):
            drift_detector.record_metrics(
                timestamp=now - timedelta(days=15 - i),
                metrics={"faithfulness": 0.90},
                sample_size=10,
            )

        drift_detector.record_metrics(
            timestamp=now,
            metrics={"faithfulness": 0.70},
            sample_size=10,
        )

        # Act
        report = drift_detector.detect_drift(baseline_days=14, current_days=1)

        # Assert
        alert = report.alerts[0]
        assert len(alert.root_causes) > 0
        assert len(alert.recommendations) > 0

        # Should suggest temperature reduction for faithfulness
        assert any("temperature" in cause.lower() for cause in alert.root_causes)
        assert any("temperature" in rec.lower() for rec in alert.recommendations)

    def test_get_metric_trend(self, drift_detector):
        """Test getting metric trend over time."""
        # Arrange
        now = datetime.now()
        for i in range(10):
            drift_detector.record_metrics(
                timestamp=now - timedelta(days=i),
                metrics={"faithfulness": 0.8 + i * 0.01},
                sample_size=5,
            )

        # Act
        trend = drift_detector.get_metric_trend("faithfulness", lookback_days=30)

        # Assert
        assert len(trend) == 10
        # Trend is list of (timestamp, value) tuples
        timestamps, values = zip(*trend)
        assert all(isinstance(t, datetime) for t in timestamps)
        assert all(isinstance(v, (int, float)) for v in values)
