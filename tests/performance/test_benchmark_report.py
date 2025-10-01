"""Generate comprehensive performance benchmark report."""

import pytest
import json
import time
from pathlib import Path
from datetime import datetime

@pytest.mark.performance
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestBenchmarkReport:
    """Generate performance benchmark report."""

    def test_generate_performance_report(
        self,
        throughput_pipeline,
        benchmark_queries,
        test_data_dir
    ):
        """Generate comprehensive performance report."""
        report = {
            "timestamp": datetime.now().isoformat(),
            "metrics": {}
        }

        # Latency metrics
        latencies = []
        for i in range(30):
            query = benchmark_queries[i % len(benchmark_queries)]
            start = time.perf_counter()
            throughput_pipeline.run(query)
            latencies.append((time.perf_counter() - start) * 1000)

        latencies.sort()
        report["metrics"]["latency"] = {
            "p50_ms": latencies[int(0.50 * len(latencies))],
            "p95_ms": latencies[int(0.95 * len(latencies))],
            "p99_ms": latencies[int(0.99 * len(latencies))],
            "avg_ms": sum(latencies) / len(latencies),
            "min_ms": min(latencies),
            "max_ms": max(latencies)
        }

        # Throughput
        start_time = time.perf_counter()
        query_count = 0
        duration = 10  # 10 seconds

        while (time.perf_counter() - start_time) < duration:
            query = benchmark_queries[query_count % len(benchmark_queries)]
            throughput_pipeline.run(query)
            query_count += 1

        qps = query_count / duration
        report["metrics"]["throughput"] = {
            "queries_per_second": qps,
            "total_queries": query_count,
            "duration_seconds": duration
        }

        # Save report
        report_path = test_data_dir / "performance_report.json"
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)

        print(f"\n=== Performance Report ===")
        print(json.dumps(report, indent=2))

        assert report_path.exists()
        assert report["metrics"]["throughput"]["queries_per_second"] > 0
