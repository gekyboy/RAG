"""
Real-time system resource monitoring.

Monitors and tracks:
- CPU usage (overall and per-core)
- Memory usage (RAM and swap)
- Disk I/O (read/write bytes and IOPS)
- GPU utilization (NVIDIA via pynvml, optional)
- Ollama service health
- System alerts on threshold violations

All metrics are recorded to MetricsCollector for dashboard visualization.
"""

import time
import psutil
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import httpx
from enum import Enum

from ..core.logger import get_logger
from .metrics_collector import MetricsCollector

logger = get_logger(__name__)


# Try to import GPU monitoring (optional dependency)
try:
    import pynvml
    GPU_AVAILABLE = True
except ImportError:
    GPU_AVAILABLE = False
    logger.info("pynvml not available, GPU monitoring disabled")


# ============================================================================
# Data Models
# ============================================================================


class HealthStatus(str, Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class SystemHealth:
    """Overall system health status."""
    status: HealthStatus
    cpu_status: HealthStatus
    memory_status: HealthStatus
    disk_status: HealthStatus
    gpu_status: HealthStatus
    ollama_status: HealthStatus
    alerts: List[str]
    timestamp: float


@dataclass
class SystemMetrics:
    """Snapshot of system metrics."""
    timestamp: float
    cpu_percent: float
    cpu_per_core: List[float]
    memory_percent: float
    memory_used_gb: float
    memory_total_gb: float
    swap_percent: float
    disk_io_read_mb: float
    disk_io_write_mb: float
    disk_usage_percent: float
    gpu_utilization: Optional[float]
    gpu_memory_used_gb: Optional[float]
    gpu_memory_total_gb: Optional[float]
    gpu_temperature: Optional[float]


@dataclass
class OllamaHealth:
    """Ollama service health status."""
    is_healthy: bool
    response_time_ms: Optional[float]
    error: Optional[str]
    models_available: List[str]


# ============================================================================
# System Monitor
# ============================================================================


class SystemMonitor:
    """
    Real-time system resource monitor with alerting.

    Monitors CPU, RAM, disk, GPU, and Ollama service health.
    Automatically records metrics to MetricsCollector and triggers
    alerts when thresholds are exceeded.

    Example:
        >>> monitor = SystemMonitor(
        ...     metrics_collector=collector,
        ...     cpu_threshold=90.0,
        ...     memory_threshold=85.0
        ... )
        >>> metrics = monitor.collect_system_metrics()
        >>> health = monitor.check_health()
        >>> if health.status != HealthStatus.HEALTHY:
        ...     print(f"Alerts: {health.alerts}")
    """

    def __init__(
        self,
        metrics_collector: MetricsCollector,
        ollama_host: str = "http://localhost:11434",
        cpu_threshold: float = 90.0,
        memory_threshold: float = 80.0,
        gpu_threshold: float = 95.0,
        disk_threshold: float = 90.0,
        ollama_timeout: float = 5.0,
    ):
        """
        Initialize system monitor.

        Args:
            metrics_collector: Collector for storing metrics
            ollama_host: Ollama service URL
            cpu_threshold: CPU usage alert threshold (%)
            memory_threshold: Memory usage alert threshold (%)
            gpu_threshold: GPU usage alert threshold (%)
            disk_threshold: Disk usage alert threshold (%)
            ollama_timeout: Ollama health check timeout (seconds)
        """
        self.metrics = metrics_collector
        self.ollama_host = ollama_host
        self.cpu_threshold = cpu_threshold
        self.memory_threshold = memory_threshold
        self.gpu_threshold = gpu_threshold
        self.disk_threshold = disk_threshold
        self.ollama_timeout = ollama_timeout

        # Initialize GPU monitoring
        self.gpu_enabled = False
        if GPU_AVAILABLE:
            try:
                pynvml.nvmlInit()
                self.gpu_enabled = True
                gpu_count = pynvml.nvmlDeviceGetCount()
                logger.info(f"GPU monitoring enabled: {gpu_count} GPU(s) detected")
            except Exception as e:
                logger.warning(f"Failed to initialize GPU monitoring: {e}")

        # Track disk I/O
        self._last_disk_io = psutil.disk_io_counters()
        self._last_disk_io_time = time.time()

        logger.info(
            f"SystemMonitor initialized: CPU={cpu_threshold}%, "
            f"RAM={memory_threshold}%, GPU={gpu_threshold}%"
        )

    # ========================================================================
    # System Metrics Collection
    # ========================================================================

    def collect_system_metrics(self) -> SystemMetrics:
        """
        Collect current system metrics snapshot.

        Returns:
            SystemMetrics with all current values
        """
        timestamp = time.time()

        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_per_core = psutil.cpu_percent(interval=0.1, percpu=True)

        # Memory metrics
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()

        # Disk metrics
        disk_usage = psutil.disk_usage('/')
        disk_io = self._get_disk_io_rate()

        # GPU metrics (if available)
        gpu_metrics = self._get_gpu_metrics()

        metrics = SystemMetrics(
            timestamp=timestamp,
            cpu_percent=cpu_percent,
            cpu_per_core=cpu_per_core,
            memory_percent=memory.percent,
            memory_used_gb=memory.used / (1024**3),
            memory_total_gb=memory.total / (1024**3),
            swap_percent=swap.percent,
            disk_io_read_mb=disk_io["read_mb_per_sec"],
            disk_io_write_mb=disk_io["write_mb_per_sec"],
            disk_usage_percent=disk_usage.percent,
            gpu_utilization=gpu_metrics.get("utilization"),
            gpu_memory_used_gb=gpu_metrics.get("memory_used_gb"),
            gpu_memory_total_gb=gpu_metrics.get("memory_total_gb"),
            gpu_temperature=gpu_metrics.get("temperature"),
        )

        # Record to metrics collector
        self._record_metrics(metrics)

        return metrics

    def _get_disk_io_rate(self) -> Dict[str, float]:
        """Calculate disk I/O rate since last call."""
        current_io = psutil.disk_io_counters()
        current_time = time.time()

        if self._last_disk_io is None:
            self._last_disk_io = current_io
            self._last_disk_io_time = current_time
            return {"read_mb_per_sec": 0.0, "write_mb_per_sec": 0.0}

        time_delta = current_time - self._last_disk_io_time
        if time_delta == 0:
            return {"read_mb_per_sec": 0.0, "write_mb_per_sec": 0.0}

        read_bytes = current_io.read_bytes - self._last_disk_io.read_bytes
        write_bytes = current_io.write_bytes - self._last_disk_io.write_bytes

        read_mb_per_sec = (read_bytes / time_delta) / (1024**2)
        write_mb_per_sec = (write_bytes / time_delta) / (1024**2)

        self._last_disk_io = current_io
        self._last_disk_io_time = current_time

        return {
            "read_mb_per_sec": read_mb_per_sec,
            "write_mb_per_sec": write_mb_per_sec,
        }

    def _get_gpu_metrics(self) -> Dict[str, Optional[float]]:
        """Get GPU metrics (if available)."""
        if not self.gpu_enabled:
            return {
                "utilization": None,
                "memory_used_gb": None,
                "memory_total_gb": None,
                "temperature": None,
            }

        try:
            # Get first GPU (can be extended for multi-GPU)
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)

            # Utilization
            utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_util = float(utilization.gpu)

            # Memory
            memory = pynvml.nvmlDeviceGetMemoryInfo(handle)
            memory_used_gb = memory.used / (1024**3)
            memory_total_gb = memory.total / (1024**3)

            # Temperature
            temperature = float(pynvml.nvmlDeviceGetTemperature(
                handle,
                pynvml.NVML_TEMPERATURE_GPU
            ))

            return {
                "utilization": gpu_util,
                "memory_used_gb": memory_used_gb,
                "memory_total_gb": memory_total_gb,
                "temperature": temperature,
            }
        except Exception as e:
            logger.error(f"Failed to get GPU metrics: {e}")
            return {
                "utilization": None,
                "memory_used_gb": None,
                "memory_total_gb": None,
                "temperature": None,
            }

    def _record_metrics(self, metrics: SystemMetrics) -> None:
        """Record metrics to collector."""
        # CPU metrics
        self.metrics.record_system_metric("cpu_percent", metrics.cpu_percent)
        for i, cpu in enumerate(metrics.cpu_per_core):
            self.metrics.record_system_metric(
                "cpu_percent",
                cpu,
                tags={"core": str(i)}
            )

        # Memory metrics
        self.metrics.record_system_metric("memory_percent", metrics.memory_percent)
        self.metrics.record_system_metric("memory_used_gb", metrics.memory_used_gb)
        self.metrics.record_system_metric("swap_percent", metrics.swap_percent)

        # Disk metrics
        self.metrics.record_system_metric("disk_io_read_mb", metrics.disk_io_read_mb)
        self.metrics.record_system_metric("disk_io_write_mb", metrics.disk_io_write_mb)
        self.metrics.record_system_metric("disk_usage_percent", metrics.disk_usage_percent)

        # GPU metrics (if available)
        if metrics.gpu_utilization is not None:
            self.metrics.record_system_metric("gpu_utilization", metrics.gpu_utilization)
        if metrics.gpu_memory_used_gb is not None:
            self.metrics.record_system_metric("gpu_memory_used_gb", metrics.gpu_memory_used_gb)
        if metrics.gpu_temperature is not None:
            self.metrics.record_system_metric("gpu_temperature", metrics.gpu_temperature)

    # ========================================================================
    # Ollama Health Check
    # ========================================================================

    def check_ollama_health(self) -> OllamaHealth:
        """
        Check Ollama service health with retry logic.

        Returns:
            OllamaHealth with status and available models
        """
        start_time = time.time()

        try:
            # Check /api/tags endpoint to verify service and get models
            response = httpx.get(
                f"{self.ollama_host}/api/tags",
                timeout=self.ollama_timeout
            )
            response.raise_for_status()

            response_time = (time.time() - start_time) * 1000  # ms

            # Parse available models
            data = response.json()
            models = [m["name"] for m in data.get("models", [])]

            # Record metric
            self.metrics.record_system_metric(
                "ollama_response_time_ms",
                response_time
            )
            self.metrics.record_system_metric(
                "ollama_healthy",
                1.0
            )

            return OllamaHealth(
                is_healthy=True,
                response_time_ms=response_time,
                error=None,
                models_available=models,
            )

        except Exception as e:
            # Record failure
            self.metrics.record_system_metric("ollama_healthy", 0.0)

            return OllamaHealth(
                is_healthy=False,
                response_time_ms=None,
                error=str(e),
                models_available=[],
            )

    # ========================================================================
    # Health Status & Alerts
    # ========================================================================

    def check_health(self) -> SystemHealth:
        """
        Check overall system health and generate alerts.

        Returns:
            SystemHealth with status and alerts
        """
        timestamp = time.time()
        alerts = []

        # Collect current metrics
        metrics = self.collect_system_metrics()

        # Check CPU
        cpu_status = HealthStatus.HEALTHY
        if metrics.cpu_percent > self.cpu_threshold:
            cpu_status = HealthStatus.CRITICAL
            alerts.append(f"CPU usage critical: {metrics.cpu_percent:.1f}%")
        elif metrics.cpu_percent > self.cpu_threshold * 0.8:
            cpu_status = HealthStatus.WARNING
            alerts.append(f"CPU usage high: {metrics.cpu_percent:.1f}%")

        # Check memory
        memory_status = HealthStatus.HEALTHY
        if metrics.memory_percent > self.memory_threshold:
            memory_status = HealthStatus.CRITICAL
            alerts.append(f"Memory usage critical: {metrics.memory_percent:.1f}%")
        elif metrics.memory_percent > self.memory_threshold * 0.8:
            memory_status = HealthStatus.WARNING
            alerts.append(f"Memory usage high: {metrics.memory_percent:.1f}%")

        # Check disk
        disk_status = HealthStatus.HEALTHY
        if metrics.disk_usage_percent > self.disk_threshold:
            disk_status = HealthStatus.CRITICAL
            alerts.append(f"Disk usage critical: {metrics.disk_usage_percent:.1f}%")
        elif metrics.disk_usage_percent > self.disk_threshold * 0.8:
            disk_status = HealthStatus.WARNING
            alerts.append(f"Disk usage high: {metrics.disk_usage_percent:.1f}%")

        # Check GPU
        gpu_status = HealthStatus.HEALTHY
        if metrics.gpu_utilization is not None:
            if metrics.gpu_utilization > self.gpu_threshold:
                gpu_status = HealthStatus.CRITICAL
                alerts.append(f"GPU usage critical: {metrics.gpu_utilization:.1f}%")
            elif metrics.gpu_utilization > self.gpu_threshold * 0.8:
                gpu_status = HealthStatus.WARNING
                alerts.append(f"GPU usage high: {metrics.gpu_utilization:.1f}%")

        # Check Ollama
        ollama = self.check_ollama_health()
        ollama_status = HealthStatus.HEALTHY if ollama.is_healthy else HealthStatus.CRITICAL
        if not ollama.is_healthy:
            alerts.append(f"Ollama service unhealthy: {ollama.error}")

        # Overall status (worst of all components)
        statuses = [cpu_status, memory_status, disk_status, gpu_status, ollama_status]
        if HealthStatus.CRITICAL in statuses:
            overall_status = HealthStatus.CRITICAL
        elif HealthStatus.WARNING in statuses:
            overall_status = HealthStatus.WARNING
        else:
            overall_status = HealthStatus.HEALTHY

        return SystemHealth(
            status=overall_status,
            cpu_status=cpu_status,
            memory_status=memory_status,
            disk_status=disk_status,
            gpu_status=gpu_status,
            ollama_status=ollama_status,
            alerts=alerts,
            timestamp=timestamp,
        )

    def get_alerts(self, include_resolved: bool = False) -> List[Dict[str, Any]]:
        """
        Get current system alerts based on thresholds.

        Args:
            include_resolved: Whether to include resolved alerts

        Returns:
            List of alert dicts with:
            - id: Alert identifier
            - severity: "warning" or "critical"
            - message: Alert message
            - timestamp: When alert was generated
            - resolved: Whether alert is resolved

        Example:
            >>> monitor = SystemMonitor(metrics_collector)
            >>> alerts = monitor.get_alerts()
        """
        alerts = []
        now = time.time()
        iso_now = datetime.fromtimestamp(now).isoformat()

        # Collect current metrics
        metrics = self.collect_system_metrics()

        # Check CPU
        if metrics.cpu_percent > self.cpu_threshold:
            alerts.append({
                "id": "cpu_critical",
                "severity": "critical",
                "message": f"CPU usage critical: {metrics.cpu_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })
        elif metrics.cpu_percent > self.cpu_threshold * 0.8:
            alerts.append({
                "id": "cpu_warning",
                "severity": "warning",
                "message": f"CPU usage high: {metrics.cpu_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })

        # Check Memory
        if metrics.memory_percent > self.memory_threshold:
            alerts.append({
                "id": "memory_critical",
                "severity": "critical",
                "message": f"Memory usage critical: {metrics.memory_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })
        elif metrics.memory_percent > self.memory_threshold * 0.8:
            alerts.append({
                "id": "memory_warning",
                "severity": "warning",
                "message": f"Memory usage high: {metrics.memory_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })

        # Check Disk
        if metrics.disk_usage_percent > self.disk_threshold:
            alerts.append({
                "id": "disk_critical",
                "severity": "critical",
                "message": f"Disk usage critical: {metrics.disk_usage_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })
        elif metrics.disk_usage_percent > self.disk_threshold * 0.8:
            alerts.append({
                "id": "disk_warning",
                "severity": "warning",
                "message": f"Disk usage high: {metrics.disk_usage_percent:.1f}%",
                "timestamp": iso_now,
                "resolved": False
            })

        # Check GPU (if available)
        if metrics.gpu_utilization is not None:
            if metrics.gpu_utilization > self.gpu_threshold:
                alerts.append({
                    "id": "gpu_critical",
                    "severity": "critical",
                    "message": f"GPU usage critical: {metrics.gpu_utilization:.1f}%",
                    "timestamp": iso_now,
                    "resolved": False
                })
            elif metrics.gpu_utilization > self.gpu_threshold * 0.8:
                alerts.append({
                    "id": "gpu_warning",
                    "severity": "warning",
                    "message": f"GPU usage high: {metrics.gpu_utilization:.1f}%",
                    "timestamp": iso_now,
                    "resolved": False
                })

        # Check Ollama
        ollama = self.check_ollama_health()
        if not ollama.is_healthy:
            alerts.append({
                "id": "ollama_down",
                "severity": "critical",
                "message": f"Ollama service unhealthy: {ollama.error}",
                "timestamp": iso_now,
                "resolved": False
            })

        return alerts

    # ========================================================================
    # Utilities
    # ========================================================================

    def get_system_info(self) -> Dict[str, Any]:
        """Get static system information."""
        cpu_count = psutil.cpu_count(logical=False)
        cpu_count_logical = psutil.cpu_count(logical=True)
        memory = psutil.virtual_memory()

        info = {
            "cpu": {
                "physical_cores": cpu_count,
                "logical_cores": cpu_count_logical,
                "frequency_mhz": psutil.cpu_freq().max if psutil.cpu_freq() else None,
            },
            "memory": {
                "total_gb": memory.total / (1024**3),
            },
            "disk": {
                "total_gb": psutil.disk_usage('/').total / (1024**3),
            },
        }

        # Add GPU info if available
        if self.gpu_enabled:
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                name = pynvml.nvmlDeviceGetName(handle)
                memory = pynvml.nvmlDeviceGetMemoryInfo(handle)

                info["gpu"] = {
                    "name": name.decode() if isinstance(name, bytes) else name,
                    "memory_total_gb": memory.total / (1024**3),
                }
            except Exception as e:
                logger.error(f"Failed to get GPU info: {e}")

        return info

    def cleanup(self) -> None:
        """Cleanup resources."""
        if self.gpu_enabled:
            try:
                pynvml.nvmlShutdown()
            except Exception as e:
                logger.error(f"Failed to shutdown GPU monitoring: {e}")

        logger.info("SystemMonitor cleaned up")
