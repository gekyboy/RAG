"""
Performance tracking for RAG queries and operations.

Tracks and analyzes:
- Query latency (p50, p95, p99)
- Request volume over time (1min, 5min, 1hour windows)
- Error rates and types
- Slowest queries identification
- Endpoint-specific performance
- Time-to-first-token (TTFT) for generation
- Tokens per second throughput
- Cache hit rates
- Top-k distribution

All metrics are recorded to MetricsCollector for dashboard visualization.
"""

import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from collections import defaultdict
import traceback

from ..core.logger import get_logger
from .metrics_collector import MetricsCollector

logger = get_logger(__name__)


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class QueryPerformance:
    """Performance metrics for a single query."""
    query_id: str
    endpoint: str
    start_time: float
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None
    status: str = "pending"  # pending, success, error
    error: Optional[str] = None
    error_traceback: Optional[str] = None

    # RAG-specific metrics
    retrieval_time_ms: Optional[float] = None
    generation_time_ms: Optional[float] = None
    num_contexts: Optional[int] = None
    cache_hit: bool = False

    # Generation metrics
    ttft_ms: Optional[float] = None  # Time to first token
    tokens_per_sec: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None

    # Quality metrics
    ragas_score: Optional[float] = None
    citation_accuracy: Optional[float] = None

    def __post_init__(self):
        """Calculate duration if end_time is set."""
        if self.end_time and not self.duration_ms:
            self.duration_ms = (self.end_time - self.start_time) * 1000


@dataclass
class PerformanceStats:
    """Aggregated performance statistics."""
    total_requests: int
    successful_requests: int
    failed_requests: int
    error_rate: float

    # Latency statistics (ms)
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float

    # Request rate
    requests_per_minute: float
    requests_per_hour: float

    # RAG metrics
    avg_retrieval_time_ms: float
    avg_generation_time_ms: float
    cache_hit_rate: float

    # Generation metrics
    avg_ttft_ms: float
    avg_tokens_per_sec: float

    # Top errors
    top_errors: List[Dict[str, Any]] = field(default_factory=list)

    # Slowest queries
    slowest_queries: List[Dict[str, Any]] = field(default_factory=list)


# ============================================================================
# Performance Tracker
# ============================================================================


class PerformanceTracker:
    """
    Track and analyze RAG query performance.

    Provides detailed performance analytics including latency distributions,
    error tracking, and RAG-specific metrics (retrieval, generation, quality).

    Example:
        >>> tracker = PerformanceTracker(metrics_collector=collector)
        >>> query_id = tracker.start_query("query_rag", endpoint="/api/query")
        >>> tracker.record_retrieval(query_id, retrieval_time_ms=150, num_contexts=5)
        >>> tracker.record_generation(query_id, generation_time_ms=800, tokens_per_sec=25)
        >>> tracker.end_query(query_id, status="success")
        >>> stats = tracker.get_performance_stats(last_minutes=5)
    """

    def __init__(
        self,
        metrics_collector: MetricsCollector,
        max_queries_tracked: int = 1000,
    ):
        """
        Initialize performance tracker.

        Args:
            metrics_collector: Collector for storing metrics
            max_queries_tracked: Maximum queries to keep in memory
        """
        self.metrics = metrics_collector
        self.max_queries = max_queries_tracked

        # Active and completed queries
        self._active_queries: Dict[str, QueryPerformance] = {}
        self._completed_queries: List[QueryPerformance] = []

        # Error tracking
        self._error_counts: Dict[str, int] = defaultdict(int)

        logger.info(
            f"PerformanceTracker initialized: max_queries={max_queries_tracked}"
        )

    # ========================================================================
    # Query Tracking
    # ========================================================================

    def start_query(self, query_id: str, endpoint: str) -> str:
        """
        Start tracking a new query.

        Args:
            query_id: Unique identifier for the query
            endpoint: API endpoint being called

        Returns:
            Query ID (same as input)
        """
        query = QueryPerformance(
            query_id=query_id,
            endpoint=endpoint,
            start_time=time.time(),
        )
        self._active_queries[query_id] = query

        # Record metric
        self.metrics.record_rag_metric(
            "request_started",
            1.0,
            tags={"endpoint": endpoint}
        )

        return query_id

    def end_query(
        self,
        query_id: str,
        status: str = "success",
        error: Optional[str] = None,
    ) -> None:
        """
        Mark query as complete and record final metrics.

        Args:
            query_id: Query identifier
            status: Final status (success, error)
            error: Error message if failed
        """
        if query_id not in self._active_queries:
            logger.warning(f"Query {query_id} not found in active queries")
            return

        query = self._active_queries.pop(query_id)
        query.end_time = time.time()
        query.duration_ms = (query.end_time - query.start_time) * 1000
        query.status = status

        if error:
            query.error = error
            query.error_traceback = traceback.format_exc()
            self._error_counts[error] += 1

        # Record to completed queries (with eviction if needed)
        self._completed_queries.append(query)
        if len(self._completed_queries) > self.max_queries:
            self._completed_queries.pop(0)

        # Record metrics
        self._record_query_metrics(query)

    def _record_query_metrics(self, query: QueryPerformance) -> None:
        """Record query metrics to collector."""
        tags = {"endpoint": query.endpoint, "status": query.status}

        # Overall latency
        if query.duration_ms:
            self.metrics.record_rag_metric(
                "query_latency_ms",
                query.duration_ms,
                tags=tags
            )

        # Success/error
        self.metrics.record_rag_metric(
            "request_completed",
            1.0,
            tags=tags
        )

        if query.status == "error":
            self.metrics.record_rag_metric(
                "request_error",
                1.0,
                tags={**tags, "error": query.error or "unknown"}
            )

        # RAG metrics
        if query.retrieval_time_ms:
            self.metrics.record_retrieval_metric(
                "retrieval_time_ms",
                query.retrieval_time_ms,
                tags=tags
            )

        if query.generation_time_ms:
            self.metrics.record_generation_metric(
                "generation_time_ms",
                query.generation_time_ms,
                tags=tags
            )

        if query.num_contexts:
            self.metrics.record_retrieval_metric(
                "num_contexts",
                float(query.num_contexts),
                tags=tags
            )

        if query.cache_hit:
            self.metrics.record_retrieval_metric(
                "cache_hit",
                1.0,
                tags=tags
            )

        # Generation metrics
        if query.ttft_ms:
            self.metrics.record_generation_metric(
                "ttft_ms",
                query.ttft_ms,
                tags=tags
            )

        if query.tokens_per_sec:
            self.metrics.record_generation_metric(
                "tokens_per_sec",
                query.tokens_per_sec,
                tags=tags
            )

        if query.prompt_tokens:
            self.metrics.record_generation_metric(
                "prompt_tokens",
                float(query.prompt_tokens),
                tags=tags
            )

        if query.completion_tokens:
            self.metrics.record_generation_metric(
                "completion_tokens",
                float(query.completion_tokens),
                tags=tags
            )

        # Quality metrics
        if query.ragas_score:
            self.metrics.record_quality_metric(
                "ragas_score",
                query.ragas_score,
                tags=tags
            )

        if query.citation_accuracy:
            self.metrics.record_quality_metric(
                "citation_accuracy",
                query.citation_accuracy,
                tags=tags
            )

    # ========================================================================
    # Specific Metric Recording
    # ========================================================================

    def record_retrieval(
        self,
        query_id: str,
        retrieval_time_ms: float,
        num_contexts: int,
        cache_hit: bool = False,
    ) -> None:
        """Record retrieval metrics for a query."""
        if query_id in self._active_queries:
            query = self._active_queries[query_id]
            query.retrieval_time_ms = retrieval_time_ms
            query.num_contexts = num_contexts
            query.cache_hit = cache_hit

    def record_generation(
        self,
        query_id: str,
        generation_time_ms: float,
        ttft_ms: Optional[float] = None,
        tokens_per_sec: Optional[float] = None,
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
    ) -> None:
        """Record generation metrics for a query."""
        if query_id in self._active_queries:
            query = self._active_queries[query_id]
            query.generation_time_ms = generation_time_ms
            query.ttft_ms = ttft_ms
            query.tokens_per_sec = tokens_per_sec
            query.prompt_tokens = prompt_tokens
            query.completion_tokens = completion_tokens

    def record_quality(
        self,
        query_id: str,
        ragas_score: Optional[float] = None,
        citation_accuracy: Optional[float] = None,
    ) -> None:
        """Record quality metrics for a query."""
        if query_id in self._active_queries:
            query = self._active_queries[query_id]
            query.ragas_score = ragas_score
            query.citation_accuracy = citation_accuracy

    # ========================================================================
    # Analytics & Statistics
    # ========================================================================

    def get_performance_stats(
        self,
        last_minutes: int = 5,
        endpoint: Optional[str] = None,
    ) -> PerformanceStats:
        """
        Get aggregated performance statistics.

        Args:
            last_minutes: Time window for stats
            endpoint: Filter by specific endpoint

        Returns:
            PerformanceStats with aggregated metrics
        """
        cutoff_time = time.time() - (last_minutes * 60)

        # Filter queries
        queries = [
            q for q in self._completed_queries
            if q.end_time and q.end_time >= cutoff_time
        ]

        if endpoint:
            queries = [q for q in queries if q.endpoint == endpoint]

        if not queries:
            return PerformanceStats(
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                error_rate=0.0,
                avg_latency_ms=0.0,
                p50_latency_ms=0.0,
                p95_latency_ms=0.0,
                p99_latency_ms=0.0,
                min_latency_ms=0.0,
                max_latency_ms=0.0,
                requests_per_minute=0.0,
                requests_per_hour=0.0,
                avg_retrieval_time_ms=0.0,
                avg_generation_time_ms=0.0,
                cache_hit_rate=0.0,
                avg_ttft_ms=0.0,
                avg_tokens_per_sec=0.0,
                top_errors=[],
                slowest_queries=[],
            )

        # Basic stats
        total = len(queries)
        successful = len([q for q in queries if q.status == "success"])
        failed = total - successful
        error_rate = (failed / total) * 100 if total > 0 else 0

        # Latency stats
        latencies = sorted([q.duration_ms for q in queries if q.duration_ms])
        avg_latency = sum(latencies) / len(latencies) if latencies else 0
        p50 = self._percentile(latencies, 0.50)
        p95 = self._percentile(latencies, 0.95)
        p99 = self._percentile(latencies, 0.99)
        min_latency = latencies[0] if latencies else 0
        max_latency = latencies[-1] if latencies else 0

        # Request rate
        time_window_minutes = last_minutes
        requests_per_minute = total / time_window_minutes if time_window_minutes > 0 else 0
        requests_per_hour = requests_per_minute * 60

        # RAG metrics
        retrieval_times = [q.retrieval_time_ms for q in queries if q.retrieval_time_ms]
        avg_retrieval = sum(retrieval_times) / len(retrieval_times) if retrieval_times else 0

        generation_times = [q.generation_time_ms for q in queries if q.generation_time_ms]
        avg_generation = sum(generation_times) / len(generation_times) if generation_times else 0

        cache_hits = len([q for q in queries if q.cache_hit])
        cache_hit_rate = (cache_hits / total) * 100 if total > 0 else 0

        # Generation metrics
        ttfts = [q.ttft_ms for q in queries if q.ttft_ms]
        avg_ttft = sum(ttfts) / len(ttfts) if ttfts else 0

        tokens_per_sec = [q.tokens_per_sec for q in queries if q.tokens_per_sec]
        avg_tokens_per_sec = sum(tokens_per_sec) / len(tokens_per_sec) if tokens_per_sec else 0

        # Top errors
        error_queries = [q for q in queries if q.status == "error"]
        error_summary = defaultdict(int)
        for q in error_queries:
            error_summary[q.error or "unknown"] += 1

        top_errors = [
            {"error": error, "count": count}
            for error, count in sorted(
                error_summary.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
        ]

        # Slowest queries
        slowest = sorted(queries, key=lambda q: q.duration_ms or 0, reverse=True)[:5]
        slowest_queries = [
            {
                "query_id": q.query_id,
                "endpoint": q.endpoint,
                "duration_ms": q.duration_ms,
                "retrieval_ms": q.retrieval_time_ms,
                "generation_ms": q.generation_time_ms,
            }
            for q in slowest
        ]

        return PerformanceStats(
            total_requests=total,
            successful_requests=successful,
            failed_requests=failed,
            error_rate=error_rate,
            avg_latency_ms=avg_latency,
            p50_latency_ms=p50,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            min_latency_ms=min_latency,
            max_latency_ms=max_latency,
            requests_per_minute=requests_per_minute,
            requests_per_hour=requests_per_hour,
            avg_retrieval_time_ms=avg_retrieval,
            avg_generation_time_ms=avg_generation,
            cache_hit_rate=cache_hit_rate,
            avg_ttft_ms=avg_ttft,
            avg_tokens_per_sec=avg_tokens_per_sec,
            top_errors=top_errors,
            slowest_queries=slowest_queries,
        )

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
    # Query Analysis
    # ========================================================================

    def get_slowest_queries(self, limit: int = 10) -> List[QueryPerformance]:
        """Get slowest queries (by total duration)."""
        return sorted(
            self._completed_queries,
            key=lambda q: q.duration_ms or 0,
            reverse=True
        )[:limit]

    def get_failed_queries(self, limit: int = 10) -> List[QueryPerformance]:
        """Get most recent failed queries."""
        failed = [q for q in self._completed_queries if q.status == "error"]
        return sorted(failed, key=lambda q: q.end_time or 0, reverse=True)[:limit]

    def get_endpoint_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get per-endpoint statistics."""
        endpoints = {}
        for query in self._completed_queries:
            if query.endpoint not in endpoints:
                endpoints[query.endpoint] = {
                    "total": 0,
                    "successful": 0,
                    "failed": 0,
                    "avg_latency_ms": 0.0,
                    "latencies": [],
                }

            ep = endpoints[query.endpoint]
            ep["total"] += 1
            if query.status == "success":
                ep["successful"] += 1
            else:
                ep["failed"] += 1

            if query.duration_ms:
                ep["latencies"].append(query.duration_ms)

        # Calculate averages
        for endpoint, stats in endpoints.items():
            if stats["latencies"]:
                stats["avg_latency_ms"] = sum(stats["latencies"]) / len(stats["latencies"])
            del stats["latencies"]  # Remove raw data

        return endpoints

    def get_tracker_stats(self) -> Dict[str, Any]:
        """Get tracker internal statistics."""
        return {
            "active_queries": len(self._active_queries),
            "completed_queries": len(self._completed_queries),
            "total_errors": sum(self._error_counts.values()),
            "unique_error_types": len(self._error_counts),
            "max_queries_tracked": self.max_queries,
        }
