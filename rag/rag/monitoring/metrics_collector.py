"""
Centralized metrics collection with time-series storage.

Collects and stores metrics in-memory with SQLite fallback for persistence:
- System metrics (CPU, GPU, RAM, disk I/O)
- RAG metrics (request rate, latency, errors)
- Retrieval metrics (retrieval time, cache hits, top_k)
- Generation metrics (TTFT, tokens/sec, prompt/completion tokens)
- Quality metrics (RAGAS scores, citation accuracy)

All metrics are timestamped and queryable by time range and type.
"""

import time
import sqlite3
from pathlib import Path
from typing import Dict, List, Any, Optional, Literal
from collections import deque
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import threading
import json

from ..core.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class MetricPoint:
    """Single metric data point."""
    timestamp: float
    metric_type: str
    metric_name: str
    value: float
    tags: Dict[str, str]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


MetricType = Literal[
    "system",      # CPU, RAM, GPU, disk I/O
    "rag",         # Request rate, latency, errors
    "retrieval",   # Retrieval time, cache hits
    "generation",  # TTFT, tokens/sec, token counts
    "quality"      # RAGAS scores, citation accuracy
]


# ============================================================================
# Metrics Collector
# ============================================================================


class MetricsCollector:
    """
    Centralized metrics collector with time-series storage.

    Features:
    - In-memory storage with configurable retention
    - Optional SQLite persistence
    - Thread-safe operations
    - Query by time range and metric type
    - Automatic aggregation (avg, p50, p95, p99)

    Example:
        >>> collector = MetricsCollector(retention_hours=24)
        >>> collector.record_system_metric("cpu_percent", 45.2, {"host": "localhost"})
        >>> metrics = collector.get_metrics(metric_type="system", last_minutes=5)
    """

    def __init__(
        self,
        retention_hours: int = 24,
        max_points_in_memory: int = 100_000,
        persist_to_disk: bool = False,
        db_path: Optional[Path] = None,
    ):
        """
        Initialize metrics collector.

        Args:
            retention_hours: How long to keep metrics in memory
            max_points_in_memory: Maximum data points before eviction
            persist_to_disk: Enable SQLite persistence
            db_path: Path to SQLite database (if persist_to_disk)
        """
        self.retention_hours = retention_hours
        self.max_points = max_points_in_memory
        self.persist_to_disk = persist_to_disk

        # In-memory storage (deque for efficient FIFO)
        self._metrics: deque[MetricPoint] = deque(maxlen=max_points_in_memory)
        self._lock = threading.RLock()

        # SQLite persistence
        self._db_path = db_path or Path("metrics.db")
        self._conn: Optional[sqlite3.Connection] = None

        if persist_to_disk:
            self._init_db()

        logger.info(
            f"MetricsCollector initialized: retention={retention_hours}h, "
            f"max_points={max_points_in_memory}, persist={persist_to_disk}"
        )

    def _init_db(self) -> None:
        """Initialize SQLite database for persistence."""
        try:
            self._conn = sqlite3.connect(
                str(self._db_path),
                check_same_thread=False,
                isolation_level=None  # Autocommit mode
            )

            # Create metrics table
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS metrics (
                    timestamp REAL NOT NULL,
                    metric_type TEXT NOT NULL,
                    metric_name TEXT NOT NULL,
                    value REAL NOT NULL,
                    tags TEXT,
                    PRIMARY KEY (timestamp, metric_type, metric_name)
                )
            """)

            # Create indexes for fast queries
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_timestamp ON metrics(timestamp)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_type_name ON metrics(metric_type, metric_name)"
            )

            logger.info(f"SQLite persistence enabled at {self._db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize SQLite: {e}")
            self.persist_to_disk = False

    # ========================================================================
    # Recording Metrics
    # ========================================================================

    def record_metric(
        self,
        metric_type: MetricType,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Record a metric data point.

        Args:
            metric_type: Category of metric (system, rag, retrieval, etc.)
            metric_name: Name of the metric (cpu_percent, latency_p95, etc.)
            value: Metric value
            tags: Optional tags for filtering (host, endpoint, model, etc.)
        """
        timestamp = time.time()
        tags = tags or {}

        point = MetricPoint(
            timestamp=timestamp,
            metric_type=metric_type,
            metric_name=metric_name,
            value=value,
            tags=tags,
        )

        with self._lock:
            # Add to in-memory storage
            self._metrics.append(point)

            # Persist to disk if enabled
            if self.persist_to_disk and self._conn:
                try:
                    self._conn.execute(
                        """
                        INSERT OR REPLACE INTO metrics
                        (timestamp, metric_type, metric_name, value, tags)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (timestamp, metric_type, metric_name, value, json.dumps(tags))
                    )
                except Exception as e:
                    logger.error(f"Failed to persist metric: {e}")

    def record_system_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record system metric (CPU, RAM, GPU, disk)."""
        self.record_metric("system", metric_name, value, tags)

    def record_rag_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record RAG metric (request rate, latency, errors)."""
        self.record_metric("rag", metric_name, value, tags)

    def record_retrieval_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record retrieval metric (retrieval time, cache hits)."""
        self.record_metric("retrieval", metric_name, value, tags)

    def record_generation_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record generation metric (TTFT, tokens/sec)."""
        self.record_metric("generation", metric_name, value, tags)

    def record_quality_metric(
        self,
        metric_name: str,
        value: float,
        tags: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record quality metric (RAGAS scores, citation accuracy)."""
        self.record_metric("quality", metric_name, value, tags)

    # ========================================================================
    # Querying Metrics
    # ========================================================================

    def get_metrics(
        self,
        metric_type: Optional[MetricType] = None,
        metric_name: Optional[str] = None,
        last_minutes: Optional[int] = None,
        last_hours: Optional[int] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        tags: Optional[Dict[str, str]] = None,
    ) -> List[MetricPoint]:
        """
        Query metrics with flexible filtering.

        Args:
            metric_type: Filter by metric type (system, rag, etc.)
            metric_name: Filter by metric name
            last_minutes: Get metrics from last N minutes
            last_hours: Get metrics from last N hours
            start_time: Start timestamp (Unix time)
            end_time: End timestamp (Unix time)
            tags: Filter by tags (must match all)

        Returns:
            List of matching metric points
        """
        # Determine time range
        now = time.time()
        if last_minutes:
            start_time = now - (last_minutes * 60)
            end_time = now
        elif last_hours:
            start_time = now - (last_hours * 3600)
            end_time = now
        elif start_time is None:
            start_time = 0

        if end_time is None:
            end_time = now

        # Filter metrics
        with self._lock:
            results = []
            for point in self._metrics:
                # Time filter
                if not (start_time <= point.timestamp <= end_time):
                    continue

                # Type filter
                if metric_type and point.metric_type != metric_type:
                    continue

                # Name filter
                if metric_name and point.metric_name != metric_name:
                    continue

                # Tags filter
                if tags:
                    if not all(point.tags.get(k) == v for k, v in tags.items()):
                        continue

                results.append(point)

        return results

    def get_latest_metric(
        self,
        metric_type: MetricType,
        metric_name: str,
        tags: Optional[Dict[str, str]] = None,
    ) -> Optional[MetricPoint]:
        """Get most recent value for a specific metric."""
        metrics = self.get_metrics(
            metric_type=metric_type,
            metric_name=metric_name,
            tags=tags,
        )
        return metrics[-1] if metrics else None

    # ========================================================================
    # Aggregations
    # ========================================================================

    def aggregate_metrics(
        self,
        metric_type: MetricType,
        metric_name: str,
        last_minutes: int = 5,
        tags: Optional[Dict[str, str]] = None,
    ) -> Dict[str, float]:
        """
        Compute aggregated statistics for a metric.

        Returns:
            Dictionary with avg, min, max, p50, p95, p99, count
        """
        metrics = self.get_metrics(
            metric_type=metric_type,
            metric_name=metric_name,
            last_minutes=last_minutes,
            tags=tags,
        )

        if not metrics:
            return {
                "count": 0,
                "avg": 0.0,
                "min": 0.0,
                "max": 0.0,
                "p50": 0.0,
                "p95": 0.0,
                "p99": 0.0,
            }

        values = sorted([m.value for m in metrics])
        count = len(values)

        return {
            "count": count,
            "avg": sum(values) / count,
            "min": values[0],
            "max": values[-1],
            "p50": self._percentile(values, 0.50),
            "p95": self._percentile(values, 0.95),
            "p99": self._percentile(values, 0.99),
        }

    @staticmethod
    def _percentile(values: List[float], p: float) -> float:
        """Calculate percentile from sorted values."""
        if not values:
            return 0.0
        k = (len(values) - 1) * p
        f = int(k)
        c = f + 1 if f + 1 < len(values) else f
        return values[f] + (k - f) * (values[c] - values[f])

    # ========================================================================
    # Maintenance
    # ========================================================================

    def cleanup_old_metrics(self) -> int:
        """
        Remove metrics older than retention period.

        Returns:
            Number of metrics removed
        """
        cutoff_time = time.time() - (self.retention_hours * 3600)

        with self._lock:
            original_count = len(self._metrics)

            # Remove old metrics from in-memory storage
            self._metrics = deque(
                (m for m in self._metrics if m.timestamp >= cutoff_time),
                maxlen=self.max_points
            )

            removed = original_count - len(self._metrics)

            # Cleanup database
            if self.persist_to_disk and self._conn:
                try:
                    self._conn.execute(
                        "DELETE FROM metrics WHERE timestamp < ?",
                        (cutoff_time,)
                    )
                except Exception as e:
                    logger.error(f"Failed to cleanup database: {e}")

        if removed > 0:
            logger.info(f"Cleaned up {removed} old metrics")

        return removed

    def get_stats(self) -> Dict[str, Any]:
        """Get collector statistics."""
        with self._lock:
            now = time.time()
            oldest = min((m.timestamp for m in self._metrics), default=now)

            # Count by type
            type_counts = {}
            for point in self._metrics:
                type_counts[point.metric_type] = type_counts.get(point.metric_type, 0) + 1

            return {
                "total_metrics": len(self._metrics),
                "metrics_by_type": type_counts,
                "oldest_metric_age_seconds": now - oldest if self._metrics else 0,
                "retention_hours": self.retention_hours,
                "max_points": self.max_points,
                "persist_to_disk": self.persist_to_disk,
            }

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            logger.info("MetricsCollector closed")
