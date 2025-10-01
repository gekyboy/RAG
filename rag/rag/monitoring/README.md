# RAG Monitoring System

Real-time metrics and monitoring dashboard for the RAG backend system.

## Overview

The monitoring system provides comprehensive tracking and visualization of:

- **System Metrics**: CPU, RAM, GPU, disk I/O
- **RAG Performance**: Request rate, latency (p50/p95/p99), error rate
- **Retrieval Metrics**: Retrieval time, cache hit rate, top_k distribution
- **Generation Metrics**: TTFT, tokens/sec, prompt/completion tokens
- **Quality Metrics**: RAGAS scores, citation accuracy

All metrics are stored in time-series format with configurable retention and can be queried via REST API or streamed via WebSocket.

## Quick Start

### 1. Basic Setup

```python
from fastapi import FastAPI
from rag.monitoring import setup_monitoring
from rag.core.config import load_config

# Create FastAPI app
app = FastAPI()

# Load configuration
config = load_config("configs/evaluation.yaml")

# Setup monitoring (one-liner!)
monitoring = setup_monitoring(app, config)

# That's it! Monitoring is now active.
```

### 2. Access Dashboard

Once monitoring is setup, the following endpoints are available:

- **REST API**: `http://localhost:8000/api/dashboard/*`
- **WebSocket**: `ws://localhost:8000/api/dashboard/ws`
- **API Docs**: `http://localhost:8000/docs`

## API Endpoints

### GET `/api/dashboard/metrics`

Get current system metrics with aggregations.

**Query Parameters:**
- `metric_type` (optional): Filter by type (system, rag, retrieval, generation, quality)
- `last_minutes` (default: 5): Time window in minutes

**Response:**
```json
{
  "timestamp": 1696176000.0,
  "time_window_minutes": 5,
  "metrics": {
    "system": {
      "cpu": {
        "count": 150,
        "avg": 45.2,
        "min": 30.0,
        "max": 80.0,
        "p50": 45.0,
        "p95": 75.0,
        "p99": 78.0
      },
      "memory": {...},
      "gpu": {...}
    },
    "rag": {
      "latency": {...},
      "request_rate": 12.5,
      "error_rate": 2.3
    },
    "retrieval": {
      "retrieval_time": {...},
      "cache_hit_rate": 65.0,
      "num_contexts": {...}
    },
    "generation": {
      "generation_time": {...},
      "ttft": {...},
      "tokens_per_sec": {...}
    },
    "quality": {
      "ragas_score": {...},
      "citation_accuracy": {...}
    }
  }
}
```

### GET `/api/dashboard/performance`

Get detailed performance statistics.

**Query Parameters:**
- `last_minutes` (default: 5): Time window
- `endpoint` (optional): Filter by specific endpoint

**Response:**
```json
{
  "timestamp": 1696176000.0,
  "time_window_minutes": 5,
  "overall": {
    "total_requests": 125,
    "successful_requests": 120,
    "failed_requests": 5,
    "error_rate": 4.0,
    "requests_per_minute": 25.0,
    "requests_per_hour": 1500.0
  },
  "latency": {
    "avg_ms": 450.2,
    "p50_ms": 420.0,
    "p95_ms": 850.0,
    "p99_ms": 1200.0,
    "min_ms": 200.0,
    "max_ms": 1500.0
  },
  "rag_breakdown": {
    "avg_retrieval_ms": 150.0,
    "avg_generation_ms": 800.0,
    "cache_hit_rate": 65.0
  },
  "generation": {
    "avg_ttft_ms": 50.0,
    "avg_tokens_per_sec": 25.5
  },
  "errors": {
    "top_errors": [
      {"error": "Timeout", "count": 3},
      {"error": "Invalid input", "count": 2}
    ]
  },
  "slowest_queries": [
    {
      "query_id": "abc-123",
      "endpoint": "/api/query",
      "duration_ms": 1500.0,
      "retrieval_ms": 200.0,
      "generation_ms": 1200.0
    }
  ],
  "endpoints": {
    "/api/query": {
      "total": 100,
      "successful": 95,
      "failed": 5,
      "avg_latency_ms": 450.0
    },
    "/api/health": {
      "total": 25,
      "successful": 25,
      "failed": 0,
      "avg_latency_ms": 5.0
    }
  },
  "tracker": {
    "active_queries": 2,
    "completed_queries": 125,
    "total_errors": 5,
    "unique_error_types": 2
  }
}
```

### GET `/api/dashboard/health`

Get comprehensive health status.

**Response:**
```json
{
  "timestamp": 1696176000.0,
  "overall_status": "healthy",
  "components": {
    "cpu": {
      "status": "healthy",
      "current_percent": 45.2,
      "threshold": 90.0
    },
    "memory": {
      "status": "warning",
      "current_percent": 82.5,
      "used_gb": 13.2,
      "total_gb": 16.0,
      "threshold": 80.0
    },
    "disk": {
      "status": "healthy",
      "usage_percent": 45.0,
      "io_read_mb_per_sec": 12.5,
      "io_write_mb_per_sec": 8.3,
      "threshold": 90.0
    },
    "gpu": {
      "status": "healthy",
      "available": true,
      "utilization_percent": 65.0,
      "memory_used_gb": 8.5,
      "memory_total_gb": 12.0,
      "temperature": 72.0,
      "threshold": 95.0
    },
    "ollama": {
      "status": "healthy",
      "is_healthy": true,
      "response_time_ms": 45.2,
      "error": null,
      "models_available": ["bge-m3:latest", "llama3:8b"]
    }
  },
  "alerts": [
    "Memory usage high: 82.5%"
  ],
  "system_info": {
    "cpu": {
      "physical_cores": 8,
      "logical_cores": 16,
      "frequency_mhz": 3600.0
    },
    "memory": {
      "total_gb": 16.0
    },
    "disk": {
      "total_gb": 512.0
    },
    "gpu": {
      "name": "NVIDIA RTX 3080",
      "memory_total_gb": 12.0
    }
  },
  "background_tasks": {
    "running": true,
    "active_threads": 4,
    "total_threads": 4,
    "thread_details": [
      {"name": "MetricsCollector", "alive": true},
      {"name": "HealthChecker", "alive": true},
      {"name": "MetricsCleanup", "alive": true},
      {"name": "MetricsExport", "alive": true}
    ]
  }
}
```

### GET `/api/dashboard/analytics`

Get query analytics and insights.

**Query Parameters:**
- `limit` (default: 10): Number of queries to return

**Response:**
```json
{
  "timestamp": 1696176000.0,
  "slowest_queries": [
    {
      "query_id": "abc-123",
      "endpoint": "/api/query",
      "duration_ms": 1500.0,
      "retrieval_ms": 200.0,
      "generation_ms": 1200.0,
      "num_contexts": 5,
      "status": "success",
      "timestamp": 1696175900.0
    }
  ],
  "failed_queries": [
    {
      "query_id": "def-456",
      "endpoint": "/api/query",
      "error": "Timeout waiting for Ollama",
      "duration_ms": 30000.0,
      "timestamp": 1696175800.0
    }
  ],
  "endpoints": {
    "/api/query": {
      "total": 100,
      "successful": 95,
      "failed": 5,
      "avg_latency_ms": 450.0
    }
  }
}
```

### WebSocket `/api/dashboard/ws`

Real-time metric streaming (updates every 1 second).

**Example Client (JavaScript):**
```javascript
const ws = new WebSocket("ws://localhost:8000/api/dashboard/ws");

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log("Real-time metrics:", data);

  // Update dashboard UI
  updateCPUChart(data.system.cpu_percent);
  updateMemoryChart(data.system.memory_percent);
  updateLatencyChart(data.performance.avg_latency_ms);
};

ws.onerror = (error) => {
  console.error("WebSocket error:", error);
};

ws.onclose = () => {
  console.log("WebSocket closed");
};
```

**Streamed Data Format:**
```json
{
  "timestamp": 1696176000.0,
  "system": {
    "cpu_percent": 45.2,
    "memory_percent": 62.5,
    "memory_used_gb": 10.0,
    "disk_io_read_mb": 15.3,
    "disk_io_write_mb": 8.7,
    "gpu_utilization": 65.0,
    "gpu_memory_used_gb": 8.5,
    "gpu_temperature": 72.0
  },
  "performance": {
    "total_requests": 5,
    "error_rate": 0.0,
    "avg_latency_ms": 420.0,
    "p95_latency_ms": 850.0,
    "requests_per_minute": 60.0
  },
  "health": {
    "status": "healthy",
    "alerts": []
  }
}
```

## Architecture

### Components

1. **MetricsCollector**: Time-series storage with SQLite persistence
2. **SystemMonitor**: Real-time system resource monitoring
3. **PerformanceTracker**: Query performance tracking and analytics
4. **BackgroundTaskManager**: Background monitoring tasks
5. **Dashboard API**: REST and WebSocket endpoints
6. **MetricsMiddleware**: Automatic request tracking

### Data Flow

```
HTTP Request
    ↓
MetricsMiddleware (start tracking)
    ↓
Application Logic
    ↓
MetricsMiddleware (end tracking)
    ↓
PerformanceTracker (record metrics)
    ↓
MetricsCollector (store metrics)
    ↓
Dashboard API (query metrics)
    ↓
WebSocket/REST (serve to client)
```

### Background Tasks

Running continuously in separate threads:

- **MetricsCollector** (every 30s): Collect system metrics
- **HealthChecker** (every 30s): Check system health
- **MetricsCleanup** (hourly): Remove old metrics
- **MetricsExport** (daily): Export metrics to JSON files

## Configuration

Edit `configs/evaluation.yaml`:

```yaml
monitoring:
  # Metrics collector
  metrics_collector:
    retention_hours: 24
    max_points_in_memory: 100000
    persist_to_disk: true
    db_path: logs/metrics/metrics.db

  # System monitor
  system_monitor:
    cpu_threshold: 90.0
    memory_threshold: 80.0
    gpu_threshold: 95.0
    disk_threshold: 90.0
    ollama_timeout: 5.0

  # Performance tracker
  performance_tracker:
    max_queries_tracked: 1000

  # Background tasks
  background_tasks:
    metrics_interval: 30.0
    health_check_interval: 30.0
    cleanup_interval: 3600.0
    export_interval: 86400.0
    export_dir: logs/metrics

  # Dashboard
  dashboard:
    enable_websocket_streaming: true
    websocket_update_interval: 1.0
    max_websocket_connections: 10
```

## Manual Usage

### Recording Custom Metrics

```python
from rag.monitoring import MetricsCollector

collector = MetricsCollector(retention_hours=24)

# Record system metric
collector.record_system_metric("cpu_percent", 45.2)

# Record RAG metric
collector.record_rag_metric("query_latency_ms", 450.0, tags={"endpoint": "/api/query"})

# Query metrics
metrics = collector.get_metrics(
    metric_type="rag",
    last_minutes=5
)

# Aggregate metrics
stats = collector.aggregate_metrics(
    metric_type="system",
    metric_name="cpu_percent",
    last_minutes=5
)
print(f"Avg CPU: {stats['avg']:.1f}%")
print(f"P95 CPU: {stats['p95']:.1f}%")
```

### System Monitoring

```python
from rag.monitoring import SystemMonitor, MetricsCollector

collector = MetricsCollector(retention_hours=24)
monitor = SystemMonitor(collector)

# Collect current metrics
metrics = monitor.collect_system_metrics()
print(f"CPU: {metrics.cpu_percent}%")
print(f"RAM: {metrics.memory_percent}%")
print(f"GPU: {metrics.gpu_utilization}%")

# Check health
health = monitor.check_health()
print(f"Status: {health.status}")
for alert in health.alerts:
    print(f"⚠️ {alert}")

# Check Ollama
ollama = monitor.check_ollama_health()
if ollama.is_healthy:
    print(f"Ollama healthy: {ollama.response_time_ms}ms")
    print(f"Models: {ollama.models_available}")
```

### Performance Tracking

```python
from rag.monitoring import PerformanceTracker, MetricsCollector

collector = MetricsCollector(retention_hours=24)
tracker = PerformanceTracker(collector)

# Start tracking query
query_id = tracker.start_query("unique-id", "/api/query")

# Record retrieval
tracker.record_retrieval(
    query_id,
    retrieval_time_ms=150.0,
    num_contexts=5,
    cache_hit=True
)

# Record generation
tracker.record_generation(
    query_id,
    generation_time_ms=800.0,
    ttft_ms=50.0,
    tokens_per_sec=25.0
)

# End tracking
tracker.end_query(query_id, status="success")

# Get stats
stats = tracker.get_performance_stats(last_minutes=5)
print(f"Total requests: {stats.total_requests}")
print(f"Avg latency: {stats.avg_latency_ms:.1f}ms")
print(f"P95 latency: {stats.p95_latency_ms:.1f}ms")
print(f"Error rate: {stats.error_rate:.1f}%")
```

## Testing

Run unit tests:

```bash
# All monitoring tests
pytest tests/unit/test_monitoring/ -v

# Specific module
pytest tests/unit/test_monitoring/test_metrics_collector.py -v
pytest tests/unit/test_monitoring/test_performance_tracker.py -v

# With coverage
pytest tests/unit/test_monitoring/ --cov=rag.monitoring --cov-report=html
```

## Dependencies

Required packages (added to `requirements.txt`):

```
psutil>=5.9.0       # System metrics (CPU, RAM, disk)
pynvml>=11.5.0      # GPU monitoring (optional)
```

Install monitoring dependencies:

```bash
pip install psutil pynvml
```

**Note**: `pynvml` is optional. If not available, GPU monitoring will be gracefully disabled.

## Troubleshooting

### GPU Monitoring Not Working

If GPU metrics show `null`:

1. Install `pynvml`: `pip install pynvml`
2. Ensure NVIDIA drivers are installed
3. Check GPU is accessible: `nvidia-smi`

### High Memory Usage

If metrics collector uses too much memory:

1. Reduce `max_points_in_memory` in config
2. Decrease `retention_hours`
3. Enable `persist_to_disk` to offload to SQLite

### WebSocket Connection Errors

If WebSocket connections fail:

1. Check firewall allows WebSocket connections
2. Verify CORS settings in middleware
3. Check `max_websocket_connections` limit

### Background Tasks Not Running

If background tasks don't start:

1. Check logs for startup errors
2. Verify monitoring was initialized: `setup_monitoring(app, config)`
3. Check thread status: `GET /api/dashboard/health` → `background_tasks`

## Performance Impact

The monitoring system is designed to be lightweight:

- **CPU Overhead**: < 1% (background tasks)
- **Memory Usage**: ~50MB (100k metrics in memory)
- **Disk I/O**: Minimal (only on persistence/export)
- **Request Latency**: < 1ms (middleware overhead)

## License

MIT License - Part of the RAG System project.
