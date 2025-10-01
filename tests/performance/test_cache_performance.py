"""Cache performance tests."""

import pytest
import time

@pytest.mark.performance
@pytest.mark.requires_ollama
class TestCachePerformance:
    """Test cache hit rate and performance."""

    def test_cache_hit_rate(self, throughput_pipeline):
        """Test cache improves performance for repeated queries."""
        query = "What is OAuth2?"

        # First query (cache miss)
        start = time.perf_counter()
        throughput_pipeline.run(query)
        first_latency = (time.perf_counter() - start) * 1000

        # Repeated queries (potential cache hits)
        cached_latencies = []
        for _ in range(5):
            start = time.perf_counter()
            throughput_pipeline.run(query)
            cached_latencies.append((time.perf_counter() - start) * 1000)

        avg_cached = sum(cached_latencies) / len(cached_latencies)

        print(f"\n=== Cache Performance ===")
        print(f"First: {first_latency:.2f}ms")
        print(f"Cached avg: {avg_cached:.2f}ms")
        print(f"Speedup: {first_latency / avg_cached:.2f}x")

    def test_cache_effectiveness(self, throughput_pipeline, benchmark_queries):
        """Test cache effectiveness with mixed queries."""
        # Warm up cache
        for query in benchmark_queries[:5]:
            throughput_pipeline.run(query)

        # Test with repeated queries
        test_queries = benchmark_queries[:5] * 3  # Repeat 3 times
        latencies = []

        for query in test_queries:
            start = time.perf_counter()
            throughput_pipeline.run(query)
            latencies.append((time.perf_counter() - start) * 1000)

        avg_latency = sum(latencies) / len(latencies)
        print(f"\n=== Mixed Query Cache ===")
        print(f"Average latency: {avg_latency:.2f}ms")
