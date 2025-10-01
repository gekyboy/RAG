"""
Real-time metrics and monitoring system for RAG backend.

This package provides comprehensive monitoring capabilities:
- System metrics (CPU, GPU, RAM, disk I/O)
- RAG performance metrics (latency, throughput, errors)
- Quality metrics (RAGAS scores, citation accuracy)
- Background monitoring tasks
- Dashboard API endpoints with WebSocket streaming

All metrics follow time-series storage pattern with configurable retention.

Quick Start:
    >>> from fastapi import FastAPI
    >>> from rag.monitoring import setup_monitoring
    >>> from rag.core.config import load_config
    >>>
    >>> app = FastAPI()
    >>> config = load_config("configs/evaluation.yaml")
    >>> monitoring = setup_monitoring(app, config)
    >>> # Monitoring is now active with dashboard at /api/dashboard/*
"""

from .metrics_collector import MetricsCollector
from .system_monitor import SystemMonitor
from .performance_tracker import PerformanceTracker
from .background_tasks import (
    BackgroundTaskManager,
    start_background_monitoring,
    stop_background_monitoring,
)
from .integration import setup_monitoring, MonitoringComponents
from .middleware import MetricsMiddleware

__all__ = [
    # Core components
    "MetricsCollector",
    "SystemMonitor",
    "PerformanceTracker",
    "BackgroundTaskManager",
    # Integration
    "setup_monitoring",
    "MonitoringComponents",
    "MetricsMiddleware",
    # Background tasks
    "start_background_monitoring",
    "stop_background_monitoring",
]
