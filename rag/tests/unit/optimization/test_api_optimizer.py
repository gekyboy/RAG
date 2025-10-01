"""Unit tests for API optimizer."""

import pytest
import asyncio

from rag.optimization.api_optimizer import (
    APIOptimizer,
    APIConfig,
    ResponseCompressor,
    ConnectionPool,
    ResponseCache,
)


class TestResponseCompressor:
    """Test response compressor."""

    def test_init(self):
        """Test compressor initialization."""
        config = APIConfig(enable_compression=True)
        compressor = ResponseCompressor(config)
        assert compressor.config.enable_compression == True

    def test_should_compress_enabled(self):
        """Test should_compress with compression enabled."""
        config = APIConfig(
            enable_compression=True,
            compression_threshold=1000,
        )
        compressor = ResponseCompressor(config)

        # Small response
        assert compressor.should_compress(b"small") == False

        # Large response
        large = b"a" * 2000
        assert compressor.should_compress(large) == True

    def test_should_compress_disabled(self):
        """Test should_compress with compression disabled."""
        config = APIConfig(enable_compression=False)
        compressor = ResponseCompressor(config)

        large = b"a" * 2000
        assert compressor.should_compress(large) == False

    def test_compress_small_response(self):
        """Test compression of small response."""
        config = APIConfig(compression_threshold=1000)
        compressor = ResponseCompressor(config)

        small = b"small response"
        compressed = compressor.compress(small)

        # Should not compress
        assert compressed == small

    def test_compress_large_response(self):
        """Test compression of large response."""
        config = APIConfig(compression_threshold=100)
        compressor = ResponseCompressor(config)

        large = b"a" * 2000
        compressed = compressor.compress(large)

        # Should be compressed
        assert len(compressed) < len(large)

    def test_decompress(self):
        """Test decompression."""
        config = APIConfig()
        compressor = ResponseCompressor(config)

        original = b"test data " * 200
        compressed = compressor.compress(original)
        decompressed = compressor.decompress(compressed)

        assert decompressed == original


class TestConnectionPool:
    """Test connection pool."""

    @pytest.mark.asyncio
    async def test_init(self):
        """Test pool initialization."""
        config = APIConfig(pool_size=5)
        pool = ConnectionPool(config)
        assert pool.config.pool_size == 5

    @pytest.mark.asyncio
    async def test_get_session(self):
        """Test getting session."""
        config = APIConfig()
        pool = ConnectionPool(config)

        session = await pool.get_session()
        # Session might be None if aiohttp not installed
        # This is expected behavior

    @pytest.mark.asyncio
    async def test_close(self):
        """Test closing pool."""
        config = APIConfig()
        pool = ConnectionPool(config)

        # Should not raise
        await pool.close()


class TestResponseCache:
    """Test response cache."""

    def test_init(self):
        """Test cache initialization."""
        config = APIConfig(cache_size=64)
        cache = ResponseCache(config)
        assert cache.config.cache_size == 64

    def test_get_miss(self):
        """Test cache miss."""
        config = APIConfig(enable_response_cache=True)
        cache = ResponseCache(config)

        result = cache.get({"query": "test"})
        assert result is None

    def test_get_when_disabled(self):
        """Test get when cache disabled."""
        config = APIConfig(enable_response_cache=False)
        cache = ResponseCache(config)

        result = cache.get({"query": "test"})
        assert result is None

    def test_put(self):
        """Test putting response in cache."""
        config = APIConfig(enable_response_cache=True)
        cache = ResponseCache(config)

        # Should not raise
        cache.put({"query": "test"}, {"result": "data"})

    def test_get_stats(self):
        """Test cache statistics."""
        config = APIConfig(enable_response_cache=True)
        cache = ResponseCache(config)

        cache.get({"query": "test1"})  # Miss
        cache.get({"query": "test2"})  # Miss

        stats = cache.get_stats()
        assert stats["miss_count"] == 2
        assert stats["hit_rate"] == 0.0


class TestAPIOptimizer:
    """Test API optimizer."""

    def test_init_default_config(self):
        """Test initialization with default config."""
        optimizer = APIOptimizer()
        assert optimizer.config is not None
        assert optimizer.compressor is not None
        assert optimizer.pool is not None
        assert optimizer.cache is not None

    def test_init_custom_config(self):
        """Test initialization with custom config."""
        config = APIConfig(
            enable_compression=False,
            pool_size=20,
        )
        optimizer = APIOptimizer(config)
        assert optimizer.config.enable_compression == False
        assert optimizer.config.pool_size == 20

    def test_compress_response(self):
        """Test response compression."""
        optimizer = APIOptimizer()

        small = b"small"
        compressed = optimizer.compress_response(small)
        assert compressed == small  # Too small to compress

        large = b"a" * 2000
        compressed = optimizer.compress_response(large)
        assert len(compressed) <= len(large)

    @pytest.mark.asyncio
    async def test_get_http_session(self):
        """Test getting HTTP session."""
        optimizer = APIOptimizer()
        session = await optimizer.get_http_session()
        # Session might be None if aiohttp not installed

    def test_get_optimization_summary(self):
        """Test optimization summary."""
        optimizer = APIOptimizer()
        summary = optimizer.get_optimization_summary()

        assert "config" in summary
        assert "cache_stats" in summary
        assert "recommendations" in summary

    @pytest.mark.asyncio
    async def test_cleanup(self):
        """Test cleanup."""
        optimizer = APIOptimizer()
        # Should not raise
        await optimizer.cleanup()


@pytest.mark.parametrize("size,should_compress", [
    (100, False),
    (1000, False),
    (2000, True),
    (10000, True),
])
def test_compression_threshold(size, should_compress):
    """Test compression threshold."""
    config = APIConfig(
        enable_compression=True,
        compression_threshold=1024,
    )
    compressor = ResponseCompressor(config)

    data = b"a" * size
    result = compressor.should_compress(data)

    assert result == should_compress
