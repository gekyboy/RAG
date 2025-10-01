"""Unit tests for CPU optimizer."""

import pytest
import time

from rag.optimization.cpu_optimizer import CPUOptimizer, CPUConfig, CPUMonitor


class TestCPUMonitor:
    """Test CPU monitor."""

    def test_init(self):
        """Test CPU monitor initialization."""
        monitor = CPUMonitor()
        assert monitor.cpu_count > 0
        assert monitor.cpu_count_physical > 0
        assert monitor.cpu_count_physical <= monitor.cpu_count

    def test_get_cpu_usage(self):
        """Test CPU usage retrieval."""
        monitor = CPUMonitor()
        usage = monitor.get_cpu_usage()

        assert "total_percent" in usage
        assert "per_cpu" in usage
        assert 0 <= usage["total_percent"] <= 100
        assert len(usage["per_cpu"]) == monitor.cpu_count

    def test_get_optimal_workers(self):
        """Test optimal worker calculation."""
        monitor = CPUMonitor()

        workers = monitor.get_optimal_workers(ratio=0.75)
        assert workers > 0
        assert workers <= monitor.cpu_count


class TestCPUOptimizer:
    """Test CPU optimizer."""

    def test_init_default_config(self):
        """Test initialization with default config."""
        optimizer = CPUOptimizer()
        assert optimizer.config is not None
        assert optimizer.monitor is not None

    def test_init_custom_config(self):
        """Test initialization with custom config."""
        config = CPUConfig(
            num_threads=8,
            use_multiprocessing=False,
        )
        optimizer = CPUOptimizer(config)
        assert optimizer.config.num_threads == 8
        assert optimizer.config.use_multiprocessing == False

    def test_parallel_map_basic(self):
        """Test basic parallel map."""
        optimizer = CPUOptimizer()

        def square(x):
            return x ** 2

        items = list(range(20))
        results = optimizer.parallel_map(square, items)

        assert len(results) == len(items)
        assert results == [x ** 2 for x in items]

    def test_parallel_map_empty(self):
        """Test parallel map with empty list."""
        optimizer = CPUOptimizer()

        def square(x):
            return x ** 2

        results = optimizer.parallel_map(square, [])
        assert results == []

    def test_parallel_map_small_list(self):
        """Test parallel map with small list (should not parallelize)."""
        optimizer = CPUOptimizer()

        def identity(x):
            return x

        items = [1, 2, 3]
        results = optimizer.parallel_map(identity, items)

        assert results == items

    def test_parallel_map_with_processes(self):
        """Test parallel map with process pool."""
        optimizer = CPUOptimizer()

        def cpu_intensive(x):
            return sum(i ** 2 for i in range(100))

        items = list(range(20))
        results = optimizer.parallel_map(cpu_intensive, items, use_processes=True)

        assert len(results) == len(items)
        assert all(r is not None for r in results)

    def test_parallel_retrieval(self):
        """Test parallel retrieval."""
        optimizer = CPUOptimizer()

        class DummyRetriever:
            def __init__(self, name):
                self.name = name

            def search(self, query, top_k=5):
                time.sleep(0.01)  # Simulate search
                return [{"text": f"{self.name}_{i}"} for i in range(top_k)]

        retrievers = {
            "retriever1": DummyRetriever("r1"),
            "retriever2": DummyRetriever("r2"),
            "retriever3": DummyRetriever("r3"),
        }

        results = optimizer.parallel_retrieval("test query", retrievers, top_k=3)

        assert len(results) == 3
        assert "retriever1" in results
        assert "retriever2" in results
        assert "retriever3" in results
        assert all(len(r) == 3 for r in results.values())

    def test_vectorize_scoring(self):
        """Test vectorized scoring."""
        optimizer = CPUOptimizer()

        scores = [0.8, 0.6, 0.9]
        weights = [0.3, 0.3, 0.4]

        result = optimizer.vectorize_scoring(scores, weights)

        expected = sum(s * w for s, w in zip(scores, weights))
        assert abs(result - expected) < 1e-6

    def test_get_optimization_summary(self):
        """Test optimization summary."""
        optimizer = CPUOptimizer()
        summary = optimizer.get_optimization_summary()

        assert "cpu_count" in summary
        assert "config" in summary
        assert "current_usage" in summary
        assert "recommendations" in summary

    def test_cleanup(self):
        """Test cleanup."""
        optimizer = CPUOptimizer()
        # Create pools
        optimizer.get_thread_pool()
        # Cleanup
        optimizer.cleanup()
        # Pools should be None
        assert optimizer._thread_pool is None


@pytest.mark.parametrize("num_items", [20, 50, 100])
def test_parallel_speedup(num_items):
    """Test that parallel execution is faster than sequential."""
    optimizer = CPUOptimizer()

    def slow_func(x):
        time.sleep(0.001)
        return x * 2

    items = list(range(num_items))

    # Sequential
    start = time.time()
    sequential = [slow_func(x) for x in items]
    sequential_time = time.time() - start

    # Parallel
    start = time.time()
    parallel = optimizer.parallel_map(slow_func, items)
    parallel_time = time.time() - start

    # Results should be the same
    assert parallel == sequential

    # Parallel should be faster (with some tolerance)
    # Only test for larger lists where parallelism matters
    if num_items >= 50:
        assert parallel_time < sequential_time
