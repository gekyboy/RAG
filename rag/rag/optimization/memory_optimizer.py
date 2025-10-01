"""
Memory optimization for embedding cache and document loading.

Features:
- Embedding cache with size limits (max 2GB)
- LRU cache for frequently accessed embeddings
- Batch document loading (avoid loading all at once)
- Streaming for large files
- Memory profiling decorator
- Garbage collection tuning
"""

import gc
import sys
import psutil
from typing import List, Dict, Any, Optional, Callable
from functools import lru_cache, wraps
from dataclasses import dataclass
from collections import OrderedDict

from ..core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class MemoryConfig:
    """Memory optimization configuration."""

    max_cache_size_mb: int = 2048  # 2GB cache limit
    gc_threshold: int = 700  # Garbage collection threshold
    enable_streaming: bool = True  # Stream large files
    batch_load_size: int = 100  # Load documents in batches
    enable_profiling: bool = False  # Enable memory profiling


class MemoryMonitor:
    """Monitor memory usage."""

    def __init__(self):
        """Initialize memory monitor."""
        self.process = psutil.Process()
        self.baseline_mb = self.get_current_usage()
        logger.info(f"Baseline memory usage: {self.baseline_mb:.1f}MB")

    def get_current_usage(self) -> float:
        """
        Get current memory usage in MB.

        Returns:
            Memory usage in MB
        """
        return self.process.memory_info().rss / (1024 ** 2)

    def get_memory_info(self) -> Dict[str, float]:
        """
        Get detailed memory information.

        Returns:
            Dict with memory stats
        """
        mem = psutil.virtual_memory()
        process_mem = self.process.memory_info()

        return {
            "process_rss_mb": process_mem.rss / (1024 ** 2),
            "process_vms_mb": process_mem.vms / (1024 ** 2),
            "system_total_mb": mem.total / (1024 ** 2),
            "system_available_mb": mem.available / (1024 ** 2),
            "system_percent": mem.percent,
        }

    def get_delta_since_baseline(self) -> float:
        """
        Get memory increase since baseline.

        Returns:
            Delta in MB
        """
        return self.get_current_usage() - self.baseline_mb


class EmbeddingCache:
    """
    LRU cache for embeddings with size limit.

    Automatically evicts oldest entries when size limit is reached.
    """

    def __init__(self, max_size_mb: int = 2048):
        """
        Initialize embedding cache.

        Args:
            max_size_mb: Maximum cache size in MB
        """
        self.max_size_mb = max_size_mb
        self.cache: OrderedDict[str, List[float]] = OrderedDict()
        self.current_size_mb: float = 0.0
        self._hit_count = 0
        self._miss_count = 0

    def get(self, key: str) -> Optional[List[float]]:
        """
        Get embedding from cache.

        Args:
            key: Cache key (usually text hash)

        Returns:
            Embedding vector or None if not cached
        """
        if key in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(key)
            self._hit_count += 1
            return self.cache[key]

        self._miss_count += 1
        return None

    def put(self, key: str, embedding: List[float]) -> None:
        """
        Put embedding in cache.

        Args:
            key: Cache key
            embedding: Embedding vector
        """
        # Estimate size (float64 = 8 bytes per element)
        embedding_size_mb = len(embedding) * 8 / (1024 ** 2)

        # Check if we need to evict
        while self.current_size_mb + embedding_size_mb > self.max_size_mb and self.cache:
            # Evict oldest (least recently used)
            old_key, old_embedding = self.cache.popitem(last=False)
            old_size_mb = len(old_embedding) * 8 / (1024 ** 2)
            self.current_size_mb -= old_size_mb
            logger.debug(f"Evicted embedding {old_key[:16]}... ({old_size_mb:.2f}MB)")

        # Add new embedding
        self.cache[key] = embedding
        self.current_size_mb += embedding_size_mb

    def clear(self) -> None:
        """Clear all cache."""
        self.cache.clear()
        self.current_size_mb = 0.0
        self._hit_count = 0
        self._miss_count = 0
        logger.info("Embedding cache cleared")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dict with cache stats
        """
        total_requests = self._hit_count + self._miss_count
        hit_rate = self._hit_count / total_requests if total_requests > 0 else 0

        return {
            "size_mb": self.current_size_mb,
            "max_size_mb": self.max_size_mb,
            "num_entries": len(self.cache),
            "hit_count": self._hit_count,
            "miss_count": self._miss_count,
            "hit_rate": hit_rate,
        }


class MemoryOptimizer:
    """
    Memory optimizer for RAG system.

    Manages caching, streaming, and memory profiling.
    """

    def __init__(self, config: Optional[MemoryConfig] = None):
        """
        Initialize memory optimizer.

        Args:
            config: Memory optimization config
        """
        self.config = config or MemoryConfig()
        self.monitor = MemoryMonitor()
        self.embedding_cache = EmbeddingCache(max_size_mb=self.config.max_cache_size_mb)

        # Configure garbage collection
        self._configure_gc()

        logger.info(f"Memory optimizer initialized (cache: {self.config.max_cache_size_mb}MB)")

    def _configure_gc(self) -> None:
        """Configure garbage collection for better memory management."""
        gc.set_threshold(self.config.gc_threshold, 10, 10)
        logger.debug(f"GC threshold set to {self.config.gc_threshold}")

    def get_cached_embedding(self, text: str) -> Optional[List[float]]:
        """
        Get embedding from cache.

        Args:
            text: Text to get embedding for

        Returns:
            Cached embedding or None
        """
        # Use hash as key to save memory
        key = str(hash(text))
        return self.embedding_cache.get(key)

    def cache_embedding(self, text: str, embedding: List[float]) -> None:
        """
        Cache embedding.

        Args:
            text: Text key
            embedding: Embedding vector
        """
        key = str(hash(text))
        self.embedding_cache.put(key, embedding)

    def batch_load_documents(
        self,
        documents: List[Dict[str, Any]],
        process_func: Callable,
    ) -> List[Any]:
        """
        Load and process documents in batches.

        Args:
            documents: List of documents
            process_func: Function to process each batch

        Returns:
            List of processed results
        """
        batch_size = self.config.batch_load_size
        results = []

        logger.info(f"Loading {len(documents)} documents in batches of {batch_size}")

        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]

            # Process batch
            batch_results = process_func(batch)
            results.extend(batch_results)

            # Memory check and GC
            if i % (batch_size * 5) == 0:
                mem_info = self.monitor.get_memory_info()
                logger.debug(
                    f"Batch {i // batch_size + 1}: Memory {mem_info['process_rss_mb']:.1f}MB "
                    f"(system {mem_info['system_percent']:.1f}%)"
                )

                # Force GC if memory usage is high
                if mem_info['system_percent'] > 80:
                    gc.collect()
                    logger.info("Forced garbage collection (memory pressure)")

        return results

    def stream_large_file(
        self,
        file_path: str,
        chunk_size: int = 8192,
    ):
        """
        Stream large file in chunks.

        Args:
            file_path: Path to file
            chunk_size: Chunk size in bytes

        Yields:
            File chunks
        """
        if not self.config.enable_streaming:
            # Read entire file
            with open(file_path, 'r', encoding='utf-8') as f:
                yield f.read()
            return

        # Stream in chunks
        with open(file_path, 'r', encoding='utf-8') as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    def memory_profile(self, func: Callable) -> Callable:
        """
        Decorator to profile memory usage of a function.

        Args:
            func: Function to profile

        Returns:
            Wrapped function with memory profiling
        """
        if not self.config.enable_profiling:
            return func

        @wraps(func)
        def wrapper(*args, **kwargs):
            # Measure before
            gc.collect()
            mem_before = self.monitor.get_current_usage()

            # Execute function
            result = func(*args, **kwargs)

            # Measure after
            gc.collect()
            mem_after = self.monitor.get_current_usage()
            delta = mem_after - mem_before

            logger.info(
                f"{func.__name__} memory usage: {delta:+.1f}MB "
                f"(before: {mem_before:.1f}MB, after: {mem_after:.1f}MB)"
            )

            return result

        return wrapper

    def force_cleanup(self) -> None:
        """Force memory cleanup."""
        # Clear caches
        self.embedding_cache.clear()

        # Force garbage collection
        gc.collect()

        mem_after = self.monitor.get_current_usage()
        logger.info(f"Memory cleanup complete: {mem_after:.1f}MB")

    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        Get memory optimization summary.

        Returns:
            Summary dict with memory stats and cache info
        """
        mem_info = self.monitor.get_memory_info()
        cache_stats = self.embedding_cache.get_stats()

        summary = {
            "memory": mem_info,
            "cache": cache_stats,
            "config": {
                "max_cache_size_mb": self.config.max_cache_size_mb,
                "gc_threshold": self.config.gc_threshold,
                "enable_streaming": self.config.enable_streaming,
                "batch_load_size": self.config.batch_load_size,
            },
            "recommendations": [],
        }

        # Generate recommendations
        if mem_info['system_percent'] > 80:
            summary['recommendations'].append(
                f"System memory usage high ({mem_info['system_percent']:.1f}%). "
                "Consider reducing batch sizes or cache limits."
            )

        if cache_stats['hit_rate'] < 0.3 and cache_stats['num_entries'] > 0:
            summary['recommendations'].append(
                f"Cache hit rate low ({cache_stats['hit_rate']:.1%}). "
                "Consider adjusting cache size or access patterns."
            )

        if cache_stats['size_mb'] > cache_stats['max_size_mb'] * 0.9:
            summary['recommendations'].append(
                f"Cache near limit ({cache_stats['size_mb']:.0f}MB / {cache_stats['max_size_mb']}MB). "
                "Consider increasing cache size if hit rate is good."
            )

        return summary
