"""
Analytics engine for conversation insights and trend analysis.

Provides:
- Query volume analysis (requests per hour/day/week)
- Query pattern identification
- Quality trends (RAGAS scores over time)
- Performance trends (latency percentiles)
- User engagement metrics
- Failure analysis
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager

from ..core.logger import get_logger

logger = get_logger(__name__)


class AnalyticsEngine:
    """
    Analytics engine for RAG conversation insights.

    Provides comprehensive analytics including:
    - Volume metrics (queries per time period)
    - Quality trends (RAGAS metrics over time)
    - Performance analysis (latency percentiles)
    - Query pattern identification
    - User engagement metrics
    - Failure detection

    Example:
        >>> engine = AnalyticsEngine()
        >>> volume = engine.get_query_volume(period="day")
        >>> quality = engine.get_quality_trends(days=7)
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize analytics engine.

        Args:
            db_path: Path to SQLite database (default: logs/analytics.db)
        """
        if db_path is None:
            db_path = "logs/analytics.db"

        self.db_path = Path(db_path)
        if not self.db_path.exists():
            logger.warning(f"Database not found: {self.db_path}")

        logger.info(f"Analytics engine initialized: {self.db_path}")

    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def get_query_volume(
        self,
        period: str = "hour",
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        Get query volume statistics.

        Args:
            period: Time period ("hour", "day", "week")
            start_time: Start timestamp (ISO format)
            end_time: End timestamp (ISO format)
            limit: Maximum number of data points

        Returns:
            Dict with:
            - total_queries: Total query count
            - time_series: List of {timestamp, count} dicts
            - peak_hour: Hour with most queries
            - avg_per_period: Average queries per period

        Example:
            >>> engine = AnalyticsEngine()
            >>> volume = engine.get_query_volume(period="day", limit=30)
            >>> print(volume["total_queries"])
        """
        # Map period to SQLite strftime format
        period_formats = {
            "hour": "%Y-%m-%d %H:00:00",
            "day": "%Y-%m-%d",
            "week": "%Y-W%W",
        }

        if period not in period_formats:
            raise ValueError(f"Invalid period: {period}. Use: hour, day, week")

        format_str = period_formats[period]

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Build base filter
            base_filter = "WHERE 1=1"
            params = []

            if start_time:
                base_filter += " AND timestamp >= ?"
                params.append(start_time)

            if end_time:
                base_filter += " AND timestamp <= ?"
                params.append(end_time)

            # Total queries
            cursor.execute(
                f"SELECT COUNT(*) FROM conversations {base_filter}",
                params
            )
            total_queries = cursor.fetchone()[0]

            # Time series data
            cursor.execute(
                f"""
                SELECT
                    strftime('{format_str}', timestamp) as period,
                    COUNT(*) as count
                FROM conversations {base_filter}
                GROUP BY period
                ORDER BY period DESC
                LIMIT ?
                """,
                params + [limit]
            )

            time_series = [
                {"timestamp": row["period"], "count": row["count"]}
                for row in cursor.fetchall()
            ]

            # Calculate averages
            avg_per_period = (
                total_queries / len(time_series) if time_series else 0
            )

            # Peak period
            peak = max(time_series, key=lambda x: x["count"]) if time_series else None

            return {
                "total_queries": total_queries,
                "time_series": time_series,
                "peak_period": peak,
                "avg_per_period": round(avg_per_period, 2),
            }

    def get_quality_trends(
        self,
        days: int = 7,
        metric: str = "faithfulness",
    ) -> Dict[str, Any]:
        """
        Get quality metric trends over time.

        Args:
            days: Number of days to analyze
            metric: Metric to analyze ("faithfulness", "answer_relevancy",
                    "context_precision", "context_recall")

        Returns:
            Dict with:
            - metric: Metric name
            - avg_score: Average score
            - time_series: List of {date, avg_score, count} dicts
            - trend: "improving", "declining", or "stable"

        Example:
            >>> engine = AnalyticsEngine()
            >>> trends = engine.get_quality_trends(days=7, metric="faithfulness")
        """
        valid_metrics = [
            "faithfulness", "answer_relevancy",
            "context_precision", "context_recall"
        ]

        if metric not in valid_metrics:
            raise ValueError(f"Invalid metric: {metric}. Use: {', '.join(valid_metrics)}")

        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Average score
            cursor.execute(
                f"""
                SELECT AVG({metric}) as avg_score
                FROM conversations
                WHERE timestamp >= ? AND {metric} IS NOT NULL
                """,
                (cutoff,)
            )
            result = cursor.fetchone()
            avg_score = result["avg_score"] if result["avg_score"] else 0.0

            # Time series
            cursor.execute(
                f"""
                SELECT
                    DATE(timestamp) as date,
                    AVG({metric}) as avg_score,
                    COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ? AND {metric} IS NOT NULL
                GROUP BY date
                ORDER BY date ASC
                """,
                (cutoff,)
            )

            time_series = [
                {
                    "date": row["date"],
                    "avg_score": round(row["avg_score"], 3),
                    "count": row["count"],
                }
                for row in cursor.fetchall()
            ]

            # Determine trend (simple linear regression)
            trend = self._calculate_trend(time_series)

            return {
                "metric": metric,
                "avg_score": round(avg_score, 3),
                "time_series": time_series,
                "trend": trend,
                "period_days": days,
            }

    def get_performance_trends(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get performance (latency) trends over time.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with:
            - avg_latency_ms: Average latency
            - p50_latency_ms: Median latency
            - p95_latency_ms: 95th percentile latency
            - p99_latency_ms: 99th percentile latency
            - time_series: Daily latency statistics

        Example:
            >>> engine = AnalyticsEngine()
            >>> perf = engine.get_performance_trends(days=7)
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Overall statistics
            cursor.execute(
                """
                SELECT
                    AVG(latency_ms) as avg_latency,
                    MIN(latency_ms) as min_latency,
                    MAX(latency_ms) as max_latency
                FROM conversations
                WHERE timestamp >= ? AND latency_ms IS NOT NULL
                """,
                (cutoff,)
            )
            result = cursor.fetchone()

            avg_latency = result["avg_latency"] or 0
            min_latency = result["min_latency"] or 0
            max_latency = result["max_latency"] or 0

            # Percentiles (SQLite doesn't have percentile functions, approximate)
            cursor.execute(
                """
                SELECT latency_ms
                FROM conversations
                WHERE timestamp >= ? AND latency_ms IS NOT NULL
                ORDER BY latency_ms
                """,
                (cutoff,)
            )
            latencies = [row["latency_ms"] for row in cursor.fetchall()]

            p50 = self._percentile(latencies, 50) if latencies else 0
            p95 = self._percentile(latencies, 95) if latencies else 0
            p99 = self._percentile(latencies, 99) if latencies else 0

            # Time series by day
            cursor.execute(
                """
                SELECT
                    DATE(timestamp) as date,
                    AVG(latency_ms) as avg_latency,
                    COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ? AND latency_ms IS NOT NULL
                GROUP BY date
                ORDER BY date ASC
                """,
                (cutoff,)
            )

            time_series = [
                {
                    "date": row["date"],
                    "avg_latency_ms": round(row["avg_latency"], 2),
                    "count": row["count"],
                }
                for row in cursor.fetchall()
            ]

            return {
                "avg_latency_ms": round(avg_latency, 2),
                "min_latency_ms": round(min_latency, 2),
                "max_latency_ms": round(max_latency, 2),
                "p50_latency_ms": round(p50, 2),
                "p95_latency_ms": round(p95, 2),
                "p99_latency_ms": round(p99, 2),
                "time_series": time_series,
                "period_days": days,
            }

    def get_query_patterns(
        self,
        limit: int = 20,
        min_count: int = 2,
    ) -> List[Dict[str, Any]]:
        """
        Get most common query patterns.

        Args:
            limit: Maximum number of patterns to return
            min_count: Minimum occurrence count

        Returns:
            List of dicts with:
            - question: Question text
            - count: Occurrence count
            - avg_faithfulness: Average faithfulness score
            - avg_relevancy: Average relevancy score
            - category: Query category

        Example:
            >>> engine = AnalyticsEngine()
            >>> patterns = engine.get_query_patterns(limit=10)
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    question,
                    COUNT(*) as count,
                    AVG(faithfulness) as avg_faithfulness,
                    AVG(answer_relevancy) as avg_relevancy,
                    query_category
                FROM conversations
                GROUP BY question
                HAVING count >= ?
                ORDER BY count DESC
                LIMIT ?
                """,
                (min_count, limit)
            )

            return [
                {
                    "question": row["question"],
                    "count": row["count"],
                    "avg_faithfulness": round(row["avg_faithfulness"], 3) if row["avg_faithfulness"] else None,
                    "avg_relevancy": round(row["avg_relevancy"], 3) if row["avg_relevancy"] else None,
                    "category": row["query_category"],
                }
                for row in cursor.fetchall()
            ]

    def get_user_engagement(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get user engagement metrics.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with:
            - total_sessions: Number of unique sessions
            - total_users: Number of unique users
            - avg_queries_per_session: Average queries per session
            - avg_session_duration_minutes: Average session duration

        Example:
            >>> engine = AnalyticsEngine()
            >>> engagement = engine.get_user_engagement(days=7)
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Unique sessions
            cursor.execute(
                """
                SELECT COUNT(DISTINCT session_id) as total_sessions
                FROM conversations
                WHERE timestamp >= ? AND session_id IS NOT NULL
                """,
                (cutoff,)
            )
            total_sessions = cursor.fetchone()["total_sessions"]

            # Unique users
            cursor.execute(
                """
                SELECT COUNT(DISTINCT user_id) as total_users
                FROM conversations
                WHERE timestamp >= ? AND user_id IS NOT NULL
                """,
                (cutoff,)
            )
            total_users = cursor.fetchone()["total_users"]

            # Queries per session
            cursor.execute(
                """
                SELECT AVG(query_count) as avg_queries
                FROM (
                    SELECT session_id, COUNT(*) as query_count
                    FROM conversations
                    WHERE timestamp >= ? AND session_id IS NOT NULL
                    GROUP BY session_id
                )
                """,
                (cutoff,)
            )
            result = cursor.fetchone()
            avg_queries_per_session = result["avg_queries"] or 0

            return {
                "total_sessions": total_sessions,
                "total_users": total_users,
                "avg_queries_per_session": round(avg_queries_per_session, 2),
                "period_days": days,
            }

    def get_failure_analysis(
        self,
        days: int = 7,
        low_quality_threshold: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Analyze failed or low-quality queries.

        Args:
            days: Number of days to analyze
            low_quality_threshold: Threshold for low quality scores

        Returns:
            Dict with:
            - total_low_quality: Count of low-quality responses
            - low_quality_rate: Percentage of low-quality responses
            - failed_queries: List of queries with low scores
            - common_failure_categories: Most common failure categories

        Example:
            >>> engine = AnalyticsEngine()
            >>> failures = engine.get_failure_analysis(days=7)
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Total queries
            cursor.execute(
                "SELECT COUNT(*) FROM conversations WHERE timestamp >= ?",
                (cutoff,)
            )
            total_queries = cursor.fetchone()[0]

            # Low quality queries
            cursor.execute(
                """
                SELECT COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ?
                AND (faithfulness < ? OR answer_relevancy < ?)
                """,
                (cutoff, low_quality_threshold, low_quality_threshold)
            )
            total_low_quality = cursor.fetchone()["count"]

            low_quality_rate = (
                (total_low_quality / total_queries * 100) if total_queries > 0 else 0
            )

            # Failed queries details
            cursor.execute(
                """
                SELECT
                    id,
                    question,
                    faithfulness,
                    answer_relevancy,
                    query_category,
                    timestamp
                FROM conversations
                WHERE timestamp >= ?
                AND (faithfulness < ? OR answer_relevancy < ?)
                ORDER BY timestamp DESC
                LIMIT 50
                """,
                (cutoff, low_quality_threshold, low_quality_threshold)
            )

            failed_queries = [
                {
                    "id": row["id"],
                    "question": row["question"][:100],  # Truncate
                    "faithfulness": row["faithfulness"],
                    "answer_relevancy": row["answer_relevancy"],
                    "category": row["query_category"],
                    "timestamp": row["timestamp"],
                }
                for row in cursor.fetchall()
            ]

            # Common failure categories
            cursor.execute(
                """
                SELECT
                    query_category,
                    COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ?
                AND (faithfulness < ? OR answer_relevancy < ?)
                AND query_category IS NOT NULL
                GROUP BY query_category
                ORDER BY count DESC
                LIMIT 10
                """,
                (cutoff, low_quality_threshold, low_quality_threshold)
            )

            failure_categories = [
                {"category": row["query_category"], "count": row["count"]}
                for row in cursor.fetchall()
            ]

            return {
                "total_queries": total_queries,
                "total_low_quality": total_low_quality,
                "low_quality_rate": round(low_quality_rate, 2),
                "failed_queries": failed_queries,
                "common_failure_categories": failure_categories,
                "threshold": low_quality_threshold,
                "period_days": days,
            }

    def _percentile(self, data: List[float], percentile: float) -> float:
        """
        Calculate percentile from sorted data.

        Args:
            data: Sorted list of values
            percentile: Percentile to calculate (0-100)

        Returns:
            Percentile value
        """
        if not data:
            return 0.0

        data_sorted = sorted(data)
        k = (len(data_sorted) - 1) * (percentile / 100.0)
        f = int(k)
        c = k - f

        if f + 1 < len(data_sorted):
            return data_sorted[f] + c * (data_sorted[f + 1] - data_sorted[f])
        else:
            return data_sorted[f]

    def get_top_queries(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get top N most common queries with stats.

        Args:
            limit: Number of top queries to return

        Returns:
            List of dicts with:
            - query: Query text
            - count: Number of times asked
            - avg_latency: Average latency in ms
            - success_rate: Percentage of successful queries

        Example:
            >>> engine = AnalyticsEngine()
            >>> top_queries = engine.get_top_queries(limit=10)
        """
        if not self.db_path.exists():
            logger.warning(f"Database not found: {self.db_path}")
            return []

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    question as query,
                    COUNT(*) as count,
                    AVG(latency_ms) as avg_latency,
                    SUM(CASE WHEN error IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as success_rate
                FROM conversations
                GROUP BY question
                ORDER BY count DESC
                LIMIT ?
                """,
                (limit,)
            )

            return [
                {
                    "query": row["query"],
                    "count": row["count"],
                    "avg_latency": round(row["avg_latency"], 2) if row["avg_latency"] else None,
                    "success_rate": round(row["success_rate"], 2),
                }
                for row in cursor.fetchall()
            ]

    def get_failed_queries(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get recent failed queries.

        Args:
            limit: Number of failed queries to return

        Returns:
            List of dicts with:
            - query: Query text
            - error: Error message
            - timestamp: When the error occurred
            - session_id: Session ID

        Example:
            >>> engine = AnalyticsEngine()
            >>> failed = engine.get_failed_queries(limit=20)
        """
        if not self.db_path.exists():
            logger.warning(f"Database not found: {self.db_path}")
            return []

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    question as query,
                    error,
                    timestamp,
                    session_id
                FROM conversations
                WHERE error IS NOT NULL
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,)
            )

            return [
                {
                    "query": row["query"][:200] if row["query"] else None,  # Truncate
                    "error": row["error"],
                    "timestamp": row["timestamp"],
                    "session_id": row["session_id"],
                }
                for row in cursor.fetchall()
            ]

    def _calculate_trend(self, time_series: List[Dict[str, Any]]) -> str:
        """
        Calculate trend from time series data.

        Args:
            time_series: List of dicts with "avg_score" field

        Returns:
            "improving", "declining", or "stable"
        """
        if len(time_series) < 2:
            return "stable"

        # Simple linear regression slope
        scores = [item["avg_score"] for item in time_series]
        n = len(scores)
        x_mean = (n - 1) / 2
        y_mean = sum(scores) / n

        numerator = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(scores))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return "stable"

        slope = numerator / denominator

        # Classify based on slope
        if slope > 0.01:
            return "improving"
        elif slope < -0.01:
            return "declining"
        else:
            return "stable"
