"""Unit tests for memory optimizer."""

import pytest
import time

from rag.optimization.memory_optimizer import (
    MemoryOptimizer,
    MemoryConfig,
    MemoryMonitor,
    EmbeddingCache,
)


class TestMemoryMonitor:
    """Test memory monitor."""

    def test_init(self):
        """Test memory monitor initialization."""
        monitor = MemoryMonitor()
        assert monitor.baseline_mb > 0

    def test_get_current_usage(self):
        """Test current usage retrieval."""
        monitor = MemoryMonitor()
        usage = monitor.get_current_usage()
        assert usage > 0

    def test_get_memory_info(self):
        """Test memory info retrieval."""
        monitor = MemoryMonitor()
        info = monitor.get_memory_info()

        assert "process_rss_mb" in info
        assert "system_total_mb" in info
        assert "system_available_mb" in info
        assert info["process_rss_mb"] > 0

    def test_get_delta(self):
        """Test delta since baseline."""
        monitor = MemoryMonitor()
        delta = monitor.get_delta_since_baseline()
        # Delta should be small at start
        assert abs(delta) < 100  # Within 100MB


class TestEmbeddingCache:
    """Test embedding cache."""

    def test_init(self):
        """Test cache initialization."""
        cache = EmbeddingCache(max_size_mb=10)
        assert cache.max_size_mb == 10
        assert len(cache.cache) == 0

    def test_put_and_get(self):
        """Test put and get operations."""
        cache = EmbeddingCache(max_size_mb=10)

        embedding = [0.1] * 1024
        cache.put("key1", embedding)

        retrieved = cache.get("key1")
        assert retrieved == embedding

    def test_get_miss(self):
        """Test cache miss."""
        cache = EmbeddingCache(max_size_mb=10)
        result = cache.get("nonexistent")
        assert result is None

    def test_lru_eviction(self):
        """Test LRU eviction when size limit reached."""
        cache = EmbeddingCache(max_size_mb=1)  # Small cache

        # Add many embeddings to trigger eviction
        for i in range(100):
            embedding = [float(i)] * 1024
            cache.put(f"key{i}", embedding)

        # Early keys should be evicted
        assert cache.get("key0") is None
        # Recent keys should still be there
        assert cache.get("key99") is not None

    def test_get_stats(self):
        """Test cache statistics."""
        cache = EmbeddingCache(max_size_mb=10)

        cache.put("key1", [0.1] * 1024)
        cache.get("key1")  # Hit
        cache.get("key2")  # Miss

        stats = cache.get_stats()
        assert stats["hit_count"] == 1
        assert stats["miss_count"] == 1
        assert stats["hit_rate"] == 0.5

    def test_clear(self):
        """Test cache clearing."""
        cache = EmbeddingCache(max_size_mb=10)

        cache.put("key1", [0.1] * 1024)
        cache.clear()

        assert len(cache.cache) == 0
        assert cache.current_size_mb == 0


class TestMemoryOptimizer:
    """Test memory optimizer."""

    def test_init_default_config(self):
        """Test initialization with default config."""
        optimizer = MemoryOptimizer()
        assert optimizer.config is not None
        assert optimizer.monitor is not None
        assert optimizer.embedding_cache is not None

    def test_init_custom_config(self):
        """Test initialization with custom config."""
        config = MemoryConfig(
            max_cache_size_mb=512,
            gc_threshold=500,
        )
        optimizer = MemoryOptimizer(config)
        assert optimizer.config.max_cache_size_mb == 512
        assert optimizer.config.gc_threshold == 500

    def test_cache_and_get_embedding(self):
        """Test embedding caching."""
        optimizer = MemoryOptimizer()

        text = "test text"
        embedding = [0.1] * 1024

        optimizer.cache_embedding(text, embedding)
        retrieved = optimizer.get_cached_embedding(text)

        assert retrieved == embedding

    def test_batch_load_documents(self):
        """Test batch document loading."""
        optimizer = MemoryOptimizer()

        documents = [{"id": i, "text": f"doc {i}"} for i in range(50)]

        def process_batch(batch):
            return [doc["id"] for doc in batch]

        results = optimizer.batch_load_documents(documents, process_batch)

        assert len(results) == len(documents)
        assert results == list(range(50))

    def test_memory_profile_decorator(self):
        """Test memory profiling decorator."""
        optimizer = MemoryOptimizer(MemoryConfig(enable_profiling=True))

        @optimizer.memory_profile
        def allocate_memory():
            # Allocate some memory
            data = [i for i in range(10000)]
            return len(data)

        result = allocate_memory()
        assert result == 10000

    def test_force_cleanup(self):
        """Test force cleanup."""
        optimizer = MemoryOptimizer()

        # Add some data
        for i in range(10):
            optimizer.cache_embedding(f"text{i}", [0.1] * 1024)

        # Cleanup
        optimizer.force_cleanup()

        # Cache should be empty
        assert len(optimizer.embedding_cache.cache) == 0

    def test_get_optimization_summary(self):
        """Test optimization summary."""
        optimizer = MemoryOptimizer()
        summary = optimizer.get_optimization_summary()

        assert "memory" in summary
        assert "cache" in summary
        assert "config" in summary
        assert "recommendations" in summary


@pytest.mark.parametrize("cache_size_mb,num_embeddings", [
    (1, 10),
    (2, 50),
    (5, 100),
])
def test_cache_size_limits(cache_size_mb, num_embeddings):
    """Test cache respects size limits."""
    cache = EmbeddingCache(max_size_mb=cache_size_mb)

    for i in range(num_embeddings):
        embedding = [float(i)] * 1024
        cache.put(f"key{i}", embedding)

    # Current size should not exceed max
    assert cache.current_size_mb <= cache_size_mb
