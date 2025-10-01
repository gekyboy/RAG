"""
Unit tests for caching layer.

Tests Cache class, decorators, and global cache instances.
"""

import pytest
import time
from unittest.mock import Mock

from rag.core.cache import (
    Cache,
    CacheEntry,
    get_embedding_cache,
    get_query_cache,
    cache_embeddings,
    cache_query_results,
    cached,
    generate_cache_key,
)


class TestCacheEntry:
    """Test CacheEntry class."""

    def test_cache_entry_creation(self):
        """Test creating cache entry."""
        entry = CacheEntry(value="test_value")
        assert entry.value == "test_value"
        assert entry.expires_at is None
        assert entry.created_at is not None

    def test_cache_entry_expiration(self):
        """Test cache entry expiration."""
        # Entry that expires immediately
        entry = CacheEntry(value="test", expires_at=time.time() - 1)
        assert entry.is_expired() is True

        # Entry that doesn't expire
        entry = CacheEntry(value="test", expires_at=None)
        assert entry.is_expired() is False

        # Entry that expires in the future
        entry = CacheEntry(value="test", expires_at=time.time() + 100)
        assert entry.is_expired() is False


class TestCache:
    """Test Cache class."""

    def test_cache_creation(self):
        """Test creating cache."""
        cache = Cache(default_ttl=300)
        assert cache.default_ttl == 300
        assert cache.size() == 0

    def test_cache_set_and_get(self):
        """Test setting and getting values."""
        cache = Cache()

        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"
        assert cache.size() == 1

    def test_cache_miss(self):
        """Test cache miss."""
        cache = Cache()
        assert cache.get("nonexistent") is None

    def test_cache_ttl(self):
        """Test TTL expiration."""
        cache = Cache(default_ttl=1)  # 1 second TTL

        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

        # Wait for expiration
        time.sleep(1.1)
        assert cache.get("key1") is None

    def test_cache_delete(self):
        """Test deleting cache entries."""
        cache = Cache()

        cache.set("key1", "value1")
        assert cache.delete("key1") is True
        assert cache.get("key1") is None
        assert cache.delete("key1") is False  # Already deleted

    def test_cache_clear(self):
        """Test clearing cache."""
        cache = Cache()

        cache.set("key1", "value1")
        cache.set("key2", "value2")
        assert cache.size() == 2

        cache.clear()
        assert cache.size() == 0

    def test_cache_cleanup_expired(self):
        """Test cleaning up expired entries."""
        cache = Cache()

        cache.set("key1", "value1", ttl=1)  # Expires in 1 second
        cache.set("key2", "value2", ttl=None)  # Never expires

        time.sleep(1.1)
        removed = cache.cleanup_expired()

        assert removed == 1
        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"

    def test_cache_stats(self):
        """Test cache statistics."""
        cache = Cache()

        # Initially no stats
        stats = cache.stats()
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["hit_rate"] == 0.0

        # Add some entries and query
        cache.set("key1", "value1")
        cache.get("key1")  # Hit
        cache.get("key2")  # Miss

        stats = cache.stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["hit_rate"] == 50.0


class TestCacheDecorators:
    """Test caching decorators."""

    def test_cached_decorator(self):
        """Test generic caching decorator."""
        call_count = 0

        @cached(ttl=60)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        # First call - function executed
        result1 = expensive_function(5)
        assert result1 == 10
        assert call_count == 1

        # Second call - cached result
        result2 = expensive_function(5)
        assert result2 == 10
        assert call_count == 1  # Not called again

        # Different argument - function executed
        result3 = expensive_function(10)
        assert result3 == 20
        assert call_count == 2

    def test_cache_embeddings_decorator(self):
        """Test embeddings caching decorator."""
        call_count = 0

        @cache_embeddings(ttl=60)
        def embed_text(text):
            nonlocal call_count
            call_count += 1
            return [0.1, 0.2, 0.3]

        # First call
        emb1 = embed_text("hello")
        assert emb1 == [0.1, 0.2, 0.3]
        assert call_count == 1

        # Cached call
        emb2 = embed_text("hello")
        assert emb2 == [0.1, 0.2, 0.3]
        assert call_count == 1

    def test_cache_query_results_decorator(self):
        """Test query results caching decorator."""
        call_count = 0

        @cache_query_results(ttl=60)
        def query_rag(question):
            nonlocal call_count
            call_count += 1
            return {"answer": "test answer", "contexts": []}

        # First call
        result1 = query_rag("What is X?")
        assert result1["answer"] == "test answer"
        assert call_count == 1

        # Cached call
        result2 = query_rag("What is X?")
        assert result2["answer"] == "test answer"
        assert call_count == 1


class TestCacheKeyGeneration:
    """Test cache key generation."""

    def test_generate_cache_key_with_args(self):
        """Test generating cache key from args."""
        key1 = generate_cache_key("arg1", "arg2")
        key2 = generate_cache_key("arg1", "arg2")
        key3 = generate_cache_key("arg1", "different")

        assert key1 == key2  # Same args = same key
        assert key1 != key3  # Different args = different key

    def test_generate_cache_key_with_kwargs(self):
        """Test generating cache key from kwargs."""
        key1 = generate_cache_key(param1="value1", param2="value2")
        key2 = generate_cache_key(param1="value1", param2="value2")
        key3 = generate_cache_key(param1="value1", param2="different")

        assert key1 == key2
        assert key1 != key3

    def test_generate_cache_key_mixed(self):
        """Test generating cache key from mixed args and kwargs."""
        key1 = generate_cache_key("arg1", param="value")
        key2 = generate_cache_key("arg1", param="value")
        key3 = generate_cache_key("arg2", param="value")

        assert key1 == key2
        assert key1 != key3


class TestGlobalCaches:
    """Test global cache instances."""

    def test_get_embedding_cache(self):
        """Test getting global embedding cache."""
        cache1 = get_embedding_cache()
        cache2 = get_embedding_cache()

        assert cache1 is cache2  # Singleton

    def test_get_query_cache(self):
        """Test getting global query cache."""
        cache1 = get_query_cache()
        cache2 = get_query_cache()

        assert cache1 is cache2  # Singleton


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
