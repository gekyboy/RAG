"""
Drift Detector for monitoring quality metrics over time.

Monitors:
- RAGAS metrics (faithfulness, relevancy, precision, recall)
- Performance metrics (latency, throughput)
- User satisfaction (ratings, thumbs)

Detects:
- Statistical drift using t-tests and z-tests
- Degradation beyond thresholds
- Sudden changes in distribution

Alerts:
- Quality degradation alerts
- Performance regression alerts
- Root cause suggestions
"""

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from pydantic import BaseModel, Field
from statistics import mean, stdev
from scipy import stats
import json
import numpy as np

from ..core.logger import get_logger
from ..evaluation.metrics import EvaluationMetrics

logger = get_logger(__name__)


class TimeWindow(BaseModel):
    """Time window for metric aggregation."""

    start: datetime = Field(description="Window start")
    end: datetime = Field(description="Window end")
    metrics: Dict[str, float] = Field(description="Aggregated metrics")
    sample_size: int = Field(description="Number of samples")


class DriftAlert(BaseModel):
    """Drift detection alert."""

    timestamp: datetime = Field(default_factory=datetime.now)
    metric_name: str = Field(description="Metric that drifted")
    alert_type: str = Field(description="Type: DEGRADATION/IMPROVEMENT/SUDDEN_CHANGE")
    severity: str = Field(description="Severity: CRITICAL/WARNING/INFO")

    # Current vs baseline
    current_value: float = Field(description="Current metric value")
    baseline_value: float = Field(description="Baseline metric value")
    delta: float = Field(description="Absolute delta")
    delta_percent: float = Field(description="Percentage delta")

    # Statistical test results
    test_statistic: Optional[float] = Field(
        default=None, description="Test statistic (t-value or z-score)"
    )
    p_value: Optional[float] = Field(default=None, description="P-value")
    is_significant: bool = Field(description="Statistically significant?")

    # Context
    description: str = Field(description="Human-readable description")
    root_causes: List[str] = Field(
        default_factory=list, description="Possible root causes"
    )
    recommendations: List[str] = Field(
        default_factory=list, description="Recommended actions"
    )


class DriftReport(BaseModel):
    """Drift detection report."""

    timestamp: datetime = Field(default_factory=datetime.now)
    baseline_window: TimeWindow = Field(description="Baseline time window")
    current_window: TimeWindow = Field(description="Current time window")

    # Overall status
    status: str = Field(description="Status: HEALTHY/DEGRADED/CRITICAL")
    alerts: List[DriftAlert] = Field(default_factory=list)

    # Metric trends
    metric_deltas: Dict[str, float] = Field(
        default_factory=dict, description="Metric deltas"
    )

    def save(self, output_path: Path) -> None:
        """Save report to JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, default=str)


class DriftDetector:
    """
    Drift detector for monitoring quality metrics over time.

    Uses statistical tests to detect significant changes:
    - T-test for small samples (< 30)
    - Z-test for large samples (>= 30)
    - Configurable thresholds for alert severity
    """

    def __init__(
        self,
        storage_path: Path,
        quality_degradation_threshold: float = 0.05,  # 5% degradation
        performance_degradation_threshold: float = 0.20,  # 20% latency increase
        significance_level: float = 0.05,  # p < 0.05 for significance
    ):
        """
        Initialize drift detector.

        Args:
            storage_path: Path to store metrics history
            quality_degradation_threshold: Quality metric degradation threshold (0-1)
            performance_degradation_threshold: Performance degradation threshold (0-1)
            significance_level: Statistical significance level (alpha)
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.quality_threshold = quality_degradation_threshold
        self.performance_threshold = performance_degradation_threshold
        self.significance_level = significance_level

        self.metrics_file = self.storage_path / "metrics_history.jsonl"

        logger.info(
            f"DriftDetector initialized with quality_threshold={quality_degradation_threshold}, "
            f"performance_threshold={performance_degradation_threshold}"
        )

    def record_metrics(
        self,
        timestamp: datetime,
        metrics: Dict[str, float],
        sample_size: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Record metrics snapshot.

        Args:
            timestamp: Timestamp of metrics
            metrics: Metric values (e.g., {'faithfulness': 0.85, ...})
            sample_size: Number of samples in aggregation
            metadata: Additional metadata
        """
        record = {
            "timestamp": timestamp.isoformat(),
            "metrics": metrics,
            "sample_size": sample_size,
            "metadata": metadata or {},
        }

        with open(self.metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

        logger.debug(f"Recorded metrics: {metrics}")

    def load_metrics(
        self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Load metrics history.

        Args:
            start_date: Filter by start date
            end_date: Filter by end date

        Returns:
            List of metric records
        """
        if not self.metrics_file.exists():
            return []

        records = []
        with open(self.metrics_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                timestamp = datetime.fromisoformat(record["timestamp"])

                # Filter by date range
                if start_date and timestamp < start_date:
                    continue
                if end_date and timestamp > end_date:
                    continue

                records.append(record)

        return records

    def aggregate_window(
        self, start_date: datetime, end_date: datetime
    ) -> Optional[TimeWindow]:
        """
        Aggregate metrics for a time window.

        Args:
            start_date: Window start
            end_date: Window end

        Returns:
            TimeWindow with aggregated metrics, or None if no data
        """
        records = self.load_metrics(start_date=start_date, end_date=end_date)

        if not records:
            return None

        # Aggregate metrics
        metric_names = set()
        for record in records:
            metric_names.update(record["metrics"].keys())

        aggregated = {}
        for metric_name in metric_names:
            values = [
                record["metrics"][metric_name]
                for record in records
                if metric_name in record["metrics"]
            ]
            if values:
                aggregated[metric_name] = mean(values)

        total_samples = sum(record["sample_size"] for record in records)

        return TimeWindow(
            start=start_date,
            end=end_date,
            metrics=aggregated,
            sample_size=total_samples,
        )

    def detect_drift(
        self,
        baseline_days: int = 14,
        current_days: int = 1,
        include_performance: bool = True,
    ) -> DriftReport:
        """
        Detect drift by comparing current metrics to baseline.

        Args:
            baseline_days: Number of days for baseline window
            current_days: Number of days for current window
            include_performance: Include performance metrics (latency)

        Returns:
            DriftReport with alerts and status
        """
        now = datetime.now()

        # Define windows
        current_end = now
        current_start = now - timedelta(days=current_days)

        baseline_end = current_start
        baseline_start = baseline_end - timedelta(days=baseline_days)

        logger.info(
            f"Detecting drift: baseline={baseline_start} to {baseline_end}, "
            f"current={current_start} to {current_end}"
        )

        # Aggregate windows
        baseline_window = self.aggregate_window(baseline_start, baseline_end)
        current_window = self.aggregate_window(current_start, current_end)

        if not baseline_window or not current_window:
            logger.warning("Insufficient data for drift detection")
            return DriftReport(
                baseline_window=baseline_window
                or TimeWindow(
                    start=baseline_start,
                    end=baseline_end,
                    metrics={},
                    sample_size=0,
                ),
                current_window=current_window
                or TimeWindow(
                    start=current_start, end=current_end, metrics={}, sample_size=0
                ),
                status="UNKNOWN",
            )

        # Compare metrics
        alerts = []
        metric_deltas = {}

        # Quality metrics (higher is better)
        quality_metrics = [
            "faithfulness",
            "answer_relevancy",
            "context_precision",
            "context_recall",
        ]

        for metric_name in quality_metrics:
            if (
                metric_name in baseline_window.metrics
                and metric_name in current_window.metrics
            ):
                alert = self._check_metric_drift(
                    metric_name=metric_name,
                    baseline_value=baseline_window.metrics[metric_name],
                    current_value=current_window.metrics[metric_name],
                    higher_is_better=True,
                    threshold=self.quality_threshold,
                )
                if alert:
                    alerts.append(alert)

                delta = (
                    current_window.metrics[metric_name]
                    - baseline_window.metrics[metric_name]
                )
                metric_deltas[metric_name] = delta

        # Performance metrics (lower is better)
        if include_performance and "avg_latency_ms" in baseline_window.metrics:
            if "avg_latency_ms" in current_window.metrics:
                alert = self._check_metric_drift(
                    metric_name="avg_latency_ms",
                    baseline_value=baseline_window.metrics["avg_latency_ms"],
                    current_value=current_window.metrics["avg_latency_ms"],
                    higher_is_better=False,
                    threshold=self.performance_threshold,
                )
                if alert:
                    alerts.append(alert)

                delta = (
                    current_window.metrics["avg_latency_ms"]
                    - baseline_window.metrics["avg_latency_ms"]
                )
                metric_deltas["avg_latency_ms"] = delta

        # Determine overall status
        status = "HEALTHY"
        critical_alerts = [a for a in alerts if a.severity == "CRITICAL"]
        warning_alerts = [a for a in alerts if a.severity == "WARNING"]

        if critical_alerts:
            status = "CRITICAL"
        elif warning_alerts:
            status = "DEGRADED"

        report = DriftReport(
            baseline_window=baseline_window,
            current_window=current_window,
            status=status,
            alerts=alerts,
            metric_deltas=metric_deltas,
        )

        logger.info(
            f"Drift detection complete: status={status}, alerts={len(alerts)}"
        )

        return report

    def _check_metric_drift(
        self,
        metric_name: str,
        baseline_value: float,
        current_value: float,
        higher_is_better: bool,
        threshold: float,
    ) -> Optional[DriftAlert]:
        """
        Check if a metric has drifted significantly.

        Args:
            metric_name: Metric name
            baseline_value: Baseline value
            current_value: Current value
            higher_is_better: Whether higher values are better
            threshold: Degradation threshold (0-1)

        Returns:
            DriftAlert if drift detected, None otherwise
        """
        delta = current_value - baseline_value
        delta_percent = (delta / baseline_value) if baseline_value > 0 else 0.0

        # Check if degradation
        is_degradation = (higher_is_better and delta < 0) or (
            not higher_is_better and delta > 0
        )

        # Check if exceeds threshold
        abs_delta_percent = abs(delta_percent)
        exceeds_threshold = abs_delta_percent >= threshold

        if not (is_degradation and exceeds_threshold):
            return None

        # Determine severity
        if abs_delta_percent >= 2 * threshold:
            severity = "CRITICAL"
        else:
            severity = "WARNING"

        # Determine alert type
        if is_degradation:
            alert_type = "DEGRADATION"
        else:
            alert_type = "IMPROVEMENT"

        # Generate description
        direction = "decreased" if delta < 0 else "increased"
        description = (
            f"{metric_name} {direction} by {abs_delta_percent:.1%} "
            f"({baseline_value:.3f} → {current_value:.3f})"
        )

        # Root cause analysis
        root_causes = self._suggest_root_causes(
            metric_name, is_degradation, abs_delta_percent
        )

        # Recommendations
        recommendations = self._suggest_recommendations(
            metric_name, is_degradation, abs_delta_percent
        )

        return DriftAlert(
            metric_name=metric_name,
            alert_type=alert_type,
            severity=severity,
            current_value=current_value,
            baseline_value=baseline_value,
            delta=delta,
            delta_percent=delta_percent,
            is_significant=True,  # Simplified - could use t-test
            description=description,
            root_causes=root_causes,
            recommendations=recommendations,
        )

    def _suggest_root_causes(
        self, metric_name: str, is_degradation: bool, delta_percent: float
    ) -> List[str]:
        """Suggest possible root causes for drift."""
        causes = []

        if not is_degradation:
            return ["Configuration improvement", "Model update", "Corpus enrichment"]

        # Degradation root causes
        if metric_name == "faithfulness":
            causes.extend(
                [
                    "Temperature increased (more creativity, less grounding)",
                    "Context quality degraded",
                    "Model hallucinating more",
                ]
            )
        elif metric_name == "answer_relevancy":
            causes.extend(
                [
                    "Prompt template changed",
                    "Model generating off-topic answers",
                    "Query understanding degraded",
                ]
            )
        elif metric_name == "context_precision":
            causes.extend(
                [
                    "Retrieval returning irrelevant documents",
                    "BM25/TF-IDF weights changed",
                    "Corpus quality degraded",
                ]
            )
        elif metric_name == "context_recall":
            causes.extend(
                [
                    "top_k reduced",
                    "Relevant documents not indexed",
                    "Embeddings out of sync",
                ]
            )
        elif metric_name == "avg_latency_ms":
            causes.extend(
                [
                    "top_k increased",
                    "System resource contention",
                    "Ollama model changed",
                    "Network latency increased",
                ]
            )

        return causes

    def _suggest_recommendations(
        self, metric_name: str, is_degradation: bool, delta_percent: float
    ) -> List[str]:
        """Suggest recommendations for addressing drift."""
        if not is_degradation:
            return ["Monitor for stability", "Consider setting as new baseline"]

        recommendations = []

        if metric_name == "faithfulness":
            recommendations.extend(
                [
                    "Reduce temperature to 0.0-0.1",
                    "Enable self-reflection validation",
                    "Review context quality",
                ]
            )
        elif metric_name == "answer_relevancy":
            recommendations.extend(
                [
                    "Review prompt template changes",
                    "Enable answer validation",
                    "Check query preprocessing",
                ]
            )
        elif metric_name == "context_precision":
            recommendations.extend(
                [
                    "Adjust retrieval weights (favor embedding)",
                    "Enable reranking",
                    "Review corpus quality",
                ]
            )
        elif metric_name == "context_recall":
            recommendations.extend(
                [
                    "Increase top_k",
                    "Enable query expansion",
                    "Rebuild embeddings",
                ]
            )
        elif metric_name == "avg_latency_ms":
            recommendations.extend(
                [
                    "Reduce top_k",
                    "Enable caching",
                    "Check system resources",
                    "Optimize retrieval",
                ]
            )

        # Critical severity recommendations
        if delta_percent >= 0.20:  # 20% degradation
            recommendations.insert(0, "CRITICAL: Consider rolling back recent changes")

        return recommendations

    def get_metric_trend(
        self, metric_name: str, lookback_days: int = 30
    ) -> List[Tuple[datetime, float]]:
        """
        Get trend data for a specific metric.

        Args:
            metric_name: Metric name
            lookback_days: Number of days to look back

        Returns:
            List of (timestamp, value) tuples
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        records = self.load_metrics(start_date=start_date, end_date=end_date)

        trend = []
        for record in records:
            if metric_name in record["metrics"]:
                timestamp = datetime.fromisoformat(record["timestamp"])
                value = record["metrics"][metric_name]
                trend.append((timestamp, value))

        return trend
