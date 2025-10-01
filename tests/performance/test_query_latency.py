"""Performance tests for query latency (p50, p95, p99)."""

import pytest
import time
import statistics
from pathlib import Path

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline


@pytest.mark.performance
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestQueryLatency:
    """Test query latency performance."""

    @pytest.fixture(scope="class")
    def perf_pipeline(self, test_config_path, sample_corpus, temp_index_dir):
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        return QueryPipeline(config)

    def test_single_query_latency(self, perf_pipeline):
        """Test single query latency is under threshold."""
        query = "What is OAuth2?"

        start = time.perf_counter()
        result = perf_pipeline.run(query)
        latency_ms = (time.perf_counter() - start) * 1000

        assert "answer" in result
        assert latency_ms < 5000, f"Query latency {latency_ms:.2f}ms exceeds 5s"

    def test_latency_percentiles(self, perf_pipeline, benchmark_queries):
        """Test p50, p95, p99 latency metrics."""
        latencies = []

        # Run 50 queries
        for i in range(50):
            query = benchmark_queries[i % len(benchmark_queries)]

            start = time.perf_counter()
            perf_pipeline.run(query)
            latency_ms = (time.perf_counter() - start) * 1000

            latencies.append(latency_ms)

        # Calculate percentiles
        latencies.sort()
        p50 = latencies[int(0.50 * len(latencies))]
        p95 = latencies[int(0.95 * len(latencies))]
        p99 = latencies[int(0.99 * len(latencies))]

        # Assert thresholds
        assert p50 < 2000, f"P50 latency {p50:.2f}ms exceeds 2s"
        assert p95 < 5000, f"P95 latency {p95:.2f}ms exceeds 5s"
        assert p99 < 10000, f"P99 latency {p99:.2f}ms exceeds 10s"

        # Print results
        print(f"\n=== Query Latency Metrics ===")
        print(f"P50: {p50:.2f}ms")
        print(f"P95: {p95:.2f}ms")
        print(f"P99: {p99:.2f}ms")
        print(f"Avg: {statistics.mean(latencies):.2f}ms")
        print(f"Max: {max(latencies):.2f}ms")

    def test_latency_consistency(self, perf_pipeline):
        """Test latency consistency (low variance)."""
        query = "What is OAuth2?"
        latencies = []

        # Run same query 10 times
        for _ in range(10):
            start = time.perf_counter()
            perf_pipeline.run(query)
            latency_ms = (time.perf_counter() - start) * 1000
            latencies.append(latency_ms)

        # Calculate variance
        mean_latency = statistics.mean(latencies)
        stdev_latency = statistics.stdev(latencies)
        cv = (stdev_latency / mean_latency) * 100  # Coefficient of variation

        # Assert consistency
        assert cv < 50, f"Latency CV {cv:.1f}% too high (inconsistent performance)"

        print(f"\n=== Latency Consistency ===")
        print(f"Mean: {mean_latency:.2f}ms")
        print(f"StDev: {stdev_latency:.2f}ms")
        print(f"CV: {cv:.1f}%")

    def test_cold_start_vs_warm_latency(self, perf_pipeline):
        """Test cold start vs warm cache latency."""
        query = "System initialization"

        # Cold start (first query)
        start = time.perf_counter()
        perf_pipeline.run(query)
        cold_latency = (time.perf_counter() - start) * 1000

        # Warm queries
        warm_latencies = []
        for _ in range(5):
            start = time.perf_counter()
            perf_pipeline.run(query)
            warm_latencies.append((time.perf_counter() - start) * 1000)

        avg_warm = statistics.mean(warm_latencies)

        # Warm should be faster or similar
        print(f"\n=== Cold vs Warm Start ===")
        print(f"Cold: {cold_latency:.2f}ms")
        print(f"Warm: {avg_warm:.2f}ms")
