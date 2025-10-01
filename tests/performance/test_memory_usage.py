"""Memory usage performance tests."""

import pytest
import psutil
import os

@pytest.mark.performance
@pytest.mark.requires_ollama
class TestMemoryUsage:
    """Test memory usage during operations."""

    def test_memory_during_queries(self, throughput_pipeline, benchmark_queries):
        """Test memory usage stays reasonable during queries."""
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Run 100 queries
        for i in range(100):
            query = benchmark_queries[i % len(benchmark_queries)]
            throughput_pipeline.run(query)

        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory

        print(f"\n=== Memory Usage ===")
        print(f"Initial: {initial_memory:.2f} MB")
        print(f"Final: {final_memory:.2f} MB")
        print(f"Increase: {memory_increase:.2f} MB")

        # Memory increase should be reasonable
        assert memory_increase < 500, f"Memory increase {memory_increase:.2f} MB too high"

    def test_no_memory_leak(self, throughput_pipeline):
        """Test no memory leak over many queries."""
        import gc
        process = psutil.Process(os.getpid())

        query = "What is OAuth2?"
        memory_samples = []

        for i in range(50):
            throughput_pipeline.run(query)

            if i % 10 == 0:
                gc.collect()
                mem = process.memory_info().rss / 1024 / 1024
                memory_samples.append(mem)

        # Memory should stabilize, not keep growing
        if len(memory_samples) >= 3:
            growth_rate = (memory_samples[-1] - memory_samples[0]) / len(memory_samples)
            assert growth_rate < 10, f"Memory leak detected: {growth_rate:.2f} MB/10 queries"
