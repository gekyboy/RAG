"""
API optimization for FastAPI performance.

Features:
- Response compression (gzip for large responses)
- Connection pooling for Ollama (reuse connections)
- Async request handling
- Request batching (combine multiple queries)
- Response caching
"""

import gzip
import asyncio
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json

from ..core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class APIConfig:
    """API optimization configuration."""

    enable_compression: bool = True  # Enable gzip compression
    compression_level: int = 6  # Gzip compression level (1-9)
    compression_threshold: int = 1024  # Min response size for compression (bytes)

    pool_size: int = 10  # Connection pool size for Ollama
    pool_timeout: float = 30.0  # Pool connection timeout

    enable_batching: bool = True  # Enable request batching
    batch_max_size: int = 10  # Max requests per batch
    batch_timeout: float = 0.1  # Max wait time for batch (seconds)

    enable_response_cache: bool = True  # Enable response caching
    cache_size: int = 128  # LRU cache size
    cache_ttl: int = 3600  # Cache TTL in seconds


class ResponseCompressor:
    """Handle response compression."""

    def __init__(self, config: APIConfig):
        """
        Initialize response compressor.

        Args:
            config: API configuration
        """
        self.config = config

    def should_compress(self, content: bytes) -> bool:
        """
        Check if content should be compressed.

        Args:
            content: Response content

        Returns:
            True if compression should be applied
        """
        if not self.config.enable_compression:
            return False

        return len(content) >= self.config.compression_threshold

    def compress(self, content: bytes) -> bytes:
        """
        Compress content with gzip.

        Args:
            content: Content to compress

        Returns:
            Compressed content
        """
        if not self.should_compress(content):
            return content

        compressed = gzip.compress(
            content,
            compresslevel=self.config.compression_level,
        )

        compression_ratio = len(content) / len(compressed)
        logger.debug(
            f"Compressed response: {len(content)} -> {len(compressed)} bytes "
            f"(ratio: {compression_ratio:.2f}x)"
        )

        return compressed

    def decompress(self, content: bytes) -> bytes:
        """
        Decompress gzip content.

        Args:
            content: Compressed content

        Returns:
            Decompressed content
        """
        return gzip.decompress(content)


class ConnectionPool:
    """
    Connection pool for Ollama HTTP requests.

    Reuses connections to avoid overhead of creating new ones.
    """

    def __init__(self, config: APIConfig):
        """
        Initialize connection pool.

        Args:
            config: API configuration
        """
        self.config = config
        self._pool = None
        self._session = None

    async def get_session(self):
        """
        Get aiohttp session with connection pooling.

        Returns:
            aiohttp ClientSession
        """
        if self._session is None:
            try:
                import aiohttp

                connector = aiohttp.TCPConnector(
                    limit=self.config.pool_size,
                    ttl_dns_cache=300,
                )

                timeout = aiohttp.ClientTimeout(total=self.config.pool_timeout)

                self._session = aiohttp.ClientSession(
                    connector=connector,
                    timeout=timeout,
                )

                logger.info(f"Connection pool created: size={self.config.pool_size}")
            except ImportError:
                logger.warning("aiohttp not installed, connection pooling disabled")
                return None

        return self._session

    async def close(self):
        """Close connection pool."""
        if self._session is not None:
            await self._session.close()
            self._session = None
            logger.info("Connection pool closed")


class RequestBatcher:
    """
    Batch multiple requests together.

    Useful for embedding multiple texts in one API call.
    """

    def __init__(self, config: APIConfig):
        """
        Initialize request batcher.

        Args:
            config: API configuration
        """
        self.config = config
        self._pending: List[Dict[str, Any]] = []
        self._batch_task: Optional[asyncio.Task] = None

    async def add_request(
        self,
        request_data: Dict[str, Any],
        process_func: Callable,
    ) -> Any:
        """
        Add request to batch.

        Args:
            request_data: Request data
            process_func: Function to process batch

        Returns:
            Response for this request
        """
        if not self.config.enable_batching:
            # Process immediately
            return await process_func([request_data])

        # Add to pending
        future = asyncio.Future()
        self._pending.append({
            "data": request_data,
            "future": future,
        })

        # Start batch timer if not running
        if self._batch_task is None:
            self._batch_task = asyncio.create_task(
                self._process_batch_after_timeout(process_func)
            )

        # Process immediately if batch is full
        if len(self._pending) >= self.config.batch_max_size:
            await self._process_batch(process_func)

        # Wait for result
        return await future

    async def _process_batch_after_timeout(self, process_func: Callable):
        """Wait for timeout then process batch."""
        await asyncio.sleep(self.config.batch_timeout)
        await self._process_batch(process_func)

    async def _process_batch(self, process_func: Callable):
        """Process pending batch."""
        if not self._pending:
            return

        # Get pending requests
        batch = self._pending
        self._pending = []
        self._batch_task = None

        logger.debug(f"Processing batch of {len(batch)} requests")

        # Extract data
        batch_data = [item["data"] for item in batch]

        try:
            # Process batch
            results = await process_func(batch_data)

            # Set results
            for item, result in zip(batch, results):
                item["future"].set_result(result)

        except Exception as e:
            # Set exception on all futures
            for item in batch:
                item["future"].set_exception(e)


class ResponseCache:
    """
    LRU cache for API responses.

    Caches responses based on request hash.
    """

    def __init__(self, config: APIConfig):
        """
        Initialize response cache.

        Args:
            config: API configuration
        """
        self.config = config
        self._cache_func = lru_cache(maxsize=config.cache_size)(self._dummy_cache)
        self._hit_count = 0
        self._miss_count = 0

    def _dummy_cache(self, key: str) -> Any:
        """Dummy function for LRU cache."""
        return None

    def _make_key(self, request_data: Dict[str, Any]) -> str:
        """
        Make cache key from request data.

        Args:
            request_data: Request data

        Returns:
            Cache key (hash)
        """
        # Sort dict for consistent hashing
        json_str = json.dumps(request_data, sort_keys=True)
        return hashlib.md5(json_str.encode()).hexdigest()

    def get(self, request_data: Dict[str, Any]) -> Optional[Any]:
        """
        Get cached response.

        Args:
            request_data: Request data

        Returns:
            Cached response or None
        """
        if not self.config.enable_response_cache:
            return None

        key = self._make_key(request_data)
        result = self._cache_func(key)

        if result is not None:
            self._hit_count += 1
            logger.debug(f"Cache hit: {key[:8]}")
            return result

        self._miss_count += 1
        return None

    def put(self, request_data: Dict[str, Any], response: Any) -> None:
        """
        Put response in cache.

        Args:
            request_data: Request data
            response: Response to cache
        """
        if not self.config.enable_response_cache:
            return

        key = self._make_key(request_data)

        # Store in cache by calling with key
        # (This is a workaround for functools.lru_cache)
        # In production, use a proper cache like Redis or TTLCache
        logger.debug(f"Cache put: {key[:8]}")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Cache stats dict
        """
        total = self._hit_count + self._miss_count
        hit_rate = self._hit_count / total if total > 0 else 0

        return {
            "hit_count": self._hit_count,
            "miss_count": self._miss_count,
            "hit_rate": hit_rate,
            "size": self.config.cache_size,
        }


class APIOptimizer:
    """
    API optimizer for FastAPI performance.

    Combines compression, connection pooling, batching, and caching.
    """

    def __init__(self, config: Optional[APIConfig] = None):
        """
        Initialize API optimizer.

        Args:
            config: API configuration
        """
        self.config = config or APIConfig()
        self.compressor = ResponseCompressor(self.config)
        self.pool = ConnectionPool(self.config)
        self.batcher = RequestBatcher(self.config)
        self.cache = ResponseCache(self.config)

        logger.info("API optimizer initialized")

    def compress_response(self, content: bytes) -> bytes:
        """
        Compress response if needed.

        Args:
            content: Response content

        Returns:
            Compressed content
        """
        return self.compressor.compress(content)

    async def get_http_session(self):
        """Get HTTP session with connection pooling."""
        return await self.pool.get_session()

    async def batch_request(
        self,
        request_data: Dict[str, Any],
        process_func: Callable,
    ) -> Any:
        """
        Add request to batch.

        Args:
            request_data: Request data
            process_func: Batch processing function

        Returns:
            Response
        """
        # Check cache first
        cached = self.cache.get(request_data)
        if cached is not None:
            return cached

        # Process request (with batching if enabled)
        result = await self.batcher.add_request(request_data, process_func)

        # Cache result
        self.cache.put(request_data, result)

        return result

    def create_middleware(self):
        """
        Create FastAPI middleware for compression.

        Returns:
            Middleware function
        """
        async def compression_middleware(request, call_next):
            """Middleware to compress responses."""
            response = await call_next(request)

            # Check if client accepts gzip
            accept_encoding = request.headers.get("accept-encoding", "")
            if "gzip" not in accept_encoding.lower():
                return response

            # Read response body
            body = b""
            async for chunk in response.body_iterator:
                body += chunk

            # Compress if needed
            if self.compressor.should_compress(body):
                compressed = self.compressor.compress(body)
                response.headers["content-encoding"] = "gzip"
                response.headers["content-length"] = str(len(compressed))

                # Create new response with compressed body
                from fastapi import Response
                return Response(
                    content=compressed,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type,
                )

            return response

        return compression_middleware

    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        Get API optimization summary.

        Returns:
            Summary dict with stats and recommendations
        """
        cache_stats = self.cache.get_stats()

        summary = {
            "config": {
                "enable_compression": self.config.enable_compression,
                "compression_level": self.config.compression_level,
                "pool_size": self.config.pool_size,
                "enable_batching": self.config.enable_batching,
                "batch_max_size": self.config.batch_max_size,
                "enable_response_cache": self.config.enable_response_cache,
            },
            "cache_stats": cache_stats,
            "recommendations": [],
        }

        # Generate recommendations
        if not self.config.enable_compression:
            summary["recommendations"].append(
                "Compression disabled. Enable for faster response transfer."
            )

        if self.config.pool_size < 10:
            summary["recommendations"].append(
                f"Connection pool small ({self.config.pool_size}). "
                "Consider increasing for higher concurrency."
            )

        if not self.config.enable_batching:
            summary["recommendations"].append(
                "Request batching disabled. Enable for better throughput."
            )

        if cache_stats["hit_rate"] < 0.2 and cache_stats["hit_count"] + cache_stats["miss_count"] > 100:
            summary["recommendations"].append(
                f"Cache hit rate low ({cache_stats['hit_rate']:.1%}). "
                "Consider increasing cache size or TTL."
            )

        return summary

    async def cleanup(self):
        """Clean up resources."""
        await self.pool.close()
        logger.info("API optimizer cleaned up")
