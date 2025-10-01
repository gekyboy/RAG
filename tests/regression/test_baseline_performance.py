"""Regression tests for performance metrics against baseline."""

import pytest
import json
import time
import subprocess
from pathlib import Path

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.regression
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestBaselinePerformance:
    """Test performance metrics against baseline."""

    @pytest.fixture(scope="class")
    def baseline_path(self, test_data_dir: Path) -> Path:
        """Path to performance baseline."""
        return test_data_dir / "baseline_performance.json"

    @pytest.fixture(scope="class")
    def perf_pipeline(self, test_config_path, sample_corpus, temp_index_dir):
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        return QueryPipeline(config)

    def test_latency_regression(
        self,
        perf_pipeline,
        benchmark_queries,
        baseline_path: Path
    ):
        """Test latency hasn't regressed."""
        # Measure current latency
        latencies = []

        for i in range(30):
            query = benchmark_queries[i % len(benchmark_queries)]
            start = time.perf_counter()
            perf_pipeline.run(query)
            latencies.append((time.perf_counter() - start) * 1000)

        latencies.sort()
        current_metrics = {
            "p50_ms": latencies[int(0.50 * len(latencies))],
            "p95_ms": latencies[int(0.95 * len(latencies))],
            "p99_ms": latencies[int(0.99 * len(latencies))],
            "avg_ms": sum(latencies) / len(latencies)
        }

        # Load or create baseline
        if baseline_path.exists():
            with open(baseline_path) as f:
                baseline = json.load(f)

            # Check for regression
            regressions = []

            for metric_name, current_value in current_metrics.items():
                baseline_value = baseline.get(metric_name, current_value)
                pct_change = ((current_value - baseline_value) / baseline_value * 100) if baseline_value > 0 else 0

                if pct_change > 20:  # 20% slower
                    regressions.append({
                        "metric": metric_name,
                        "baseline": baseline_value,
                        "current": current_value,
                        "change_pct": pct_change
                    })

            if regressions:
                print("\n=== Performance Regressions ===")
                for reg in regressions:
                    print(f"{reg['metric']}: {reg['baseline']:.2f}ms → {reg['current']:.2f}ms ({reg['change_pct']:+.1f}%)")

                assert False, f"Performance regression detected in {len(regressions)} metrics"

            print("\n=== Performance Comparison ===")
            for metric_name, current_value in current_metrics.items():
                baseline_value = baseline.get(metric_name, current_value)
                pct_change = ((current_value - baseline_value) / baseline_value * 100) if baseline_value > 0 else 0
                print(f"{metric_name}: {baseline_value:.2f}ms → {current_value:.2f}ms ({pct_change:+.1f}%)")

        else:
            # Create baseline
            with open(baseline_path, "w") as f:
                json.dump(current_metrics, f, indent=2)

            print(f"\n=== Performance Baseline Created ===")
            print(json.dumps(current_metrics, indent=2))

    def test_throughput_regression(
        self,
        perf_pipeline,
        benchmark_queries,
        baseline_path: Path
    ):
        """Test throughput hasn't regressed."""
        # Measure current throughput
        duration = 15  # seconds
        query_count = 0
        start_time = time.perf_counter()

        while (time.perf_counter() - start_time) < duration:
            query = benchmark_queries[query_count % len(benchmark_queries)]
            perf_pipeline.run(query)
            query_count += 1

        qps = query_count / duration

        current_metrics = {
            "queries_per_second": qps,
            "total_queries": query_count,
            "duration_seconds": duration
        }

        # Load baseline
        if baseline_path.exists():
            with open(baseline_path) as f:
                baseline = json.load(f)

            baseline_qps = baseline.get("queries_per_second", qps)
            pct_change = ((qps - baseline_qps) / baseline_qps * 100) if baseline_qps > 0 else 0

            print(f"\n=== Throughput Comparison ===")
            print(f"Baseline: {baseline_qps:.2f} QPS")
            print(f"Current: {qps:.2f} QPS")
            print(f"Change: {pct_change:+.1f}%")

            # Fail if >20% slower
            assert pct_change > -20, \
                f"Throughput regression: {baseline_qps:.2f} → {qps:.2f} QPS ({pct_change:+.1f}%)"

            # Update baseline if improved
            if pct_change > 10:
                baseline.update(current_metrics)
                with open(baseline_path, "w") as f:
                    json.dump(baseline, f, indent=2)

                try:
                    commit_hash = subprocess.check_output(
                        ["git", "rev-parse", "--short", "HEAD"],
                        stderr=subprocess.DEVNULL
                    ).decode().strip()
                    print(f"Throughput improved! Baseline updated at commit: {commit_hash}")
                except:
                    pass

        else:
            # Create baseline
            if baseline_path.exists():
                with open(baseline_path) as f:
                    baseline = json.load(f)
                baseline.update(current_metrics)
            else:
                baseline = current_metrics

            with open(baseline_path, "w") as f:
                json.dump(baseline, f, indent=2)
