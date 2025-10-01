"""
In-memory caching layer with TTL support.

Provides simple caching functionality for:
- Embeddings (expensive to compute)
- Query results (frequently accessed)
- General-purpose caching with decorators

Uses TTL (Time To Live) to automatically expire stale entries.
"""

import hashlib
import time
from functools import wraps
from typing import Any, Callable, Dict, Optional, TypeVar, Generic
from dataclasses import dataclass, field

from .logger import get_logger

logger = get_logger(__name__)

T = TypeVar('T')


@dataclass
class CacheEntry(Generic[T]):
    """
    Cache entry with value and expiration time.

    Attributes:
        value: Cached value
        expires_at: Timestamp when entry expires (None = never expires)
        created_at: Timestamp when entry was created
    """
    value: T
    expires_at: Optional[float] = None
    created_at: float = field(default_factory=time.time)

    def is_expired(self) -> bool:
        """
        Check if entry is expired.

        Returns:
            True if expired, False otherwise
        """
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at


class Cache:
    """
    Simple in-memory cache with TTL support.

    Provides get/set/delete operations with automatic expiration
    and statistics tracking.

    Example:
        >>> cache = Cache(default_ttl=300)  # 5 minutes
        >>> cache.set("key", "value")
        >>> value = cache.get("key")
        >>> print(value)  # "value"
    """

    def __init__(self, default_ttl: Optional[int] = None):
        """
        Initialize cache.

        Args:
            default_ttl: Default TTL in seconds (None = never expires)
        """
        self.default_ttl = default_ttl
        self._cache: Dict[str, CacheEntry] = {}
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found/expired

        Example:
            >>> cache = Cache()
            >>> value = cache.get("my_key")
        """
        entry = self._cache.get(key)

        if entry is None:
            self._misses += 1
            logger.debug(f"Cache miss: {key}")
            return None

        if entry.is_expired():
            self._misses += 1
            del self._cache[key]
            logger.debug(f"Cache miss (expired): {key}")
            return None

        self._hits += 1
        logger.debug(f"Cache hit: {key}")
        return entry.value

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """
        Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: TTL in seconds (uses default_ttl if None)

        Example:
            >>> cache = Cache()
            >>> cache.set("my_key", "my_value", ttl=300)
        """
        ttl_to_use = ttl if ttl is not None else self.default_ttl

        expires_at = None
        if ttl_to_use is not None:
            expires_at = time.time() + ttl_to_use

        self._cache[key] = CacheEntry(value=value, expires_at=expires_at)
        logger.debug(f"Cache set: {key} (ttl={ttl_to_use})")

    def delete(self, key: str) -> bool:
        """
        Delete value from cache.

        Args:
            key: Cache key

        Returns:
            True if key was deleted, False if not found

        Example:
            >>> cache = Cache()
            >>> cache.set("key", "value")
            >>> deleted = cache.delete("key")
            >>> print(deleted)  # True
        """
        if key in self._cache:
            del self._cache[key]
            logger.debug(f"Cache delete: {key}")
            return True
        return False

    def clear(self) -> None:
        """
        Clear all cache entries.

        Example:
            >>> cache = Cache()
            >>> cache.clear()
        """
        count = len(self._cache)
        self._cache.clear()
        self._hits = 0
        self._misses = 0
        logger.info(f"Cache cleared ({count} entries)")

    def cleanup_expired(self) -> int:
        """
        Remove all expired entries.

        Returns:
            Number of entries removed

        Example:
            >>> cache = Cache()
            >>> removed = cache.cleanup_expired()
        """
        expired_keys = [
            key for key, entry in self._cache.items()
            if entry.is_expired()
        ]

        for key in expired_keys:
            del self._cache[key]

        if expired_keys:
            logger.info(f"Cleaned up {len(expired_keys)} expired cache entries")

        return len(expired_keys)

    def size(self) -> int:
        """
        Get current cache size.

        Returns:
            Number of entries in cache

        Example:
            >>> cache = Cache()
            >>> print(cache.size())
        """
        return len(self._cache)

    def stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with hits, misses, size, and hit rate

        Example:
            >>> cache = Cache()
            >>> stats = cache.stats()
            >>> print(stats["hit_rate"])
        """
        total = self._hits + self._misses
        hit_rate = (self._hits / total * 100) if total > 0 else 0.0

        return {
            "hits": self._hits,
            "misses": self._misses,
            "total_requests": total,
            "hit_rate": round(hit_rate, 2),
            "size": self.size(),
        }


# Global cache instances
_embedding_cache: Optional[Cache] = None
_query_cache: Optional[Cache] = None


def get_embedding_cache(ttl: int = 3600) -> Cache:
    """
    Get global embedding cache instance.

    Args:
        ttl: Default TTL in seconds (only used on first call)

    Returns:
        Cache instance for embeddings

    Example:
        >>> cache = get_embedding_cache()
        >>> cache.set("text_hash", [0.1, 0.2, ...])
    """
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = Cache(default_ttl=ttl)
        logger.info(f"Initialized embedding cache with TTL={ttl}s")
    return _embedding_cache


def get_query_cache(ttl: int = 300) -> Cache:
    """
    Get global query results cache instance.

    Args:
        ttl: Default TTL in seconds (only used on first call)

    Returns:
        Cache instance for query results

    Example:
        >>> cache = get_query_cache()
        >>> cache.set("query_hash", {"answer": "...", "contexts": [...]})
    """
    global _query_cache
    if _query_cache is None:
        _query_cache = Cache(default_ttl=ttl)
        logger.info(f"Initialized query cache with TTL={ttl}s")
    return _query_cache


def generate_cache_key(*args, **kwargs) -> str:
    """
    Generate cache key from function arguments.

    Args:
        *args: Positional arguments
        **kwargs: Keyword arguments

    Returns:
        MD5 hash of arguments as cache key

    Example:
        >>> key = generate_cache_key("text", model="bge-m3")
        >>> print(key)  # "a1b2c3d4..."
    """
    # Create string representation of args and kwargs
    key_parts = []

    for arg in args:
        key_parts.append(str(arg))

    for k, v in sorted(kwargs.items()):
        key_parts.append(f"{k}={v}")

    key_string = "|".join(key_parts)

    # Generate MD5 hash
    return hashlib.md5(key_string.encode()).hexdigest()


def cache_embeddings(ttl: Optional[int] = None):
    """
    Decorator for caching embedding function results.

    Args:
        ttl: TTL in seconds (uses cache default if None)

    Returns:
        Decorated function

    Example:
        >>> @cache_embeddings(ttl=3600)
        ... def embed_text(text: str) -> List[float]:
        ...     # Expensive embedding computation
        ...     return [0.1, 0.2, ...]
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_embedding_cache()

            # Generate cache key
            cache_key = generate_cache_key(*args, **kwargs)

            # Check cache
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            # Compute and cache
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl=ttl)

            return result

        return wrapper
    return decorator


def cache_query_results(ttl: Optional[int] = None):
    """
    Decorator for caching query results.

    Args:
        ttl: TTL in seconds (uses cache default if None)

    Returns:
        Decorated function

    Example:
        >>> @cache_query_results(ttl=300)
        ... def query_rag(question: str) -> dict:
        ...     # Expensive RAG query
        ...     return {"answer": "...", "contexts": [...]}
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_query_cache()

            # Generate cache key
            cache_key = generate_cache_key(*args, **kwargs)

            # Check cache
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            # Compute and cache
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl=ttl)

            return result

        return wrapper
    return decorator


def cached(cache_instance: Optional[Cache] = None, ttl: Optional[int] = None):
    """
    Generic caching decorator.

    Args:
        cache_instance: Cache instance to use (creates new if None)
        ttl: TTL in seconds

    Returns:
        Decorated function

    Example:
        >>> my_cache = Cache(default_ttl=600)
        >>> @cached(cache_instance=my_cache)
        ... def expensive_function(x: int) -> int:
        ...     return x * x
    """
    def decorator(func: Callable) -> Callable:
        nonlocal cache_instance
        if cache_instance is None:
            cache_instance = Cache(default_ttl=ttl)

        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = generate_cache_key(func.__name__, *args, **kwargs)

            # Check cache
            cached_value = cache_instance.get(cache_key)
            if cached_value is not None:
                return cached_value

            # Compute and cache
            result = func(*args, **kwargs)
            cache_instance.set(cache_key, result, ttl=ttl)

            return result

        return wrapper
    return decorator
