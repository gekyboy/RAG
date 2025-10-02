"""
Dashboard API endpoints for real-time metrics visualization.

Provides REST and WebSocket endpoints:
- GET /api/dashboard/metrics: Current system metrics
- GET /api/dashboard/performance: Performance statistics
- GET /api/dashboard/health: Detailed health status
- GET /api/dashboard/analytics: Query analytics
- WebSocket /ws/dashboard: Real-time metric streaming

All endpoints return JSON for dashboard consumption.
"""

import asyncio
import json
import time
from typing import Dict, Any, Optional
from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import JSONResponse

from ..core.logger import get_logger
from .metrics_collector import MetricsCollector
from .system_monitor import SystemMonitor
from .performance_tracker import PerformanceTracker
from .background_tasks import get_background_monitoring

logger = get_logger(__name__)


# ============================================================================
# Router Setup
# ============================================================================

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


# ============================================================================
# Global State (injected by main app)
# ============================================================================

_metrics_collector: Optional[MetricsCollector] = None
_system_monitor: Optional[SystemMonitor] = None
_performance_tracker: Optional[PerformanceTracker] = None


def init_dashboard_api(
    metrics_collector: MetricsCollector,
    system_monitor: SystemMonitor,
    performance_tracker: PerformanceTracker,
) -> None:
    """
    Initialize dashboard API with monitoring instances.

    Args:
        metrics_collector: Metrics collector instance
        system_monitor: System monitor instance
        performance_tracker: Performance tracker instance
    """
    global _metrics_collector, _system_monitor, _performance_tracker

    _metrics_collector = metrics_collector
    _system_monitor = system_monitor
    _performance_tracker = performance_tracker

    logger.info("Dashboard API initialized")


def get_performance_tracker() -> Optional[PerformanceTracker]:
    """Get the initialized performance tracker instance."""
    return _performance_tracker


# ============================================================================
# REST Endpoints
# ============================================================================


@router.get("/metrics")
async def get_current_metrics(
    metric_type: Optional[str] = Query(None, description="Filter by metric type"),
    last_minutes: int = Query(5, description="Time window in minutes", ge=1, le=60),
) -> JSONResponse:
    """
    Get current system metrics.

    Returns aggregated metrics for the specified time window:
    - System metrics (CPU, RAM, GPU, disk)
    - RAG metrics (request rate, latency, errors)
    - Retrieval metrics (retrieval time, cache hits)
    - Generation metrics (TTFT, tokens/sec)

    Falls back to database queries if metrics collector is empty.

    Query Parameters:
        metric_type: Filter by type (system, rag, retrieval, generation, quality)
        last_minutes: Time window (default: 5 minutes)

    Returns:
        JSON with current metrics
    """
    if not _metrics_collector:
        logger.info("Metrics collector not initialized, attempting database fallback")
        # Fallback to database
        return JSONResponse(content=_get_metrics_from_db())

    try:
        response = {
            "timestamp": time.time(),
            "time_window_minutes": last_minutes,
            "metrics": {},
        }

        # System metrics
        if not metric_type or metric_type == "system":
            response["metrics"]["system"] = {
                "cpu": _metrics_collector.aggregate_metrics(
                    "system", "cpu_percent", last_minutes
                ),
                "memory": _metrics_collector.aggregate_metrics(
                    "system", "memory_percent", last_minutes
                ),
                "disk_io_read": _metrics_collector.aggregate_metrics(
                    "system", "disk_io_read_mb", last_minutes
                ),
                "disk_io_write": _metrics_collector.aggregate_metrics(
                    "system", "disk_io_write_mb", last_minutes
                ),
            }

            # Add GPU if available
            gpu_util = _metrics_collector.get_latest_metric("system", "gpu_utilization")
            if gpu_util:
                response["metrics"]["system"]["gpu"] = _metrics_collector.aggregate_metrics(
                    "system", "gpu_utilization", last_minutes
                )

        # RAG metrics
        if not metric_type or metric_type == "rag":
            response["metrics"]["rag"] = {
                "latency": _metrics_collector.aggregate_metrics(
                    "rag", "query_latency_ms", last_minutes
                ),
                "request_rate": _calculate_request_rate(last_minutes),
                "error_rate": _calculate_error_rate(last_minutes),
            }

        # Retrieval metrics
        if not metric_type or metric_type == "retrieval":
            response["metrics"]["retrieval"] = {
                "retrieval_time": _metrics_collector.aggregate_metrics(
                    "retrieval", "retrieval_time_ms", last_minutes
                ),
                "cache_hit_rate": _calculate_cache_hit_rate(last_minutes),
                "num_contexts": _metrics_collector.aggregate_metrics(
                    "retrieval", "num_contexts", last_minutes
                ),
            }

        # Generation metrics
        if not metric_type or metric_type == "generation":
            response["metrics"]["generation"] = {
                "generation_time": _metrics_collector.aggregate_metrics(
                    "generation", "generation_time_ms", last_minutes
                ),
                "ttft": _metrics_collector.aggregate_metrics(
                    "generation", "ttft_ms", last_minutes
                ),
                "tokens_per_sec": _metrics_collector.aggregate_metrics(
                    "generation", "tokens_per_sec", last_minutes
                ),
            }

        # Quality metrics
        if not metric_type or metric_type == "quality":
            response["metrics"]["quality"] = {
                "ragas_score": _metrics_collector.aggregate_metrics(
                    "quality", "ragas_score", last_minutes
                ),
                "citation_accuracy": _metrics_collector.aggregate_metrics(
                    "quality", "citation_accuracy", last_minutes
                ),
            }

        return JSONResponse(content=response)

    except Exception as e:
        logger.error(f"Error getting current metrics: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@router.get("/performance")
async def get_performance_stats(
    last_minutes: int = Query(5, description="Time window in minutes", ge=1, le=60),
    endpoint: Optional[str] = Query(None, description="Filter by endpoint"),
) -> JSONResponse:
    """
    Get performance statistics.

    Returns detailed performance analytics:
    - Request counts and rates
    - Latency distributions (p50, p95, p99)
    - Error rates and top errors
    - Slowest queries
    - Per-endpoint statistics

    Query Parameters:
        last_minutes: Time window (default: 5 minutes)
        endpoint: Filter by specific endpoint

    Returns:
        JSON with performance statistics
    """
    if not _performance_tracker:
        return JSONResponse(
            status_code=503,
            content={"error": "Performance tracker not initialized"}
        )

    try:
        # Get overall stats
        stats = _performance_tracker.get_performance_stats(
            last_minutes=last_minutes,
            endpoint=endpoint,
        )

        # Get endpoint-specific stats
        endpoint_stats = _performance_tracker.get_endpoint_stats()

        # Get tracker stats
        tracker_stats = _performance_tracker.get_tracker_stats()

        response = {
            "timestamp": time.time(),
            "time_window_minutes": last_minutes,
            "overall": {
                "total_requests": stats.total_requests,
                "successful_requests": stats.successful_requests,
                "failed_requests": stats.failed_requests,
                "error_rate": stats.error_rate,
                "requests_per_minute": stats.requests_per_minute,
                "requests_per_hour": stats.requests_per_hour,
            },
            "latency": {
                "avg_ms": stats.avg_latency_ms,
                "p50_ms": stats.p50_latency_ms,
                "p95_ms": stats.p95_latency_ms,
                "p99_ms": stats.p99_latency_ms,
                "min_ms": stats.min_latency_ms,
                "max_ms": stats.max_latency_ms,
            },
            "rag_breakdown": {
                "avg_retrieval_ms": stats.avg_retrieval_time_ms,
                "avg_generation_ms": stats.avg_generation_time_ms,
                "cache_hit_rate": stats.cache_hit_rate,
            },
            "generation": {
                "avg_ttft_ms": stats.avg_ttft_ms,
                "avg_tokens_per_sec": stats.avg_tokens_per_sec,
            },
            "errors": {
                "top_errors": stats.top_errors,
            },
            "slowest_queries": stats.slowest_queries,
            "endpoints": endpoint_stats,
            "tracker": tracker_stats,
        }

        return JSONResponse(content=response)

    except Exception as e:
        logger.error(f"Error getting performance stats: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@router.get("/health")
async def get_health_status() -> JSONResponse:
    """
    Get detailed health status.

    Returns comprehensive health information:
    - Overall health status
    - Component-specific status (CPU, RAM, GPU, disk, Ollama)
    - Active alerts
    - System information
    - Ollama service details

    Returns:
        JSON with health status
    """
    if not _system_monitor:
        return JSONResponse(
            status_code=503,
            content={"error": "System monitor not initialized"}
        )

    try:
        # Get health status
        health = _system_monitor.check_health()

        # Get system info
        system_info = _system_monitor.get_system_info()

        # Get current metrics
        current_metrics = _system_monitor.collect_system_metrics()

        # Get Ollama health
        ollama_health = _system_monitor.check_ollama_health()

        # Get background task status
        bg_status = {}
        bg_manager = get_background_monitoring()
        if bg_manager:
            bg_status = bg_manager.get_task_status()

        response = {
            "timestamp": time.time(),
            "overall_status": health.status.value,
            "components": {
                "cpu": {
                    "status": health.cpu_status.value,
                    "current_percent": current_metrics.cpu_percent,
                    "threshold": _system_monitor.cpu_threshold,
                },
                "memory": {
                    "status": health.memory_status.value,
                    "current_percent": current_metrics.memory_percent,
                    "used_gb": current_metrics.memory_used_gb,
                    "total_gb": current_metrics.memory_total_gb,
                    "threshold": _system_monitor.memory_threshold,
                },
                "disk": {
                    "status": health.disk_status.value,
                    "usage_percent": current_metrics.disk_usage_percent,
                    "io_read_mb_per_sec": current_metrics.disk_io_read_mb,
                    "io_write_mb_per_sec": current_metrics.disk_io_write_mb,
                    "threshold": _system_monitor.disk_threshold,
                },
                "gpu": {
                    "status": health.gpu_status.value,
                    "available": current_metrics.gpu_utilization is not None,
                    "utilization_percent": current_metrics.gpu_utilization,
                    "memory_used_gb": current_metrics.gpu_memory_used_gb,
                    "memory_total_gb": current_metrics.gpu_memory_total_gb,
                    "temperature": current_metrics.gpu_temperature,
                    "threshold": _system_monitor.gpu_threshold if current_metrics.gpu_utilization else None,
                },
                "ollama": {
                    "status": health.ollama_status.value,
                    "is_healthy": ollama_health.is_healthy,
                    "response_time_ms": ollama_health.response_time_ms,
                    "error": ollama_health.error,
                    "models_available": ollama_health.models_available,
                },
            },
            "alerts": health.alerts,
            "system_info": system_info,
            "background_tasks": bg_status,
        }

        return JSONResponse(content=response)

    except Exception as e:
        logger.error(f"Error getting health status: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@router.get("/query-analytics")
async def get_query_analytics(
    limit: int = Query(10, description="Number of results", ge=1, le=100),
) -> JSONResponse:
    """
    Get detailed query analytics.

    Returns detailed query analysis:
    - Slowest queries
    - Recent failed queries
    - Per-endpoint statistics

    Query Parameters:
        limit: Number of queries to return (default: 10)

    Returns:
        JSON with query analytics
    """
    if not _performance_tracker:
        return JSONResponse(
            status_code=503,
            content={"error": "Performance tracker not initialized"}
        )

    try:
        # Get slowest queries
        slowest = _performance_tracker.get_slowest_queries(limit=limit)

        # Get failed queries
        failed = _performance_tracker.get_failed_queries(limit=limit)

        # Get endpoint stats
        endpoints = _performance_tracker.get_endpoint_stats()

        response = {
            "timestamp": time.time(),
            "slowest_queries": [
                {
                    "query_id": q.query_id,
                    "endpoint": q.endpoint,
                    "duration_ms": q.duration_ms,
                    "retrieval_ms": q.retrieval_time_ms,
                    "generation_ms": q.generation_time_ms,
                    "num_contexts": q.num_contexts,
                    "status": q.status,
                    "timestamp": q.start_time,
                }
                for q in slowest
            ],
            "failed_queries": [
                {
                    "query_id": q.query_id,
                    "endpoint": q.endpoint,
                    "error": q.error,
                    "duration_ms": q.duration_ms,
                    "timestamp": q.start_time,
                }
                for q in failed
            ],
            "endpoints": endpoints,
        }

        return JSONResponse(content=response)

    except Exception as e:
        logger.error(f"Error getting query analytics: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


@router.get("/analytics")
async def get_analytics_metrics(
    time_range: str = Query("24h", description="Time range (1h, 6h, 24h, 7d, 30d)")
) -> JSONResponse:
    """
    Get time-series analytics metrics for dashboard.

    Returns time series data for:
    - Query volume over time
    - Average latency over time
    - Success rate over time
    - RAGAS quality scores over time

    Query Parameters:
        time_range: Time window (1h, 6h, 24h, 7d, 30d)

    Returns:
        JSON with time-series analytics metrics
    """
    # Return empty structure if trackers not initialized
    empty_response = {
        "query_volume": {"timestamps": [], "values": [], "label": "Queries"},
        "avg_latency": {"timestamps": [], "values": [], "label": "Latency (ms)"},
        "success_rate": {"timestamps": [], "values": [], "label": "Success Rate"},
        "ragas_scores": {
            "faithfulness": {"timestamps": [], "values": [], "label": "Faithfulness"},
            "relevance": {"timestamps": [], "values": [], "label": "Relevance"},
            "context_precision": {"timestamps": [], "values": [], "label": "Precision"}
        }
    }

    # Try performance tracker first (preferred source)
    if not _performance_tracker or not _metrics_collector:
        logger.info("Performance tracker not available, attempting fallback to analytics.db")

        # Fallback to analytics.db if tracker not available
        try:
            from ..analytics.conversation_logger import get_conversation_logger

            # Check if database exists
            conv_logger = get_conversation_logger()
            if not conv_logger.db_path.exists():
                logger.warning(f"Analytics database not found at {conv_logger.db_path}")
                return JSONResponse(status_code=200, content=empty_response)

            logger.info(f"Analytics database found at {conv_logger.db_path}, but time-series analytics not yet implemented")

            # Note: Full analytics from DB is future work
            # For now, return empty structure to prevent frontend crashes
            # This allows dashboard to show "no data yet" gracefully
            return JSONResponse(status_code=200, content=empty_response)

        except Exception as e:
            logger.warning(f"Analytics fallback failed: {e}")
            return JSONResponse(status_code=200, content=empty_response)

    try:
        from ..analytics.conversation_logger import get_conversation_logger
        from datetime import timedelta

        # Convert time_range to minutes and datetime range
        time_map = {"1h": 60, "6h": 360, "24h": 1440, "7d": 10080, "30d": 43200}
        minutes = time_map.get(time_range, 1440)

        # Calculate time window
        now = datetime.now()
        start_time = now - timedelta(minutes=minutes)

        # Get database connection
        conv_logger = get_conversation_logger()
        if not conv_logger.db_path.exists():
            logger.warning(f"Analytics database not found at {conv_logger.db_path}")
            return JSONResponse(status_code=200, content=empty_response)

        # Determine time bucket size for aggregation
        if minutes <= 60:  # 1h
            bucket_minutes = 5  # 5-minute buckets
            date_format = '%Y-%m-%d %H:%M:00'
        elif minutes <= 1440:  # 24h
            bucket_minutes = 60  # 1-hour buckets
            date_format = '%Y-%m-%d %H:00:00'
        else:  # 7d, 30d
            bucket_minutes = 1440  # 1-day buckets
            date_format = '%Y-%m-%d'

        with conv_logger._get_connection() as conn:
            cursor = conn.cursor()

            # Query 1: Query volume time series (REAL DATA)
            cursor.execute(f"""
                SELECT
                    strftime('{date_format}', timestamp) as time_bucket,
                    COUNT(*) as count
                FROM conversations
                WHERE datetime(timestamp) >= datetime(?)
                GROUP BY time_bucket
                ORDER BY time_bucket
            """, (start_time.isoformat(),))

            volume_rows = cursor.fetchall()
            volume_timestamps = [row["time_bucket"] for row in volume_rows]
            volume_values = [row["count"] for row in volume_rows]

            # Query 2: Average latency time series (REAL DATA)
            cursor.execute(f"""
                SELECT
                    strftime('{date_format}', timestamp) as time_bucket,
                    AVG(latency_ms) as avg_latency
                FROM conversations
                WHERE datetime(timestamp) >= datetime(?)
                  AND latency_ms IS NOT NULL
                GROUP BY time_bucket
                ORDER BY time_bucket
            """, (start_time.isoformat(),))

            latency_rows = cursor.fetchall()
            latency_timestamps = [row["time_bucket"] for row in latency_rows]
            latency_values = [round(row["avg_latency"], 2) if row["avg_latency"] else 0 for row in latency_rows]

            # Query 3: Success rate time series (REAL DATA)
            cursor.execute(f"""
                SELECT
                    strftime('{date_format}', timestamp) as time_bucket,
                    SUM(CASE WHEN error IS NULL THEN 1 ELSE 0 END) * 1.0 / COUNT(*) as success_rate
                FROM conversations
                WHERE datetime(timestamp) >= datetime(?)
                GROUP BY time_bucket
                ORDER BY time_bucket
            """, (start_time.isoformat(),))

            success_rows = cursor.fetchall()
            success_timestamps = [row["time_bucket"] for row in success_rows]
            success_values = [round(row["success_rate"], 4) if row["success_rate"] else 0 for row in success_rows]

            # Query 4: RAGAS scores time series (REAL DATA - may be empty if not evaluated yet)
            cursor.execute(f"""
                SELECT
                    strftime('{date_format}', timestamp) as time_bucket,
                    AVG(faithfulness) as avg_faithfulness,
                    AVG(answer_relevancy) as avg_relevance,
                    AVG(context_precision) as avg_precision
                FROM conversations
                WHERE datetime(timestamp) >= datetime(?)
                  AND faithfulness IS NOT NULL
                GROUP BY time_bucket
                ORDER BY time_bucket
            """, (start_time.isoformat(),))

            ragas_rows = cursor.fetchall()
            ragas_timestamps = [row["time_bucket"] for row in ragas_rows]

            # Build RAGAS values (empty if no data yet)
            ragas_values = {
                "faithfulness": [round(row["avg_faithfulness"], 4) if row["avg_faithfulness"] else None for row in ragas_rows],
                "relevance": [round(row["avg_relevance"], 4) if row["avg_relevance"] else None for row in ragas_rows],
                "context_precision": [round(row["avg_precision"], 4) if row["avg_precision"] else None for row in ragas_rows]
            }

        # Build response with REAL data
        response = {
            "query_volume": {
                "timestamps": volume_timestamps,
                "values": volume_values,
                "label": "Queries"
            },
            "avg_latency": {
                "timestamps": latency_timestamps,
                "values": latency_values,
                "label": "Latency (ms)"
            },
            "success_rate": {
                "timestamps": success_timestamps,
                "values": success_values,
                "label": "Success Rate"
            },
            "ragas_scores": {
                "faithfulness": {
                    "timestamps": ragas_timestamps,
                    "values": ragas_values["faithfulness"],
                    "label": "Faithfulness"
                },
                "relevance": {
                    "timestamps": ragas_timestamps,
                    "values": ragas_values["relevance"],
                    "label": "Relevance"
                },
                "context_precision": {
                    "timestamps": ragas_timestamps,
                    "values": ragas_values["context_precision"],
                    "label": "Context Precision"
                }
            }
        }

        logger.info(f"Retrieved real analytics: {len(volume_values)} query volume points, {len(ragas_timestamps)} RAGAS points")
        return JSONResponse(status_code=200, content=response)

    except Exception as e:
        logger.error(f"Error getting analytics metrics: {e}")
        # Return empty structure on error instead of failing
        return JSONResponse(status_code=200, content=empty_response)


@router.get("/alerts")
async def get_alerts(
    include_resolved: bool = Query(False, description="Include resolved alerts")
) -> JSONResponse:
    """Get system alerts based on resource thresholds."""
    if _system_monitor is None:
        return JSONResponse(
            status_code=503,
            content={"error": "Monitoring system not initialized"}
        )

    try:
        alerts = _system_monitor.get_alerts(include_resolved)
        return JSONResponse(content={"alerts": alerts, "total": len(alerts)})
    except Exception as e:
        logger.error(f"Failed to get alerts: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


# ============================================================================
# WebSocket Endpoint
# ============================================================================


@router.websocket("/ws")
async def websocket_dashboard(websocket: WebSocket):
    """
    WebSocket endpoint for real-time metric streaming.

    Streams metrics every second:
    - System metrics (CPU, RAM, GPU)
    - Performance metrics (latency, request rate)
    - Health status
    - Alerts

    Example client:
        ws = new WebSocket("ws://localhost:8000/api/dashboard/ws");
        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            console.log("Metrics:", data);
        };
    """
    await websocket.accept()
    logger.info(f"WebSocket connected: {websocket.client}")

    try:
        while True:
            # Collect current data
            data = await _collect_dashboard_data()

            # Send to client
            await websocket.send_json(data)

            # Wait before next update (1 second)
            await asyncio.sleep(1.0)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {websocket.client}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass


async def _collect_dashboard_data() -> Dict[str, Any]:
    """Collect all dashboard data for WebSocket streaming."""
    data = {
        "timestamp": time.time(),
        "system": None,
        "performance": None,
        "health": None,
    }

    # System metrics
    if _system_monitor:
        try:
            metrics = _system_monitor.collect_system_metrics()
            data["system"] = {
                "cpu_percent": metrics.cpu_percent,
                "memory_percent": metrics.memory_percent,
                "memory_used_gb": metrics.memory_used_gb,
                "disk_io_read_mb": metrics.disk_io_read_mb,
                "disk_io_write_mb": metrics.disk_io_write_mb,
                "gpu_utilization": metrics.gpu_utilization,
                "gpu_memory_used_gb": metrics.gpu_memory_used_gb,
                "gpu_temperature": metrics.gpu_temperature,
            }
        except Exception as e:
            logger.error(f"Error collecting system metrics for WebSocket: {e}")

    # Performance stats
    if _performance_tracker:
        try:
            stats = _performance_tracker.get_performance_stats(last_minutes=1)
            data["performance"] = {
                "total_requests": stats.total_requests,
                "error_rate": stats.error_rate,
                "avg_latency_ms": stats.avg_latency_ms,
                "p95_latency_ms": stats.p95_latency_ms,
                "requests_per_minute": stats.requests_per_minute,
            }
        except Exception as e:
            logger.error(f"Error collecting performance stats for WebSocket: {e}")

    # Health status
    if _system_monitor:
        try:
            health = _system_monitor.check_health()
            data["health"] = {
                "status": health.status.value,
                "alerts": health.alerts,
            }
        except Exception as e:
            logger.error(f"Error collecting health status for WebSocket: {e}")

    return data


# ============================================================================
# Helper Functions
# ============================================================================


def _get_metrics_from_db() -> Dict[str, Any]:
    """
    Get metrics directly from database when performance tracker unavailable.

    This is a fallback mechanism that queries the conversations database
    to provide basic metrics when the in-memory performance tracker is empty.

    Returns:
        Dict with basic metrics (total_queries, avg_latency_ms, success_rate)
    """
    try:
        from ..analytics.conversation_logger import get_conversation_logger

        conv_logger = get_conversation_logger()

        # Check if database exists
        if not conv_logger.db_path.exists():
            logger.warning(f"Analytics database not found at {conv_logger.db_path}")
            return {
                "timestamp": time.time(),
                "total_queries": 0,
                "avg_latency_ms": 0.0,
                "success_rate": 0.0,
                "source": "database_fallback_no_data"
            }

        with conv_logger._get_connection() as conn:
            cursor = conn.cursor()

            # Total queries
            cursor.execute("SELECT COUNT(*) as count FROM conversations")
            total_queries = cursor.fetchone()["count"]

            # Average latency
            cursor.execute("""
                SELECT AVG(latency_ms) as avg_latency
                FROM conversations
                WHERE latency_ms IS NOT NULL
            """)
            result = cursor.fetchone()
            avg_latency = result["avg_latency"] if result["avg_latency"] is not None else 0.0

            # Success rate
            cursor.execute("""
                SELECT
                    100.0 * SUM(CASE WHEN error IS NULL THEN 1 ELSE 0 END) / COUNT(*) as success_rate
                FROM conversations
            """)
            result = cursor.fetchone()
            success_rate = result["success_rate"] if result["success_rate"] is not None else 0.0

            logger.info(f"Database fallback: {total_queries} queries, {avg_latency:.2f}ms avg, {success_rate:.2f}% success")

            return {
                "timestamp": time.time(),
                "total_queries": total_queries,
                "avg_latency_ms": round(avg_latency, 2),
                "success_rate": round(success_rate, 2),
                "source": "database_fallback"
            }

    except Exception as e:
        logger.error(f"Failed to get metrics from DB: {e}")
        return {
            "timestamp": time.time(),
            "total_queries": 0,
            "avg_latency_ms": 0.0,
            "success_rate": 0.0,
            "source": "database_fallback_error",
            "error": str(e)
        }


def _calculate_request_rate(last_minutes: int) -> float:
    """Calculate request rate (requests per minute)."""
    if not _metrics_collector:
        return 0.0

    metrics = _metrics_collector.get_metrics(
        metric_type="rag",
        metric_name="request_completed",
        last_minutes=last_minutes,
    )

    if not metrics or last_minutes == 0:
        return 0.0

    return len(metrics) / last_minutes


def _calculate_error_rate(last_minutes: int) -> float:
    """Calculate error rate (%)."""
    if not _metrics_collector:
        return 0.0

    all_requests = _metrics_collector.get_metrics(
        metric_type="rag",
        metric_name="request_completed",
        last_minutes=last_minutes,
    )

    error_requests = _metrics_collector.get_metrics(
        metric_type="rag",
        metric_name="request_error",
        last_minutes=last_minutes,
    )

    if not all_requests:
        return 0.0

    return (len(error_requests) / len(all_requests)) * 100


def _calculate_cache_hit_rate(last_minutes: int) -> float:
    """Calculate cache hit rate (%)."""
    if not _metrics_collector:
        return 0.0

    all_retrievals = _metrics_collector.get_metrics(
        metric_type="retrieval",
        metric_name="retrieval_time_ms",
        last_minutes=last_minutes,
    )

    cache_hits = _metrics_collector.get_metrics(
        metric_type="retrieval",
        metric_name="cache_hit",
        last_minutes=last_minutes,
    )

    if not all_retrievals:
        return 0.0

    return (len(cache_hits) / len(all_retrievals)) * 100
