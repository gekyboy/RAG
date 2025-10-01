"""
Integration module for setting up monitoring in FastAPI app.

Provides easy setup for complete monitoring system:
- Metrics collector
- System monitor
- Performance tracker
- Background tasks
- Dashboard API
- Metrics middleware

Example:
    >>> from fastapi import FastAPI
    >>> from rag.monitoring.integration import setup_monitoring
    >>>
    >>> app = FastAPI()
    >>> config = load_config("configs/evaluation.yaml")
    >>> monitoring = setup_monitoring(app, config)
"""

from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

from fastapi import FastAPI

from ..core.logger import get_logger
from ..core.config import PipelineConfig
from .metrics_collector import MetricsCollector
from .system_monitor import SystemMonitor
from .performance_tracker import PerformanceTracker
from .background_tasks import BackgroundTaskManager
from .dashboard_api import router as dashboard_router, init_dashboard_api
from .middleware import MetricsMiddleware

logger = get_logger(__name__)


# ============================================================================
# Monitoring Components Container
# ============================================================================


@dataclass
class MonitoringComponents:
    """Container for all monitoring components."""
    metrics_collector: MetricsCollector
    system_monitor: SystemMonitor
    performance_tracker: PerformanceTracker
    background_manager: BackgroundTaskManager


# ============================================================================
# Setup Function
# ============================================================================


def setup_monitoring(
    app: FastAPI,
    config: Optional[PipelineConfig] = None,
    monitoring_config: Optional[Dict[str, Any]] = None,
) -> MonitoringComponents:
    """
    Setup complete monitoring system for FastAPI app.

    This function:
    1. Initializes metrics collector
    2. Initializes system monitor
    3. Initializes performance tracker
    4. Sets up dashboard API routes
    5. Adds metrics middleware
    6. Starts background monitoring tasks

    Args:
        app: FastAPI application instance
        config: Pipeline configuration (optional)
        monitoring_config: Custom monitoring config (optional)

    Returns:
        MonitoringComponents with all initialized components

    Example:
        >>> app = FastAPI()
        >>> config = load_config("configs/evaluation.yaml")
        >>> monitoring = setup_monitoring(app, config)
        >>> # Monitoring is now active!
    """
    logger.info("Setting up monitoring system...")

    # Get monitoring config
    if monitoring_config is None and config:
        # Extract from PipelineConfig if available
        monitoring_config = getattr(config, "monitoring", {})

    if not monitoring_config:
        # Use defaults
        monitoring_config = _get_default_monitoring_config()

    # 1. Initialize metrics collector
    collector_config = monitoring_config.get("metrics_collector", {})
    metrics_collector = MetricsCollector(
        retention_hours=collector_config.get("retention_hours", 24),
        max_points_in_memory=collector_config.get("max_points_in_memory", 100_000),
        persist_to_disk=collector_config.get("persist_to_disk", True),
        db_path=Path(collector_config.get("db_path", "logs/metrics/metrics.db")),
    )
    logger.info("✓ Metrics collector initialized")

    # 2. Initialize system monitor
    monitor_config = monitoring_config.get("system_monitor", {})
    ollama_host = config.ollama.host if config else "http://localhost:11434"

    system_monitor = SystemMonitor(
        metrics_collector=metrics_collector,
        ollama_host=ollama_host,
        cpu_threshold=monitor_config.get("cpu_threshold", 90.0),
        memory_threshold=monitor_config.get("memory_threshold", 80.0),
        gpu_threshold=monitor_config.get("gpu_threshold", 95.0),
        disk_threshold=monitor_config.get("disk_threshold", 90.0),
        ollama_timeout=monitor_config.get("ollama_timeout", 5.0),
    )
    logger.info("✓ System monitor initialized")

    # 3. Initialize performance tracker
    tracker_config = monitoring_config.get("performance_tracker", {})
    performance_tracker = PerformanceTracker(
        metrics_collector=metrics_collector,
        max_queries_tracked=tracker_config.get("max_queries_tracked", 1000),
    )
    logger.info("✓ Performance tracker initialized")

    # 4. Setup dashboard API
    init_dashboard_api(
        metrics_collector=metrics_collector,
        system_monitor=system_monitor,
        performance_tracker=performance_tracker,
    )
    app.include_router(dashboard_router)
    logger.info("✓ Dashboard API routes registered")

    # 5. Add metrics middleware
    app.add_middleware(MetricsMiddleware, performance_tracker=performance_tracker)
    logger.info("✓ Metrics middleware added")

    # 6. Start background monitoring
    bg_config = monitoring_config.get("background_tasks", {})
    background_manager = BackgroundTaskManager(
        metrics_collector=metrics_collector,
        system_monitor=system_monitor,
        performance_tracker=performance_tracker,
        metrics_interval=bg_config.get("metrics_interval", 30.0),
        health_check_interval=bg_config.get("health_check_interval", 30.0),
        cleanup_interval=bg_config.get("cleanup_interval", 3600.0),
        export_interval=bg_config.get("export_interval", 86400.0),
        export_dir=Path(bg_config.get("export_dir", "logs/metrics")),
    )
    background_manager.start()
    logger.info("✓ Background monitoring started")

    # Setup shutdown handler
    @app.on_event("shutdown")
    async def shutdown_monitoring():
        """Cleanup monitoring on shutdown."""
        logger.info("Shutting down monitoring system...")
        background_manager.stop()
        system_monitor.cleanup()
        metrics_collector.close()
        logger.info("Monitoring system shut down")

    logger.info("🎉 Monitoring system fully initialized!")

    return MonitoringComponents(
        metrics_collector=metrics_collector,
        system_monitor=system_monitor,
        performance_tracker=performance_tracker,
        background_manager=background_manager,
    )


def _get_default_monitoring_config() -> Dict[str, Any]:
    """Get default monitoring configuration."""
    return {
        "metrics_collector": {
            "retention_hours": 24,
            "max_points_in_memory": 100_000,
            "persist_to_disk": True,
            "db_path": "logs/metrics/metrics.db",
        },
        "system_monitor": {
            "cpu_threshold": 90.0,
            "memory_threshold": 80.0,
            "gpu_threshold": 95.0,
            "disk_threshold": 90.0,
            "ollama_timeout": 5.0,
        },
        "performance_tracker": {
            "max_queries_tracked": 1000,
        },
        "background_tasks": {
            "metrics_interval": 30.0,
            "health_check_interval": 30.0,
            "cleanup_interval": 3600.0,
            "export_interval": 86400.0,
            "export_dir": "logs/metrics",
        },
        "dashboard": {
            "enable_websocket_streaming": True,
            "websocket_update_interval": 1.0,
            "max_websocket_connections": 10,
        },
    }
