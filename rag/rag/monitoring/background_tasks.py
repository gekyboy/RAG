"""
Background monitoring tasks for continuous metric collection.

Provides background thread-based tasks:
- Continuous system metrics collection (every 30s)
- Scheduled health checks (every 30s)
- Metric aggregation and cleanup (hourly)
- Export old metrics to files (daily)

All tasks run in background threads and are gracefully stoppable.
"""

import time
import threading
from pathlib import Path
from typing import Optional, Callable
from datetime import datetime
import json

from ..core.logger import get_logger
from .metrics_collector import MetricsCollector
from .system_monitor import SystemMonitor
from .performance_tracker import PerformanceTracker

logger = get_logger(__name__)


# ============================================================================
# Background Task Manager
# ============================================================================


class BackgroundTaskManager:
    """
    Manages background monitoring tasks.

    Runs periodic tasks in separate threads:
    - System metrics collection
    - Health checks
    - Metric cleanup
    - Metric export

    Example:
        >>> manager = BackgroundTaskManager(
        ...     metrics_collector=collector,
        ...     system_monitor=monitor,
        ... )
        >>> manager.start()
        >>> # ... application runs ...
        >>> manager.stop()
    """

    def __init__(
        self,
        metrics_collector: MetricsCollector,
        system_monitor: SystemMonitor,
        performance_tracker: Optional[PerformanceTracker] = None,
        metrics_interval: float = 30.0,
        health_check_interval: float = 30.0,
        cleanup_interval: float = 3600.0,
        export_interval: float = 86400.0,
        export_dir: Optional[Path] = None,
    ):
        """
        Initialize background task manager.

        Args:
            metrics_collector: Metrics collector instance
            system_monitor: System monitor instance
            performance_tracker: Performance tracker instance (optional)
            metrics_interval: System metrics collection interval (seconds)
            health_check_interval: Health check interval (seconds)
            cleanup_interval: Metric cleanup interval (seconds)
            export_interval: Metric export interval (seconds)
            export_dir: Directory for exported metrics
        """
        self.metrics = metrics_collector
        self.system_monitor = system_monitor
        self.performance_tracker = performance_tracker
        self.metrics_interval = metrics_interval
        self.health_check_interval = health_check_interval
        self.cleanup_interval = cleanup_interval
        self.export_interval = export_interval
        self.export_dir = export_dir or Path("logs/metrics")

        # Ensure export directory exists
        self.export_dir.mkdir(parents=True, exist_ok=True)

        # Thread control
        self._running = False
        self._threads = []

        logger.info(
            f"BackgroundTaskManager initialized: "
            f"metrics_interval={metrics_interval}s, "
            f"health_check_interval={health_check_interval}s"
        )

    # ========================================================================
    # Task Control
    # ========================================================================

    def start(self) -> None:
        """Start all background tasks."""
        if self._running:
            logger.warning("Background tasks already running")
            return

        self._running = True

        # Start each task in a separate thread
        tasks = [
            ("MetricsCollector", self._collect_metrics_loop),
            ("HealthChecker", self._health_check_loop),
            ("MetricsCleanup", self._cleanup_loop),
            ("MetricsExport", self._export_loop),
        ]

        for name, task_func in tasks:
            thread = threading.Thread(
                target=task_func,
                name=name,
                daemon=True
            )
            thread.start()
            self._threads.append(thread)

        logger.info(f"Started {len(self._threads)} background tasks")

    def stop(self, timeout: float = 5.0) -> None:
        """
        Stop all background tasks gracefully.

        Args:
            timeout: Maximum time to wait for threads to stop
        """
        if not self._running:
            logger.warning("Background tasks not running")
            return

        logger.info("Stopping background tasks...")
        self._running = False

        # Wait for threads to finish
        for thread in self._threads:
            thread.join(timeout=timeout)

        self._threads.clear()
        logger.info("All background tasks stopped")

    def is_running(self) -> bool:
        """Check if background tasks are running."""
        return self._running

    # ========================================================================
    # Background Task Loops
    # ========================================================================

    def _collect_metrics_loop(self) -> None:
        """Continuously collect system metrics."""
        logger.info("Starting system metrics collection loop")

        while self._running:
            try:
                # Collect system metrics
                metrics = self.system_monitor.collect_system_metrics()

                logger.debug(
                    f"Collected metrics: CPU={metrics.cpu_percent:.1f}%, "
                    f"RAM={metrics.memory_percent:.1f}%"
                )

            except Exception as e:
                logger.error(f"Error collecting system metrics: {e}")

            # Sleep until next collection
            time.sleep(self.metrics_interval)

        logger.info("System metrics collection loop stopped")

    def _health_check_loop(self) -> None:
        """Continuously check system health."""
        logger.info("Starting health check loop")

        while self._running:
            try:
                # Check overall health
                health = self.system_monitor.check_health()

                # Log alerts
                if health.alerts:
                    for alert in health.alerts:
                        logger.warning(f"Health alert: {alert}")

                logger.debug(f"Health status: {health.status.value}")

            except Exception as e:
                logger.error(f"Error during health check: {e}")

            # Sleep until next check
            time.sleep(self.health_check_interval)

        logger.info("Health check loop stopped")

    def _cleanup_loop(self) -> None:
        """Periodically cleanup old metrics."""
        logger.info("Starting metrics cleanup loop")

        while self._running:
            try:
                # Cleanup old metrics
                removed = self.metrics.cleanup_old_metrics()

                if removed > 0:
                    logger.info(f"Cleaned up {removed} old metrics")

            except Exception as e:
                logger.error(f"Error during metrics cleanup: {e}")

            # Sleep until next cleanup
            time.sleep(self.cleanup_interval)

        logger.info("Metrics cleanup loop stopped")

    def _export_loop(self) -> None:
        """Periodically export metrics to files."""
        logger.info("Starting metrics export loop")

        while self._running:
            try:
                # Export metrics
                self._export_metrics()

            except Exception as e:
                logger.error(f"Error during metrics export: {e}")

            # Sleep until next export
            time.sleep(self.export_interval)

        logger.info("Metrics export loop stopped")

    # ========================================================================
    # Metric Export
    # ========================================================================

    def _export_metrics(self) -> None:
        """Export current metrics to JSON file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_file = self.export_dir / f"metrics_{timestamp}.json"

        try:
            # Gather all metrics
            export_data = {
                "timestamp": time.time(),
                "export_time": timestamp,
                "collector_stats": self.metrics.get_stats(),
                "system_health": None,
                "performance_stats": None,
            }

            # Add system health
            try:
                health = self.system_monitor.check_health()
                export_data["system_health"] = {
                    "status": health.status.value,
                    "cpu_status": health.cpu_status.value,
                    "memory_status": health.memory_status.value,
                    "disk_status": health.disk_status.value,
                    "gpu_status": health.gpu_status.value,
                    "ollama_status": health.ollama_status.value,
                    "alerts": health.alerts,
                }
            except Exception as e:
                logger.error(f"Failed to export system health: {e}")

            # Add performance stats
            if self.performance_tracker:
                try:
                    stats = self.performance_tracker.get_performance_stats(
                        last_minutes=60
                    )
                    export_data["performance_stats"] = {
                        "total_requests": stats.total_requests,
                        "successful_requests": stats.successful_requests,
                        "failed_requests": stats.failed_requests,
                        "error_rate": stats.error_rate,
                        "avg_latency_ms": stats.avg_latency_ms,
                        "p95_latency_ms": stats.p95_latency_ms,
                        "p99_latency_ms": stats.p99_latency_ms,
                        "requests_per_hour": stats.requests_per_hour,
                        "top_errors": stats.top_errors,
                    }
                except Exception as e:
                    logger.error(f"Failed to export performance stats: {e}")

            # Write to file
            with open(export_file, 'w') as f:
                json.dump(export_data, f, indent=2)

            logger.info(f"Exported metrics to {export_file}")

        except Exception as e:
            logger.error(f"Failed to export metrics: {e}")

    # ========================================================================
    # Utilities
    # ========================================================================

    def get_task_status(self) -> dict:
        """Get status of all background tasks."""
        return {
            "running": self._running,
            "active_threads": len([t for t in self._threads if t.is_alive()]),
            "total_threads": len(self._threads),
            "thread_details": [
                {
                    "name": t.name,
                    "alive": t.is_alive(),
                }
                for t in self._threads
            ],
        }


# ============================================================================
# Global Manager Instance
# ============================================================================

_global_manager: Optional[BackgroundTaskManager] = None


def start_background_monitoring(
    metrics_collector: MetricsCollector,
    system_monitor: SystemMonitor,
    performance_tracker: Optional[PerformanceTracker] = None,
    **kwargs
) -> BackgroundTaskManager:
    """
    Start global background monitoring.

    Args:
        metrics_collector: Metrics collector instance
        system_monitor: System monitor instance
        performance_tracker: Performance tracker instance (optional)
        **kwargs: Additional arguments for BackgroundTaskManager

    Returns:
        BackgroundTaskManager instance
    """
    global _global_manager

    if _global_manager and _global_manager.is_running():
        logger.warning("Background monitoring already running")
        return _global_manager

    _global_manager = BackgroundTaskManager(
        metrics_collector=metrics_collector,
        system_monitor=system_monitor,
        performance_tracker=performance_tracker,
        **kwargs
    )
    _global_manager.start()

    logger.info("Global background monitoring started")
    return _global_manager


def stop_background_monitoring(timeout: float = 5.0) -> None:
    """
    Stop global background monitoring.

    Args:
        timeout: Maximum time to wait for threads to stop
    """
    global _global_manager

    if _global_manager:
        _global_manager.stop(timeout=timeout)
        _global_manager = None
        logger.info("Global background monitoring stopped")
    else:
        logger.warning("No background monitoring to stop")


def get_background_monitoring() -> Optional[BackgroundTaskManager]:
    """Get global background monitoring manager."""
    return _global_manager
