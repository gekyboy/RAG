"""
Async request queue with priority support and rate limiting.

Provides:
- Priority-based request queuing (HIGH, NORMAL, LOW)
- Rate limiting per time window
- Queue metrics (size, processing rate, wait time)
- Async processing with asyncio.Queue
"""

import asyncio
import time
from enum import IntEnum
from typing import Any, Callable, Dict, Optional, Awaitable
from dataclasses import dataclass, field
from collections import deque

from .logger import get_logger

logger = get_logger(__name__)


class Priority(IntEnum):
    """
    Request priority levels.

    Lower values = higher priority (processed first).
    """
    HIGH = 1
    NORMAL = 2
    LOW = 3


@dataclass(order=True)
class QueuedRequest:
    """
    Request in the queue with priority.

    Uses dataclass ordering for priority queue behavior.

    Attributes:
        priority: Request priority
        request_id: Unique request ID
        handler: Async handler function
        args: Handler positional arguments
        kwargs: Handler keyword arguments
        queued_at: Timestamp when request was queued
        correlation_id: Optional correlation ID for tracing
    """
    priority: Priority
    request_id: str = field(compare=False)
    handler: Callable[..., Awaitable[Any]] = field(compare=False)
    args: tuple = field(default_factory=tuple, compare=False)
    kwargs: Dict[str, Any] = field(default_factory=dict, compare=False)
    queued_at: float = field(default_factory=time.time, compare=False)
    correlation_id: Optional[str] = field(default=None, compare=False)


class RateLimiter:
    """
    Token bucket rate limiter.

    Limits the rate of requests per time window using token bucket algorithm.

    Example:
        >>> limiter = RateLimiter(max_requests=10, window_seconds=60)
        >>> await limiter.acquire()  # Waits if rate limit exceeded
    """

    def __init__(self, max_requests: int, window_seconds: float):
        """
        Initialize rate limiter.

        Args:
            max_requests: Maximum requests per window
            window_seconds: Time window in seconds
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.tokens = max_requests
        self.last_update = time.time()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """
        Acquire permission to proceed (blocks if rate limited).

        Example:
            >>> limiter = RateLimiter(10, 60)
            >>> await limiter.acquire()
        """
        async with self._lock:
            while True:
                now = time.time()
                elapsed = now - self.last_update

                # Refill tokens based on elapsed time
                tokens_to_add = elapsed * (self.max_requests / self.window_seconds)
                self.tokens = min(self.max_requests, self.tokens + tokens_to_add)
                self.last_update = now

                # Check if we have tokens available
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return

                # Calculate wait time
                wait_time = (1.0 - self.tokens) * (self.window_seconds / self.max_requests)
                logger.debug(f"Rate limit reached, waiting {wait_time:.2f}s")
                await asyncio.sleep(wait_time)


class RequestQueue:
    """
    Async request queue with priority and rate limiting.

    Processes requests asynchronously in priority order with optional
    rate limiting.

    Example:
        >>> queue = RequestQueue(max_workers=5, rate_limit=(100, 60))
        >>> await queue.start()
        >>> await queue.enqueue(handler, priority=Priority.HIGH)
    """

    def __init__(
        self,
        max_workers: int = 5,
        rate_limit: Optional[tuple[int, float]] = None
    ):
        """
        Initialize request queue.

        Args:
            max_workers: Maximum concurrent workers
            rate_limit: Optional (max_requests, window_seconds) tuple

        Example:
            >>> queue = RequestQueue(max_workers=5, rate_limit=(100, 60))
        """
        self.max_workers = max_workers
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._workers: list[asyncio.Task] = []
        self._running = False
        self._processed_count = 0
        self._error_count = 0
        self._start_time: Optional[float] = None
        self._wait_times = deque(maxlen=100)  # Last 100 wait times

        # Rate limiter
        self._rate_limiter: Optional[RateLimiter] = None
        if rate_limit:
            max_requests, window_seconds = rate_limit
            self._rate_limiter = RateLimiter(max_requests, window_seconds)
            logger.info(f"Rate limiter configured: {max_requests} req/{window_seconds}s")

        logger.info(f"Request queue initialized (max_workers={max_workers})")

    async def start(self) -> None:
        """
        Start queue workers.

        Example:
            >>> queue = RequestQueue()
            >>> await queue.start()
        """
        if self._running:
            logger.warning("Queue already running")
            return

        self._running = True
        self._start_time = time.time()

        # Start worker tasks
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker(i))
            self._workers.append(worker)

        logger.info(f"Queue started with {self.max_workers} workers")

    async def stop(self) -> None:
        """
        Stop queue workers.

        Example:
            >>> queue = RequestQueue()
            >>> await queue.stop()
        """
        if not self._running:
            logger.warning("Queue not running")
            return

        self._running = False

        # Cancel all workers
        for worker in self._workers:
            worker.cancel()

        # Wait for workers to finish
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

        logger.info("Queue stopped")

    async def enqueue(
        self,
        handler: Callable[..., Awaitable[Any]],
        *args,
        priority: Priority = Priority.NORMAL,
        request_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Enqueue request for processing.

        Args:
            handler: Async handler function
            *args: Handler positional arguments
            priority: Request priority
            request_id: Optional custom request ID
            correlation_id: Optional correlation ID
            **kwargs: Handler keyword arguments

        Returns:
            Request ID

        Example:
            >>> async def process(x):
            ...     return x * 2
            >>> queue = RequestQueue()
            >>> req_id = await queue.enqueue(process, 5, priority=Priority.HIGH)
        """
        if request_id is None:
            request_id = f"req-{int(time.time() * 1000)}"

        request = QueuedRequest(
            priority=priority,
            request_id=request_id,
            handler=handler,
            args=args,
            kwargs=kwargs,
            correlation_id=correlation_id,
        )

        await self._queue.put(request)
        logger.debug(f"Request enqueued: {request_id} (priority={priority.name})")

        return request_id

    async def _worker(self, worker_id: int) -> None:
        """
        Worker coroutine that processes queued requests.

        Args:
            worker_id: Worker identifier
        """
        logger.info(f"Worker {worker_id} started")

        while self._running:
            try:
                # Get request from queue (blocks if empty)
                request = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=1.0
                )
            except asyncio.TimeoutError:
                continue

            # Process request
            await self._process_request(request, worker_id)

        logger.info(f"Worker {worker_id} stopped")

    async def _process_request(self, request: QueuedRequest, worker_id: int) -> None:
        """
        Process a single request.

        Args:
            request: Queued request
            worker_id: Worker identifier
        """
        # Apply rate limiting
        if self._rate_limiter:
            await self._rate_limiter.acquire()

        # Calculate wait time
        wait_time = time.time() - request.queued_at
        self._wait_times.append(wait_time)

        logger.debug(
            f"Worker {worker_id} processing {request.request_id} "
            f"(waited {wait_time:.3f}s)"
        )

        start_time = time.time()

        try:
            # Execute handler
            await request.handler(*request.args, **request.kwargs)

            # Update metrics
            self._processed_count += 1
            duration = time.time() - start_time

            logger.debug(
                f"Request {request.request_id} completed "
                f"(duration={duration:.3f}s)"
            )

        except Exception as e:
            self._error_count += 1
            logger.error(
                f"Request {request.request_id} failed: {e}",
                exc_info=True
            )

        finally:
            self._queue.task_done()

    def size(self) -> int:
        """
        Get current queue size.

        Returns:
            Number of pending requests

        Example:
            >>> queue = RequestQueue()
            >>> print(queue.size())
        """
        return self._queue.qsize()

    def metrics(self) -> Dict[str, Any]:
        """
        Get queue metrics.

        Returns:
            Dictionary with queue statistics

        Example:
            >>> queue = RequestQueue()
            >>> metrics = queue.metrics()
            >>> print(metrics["processing_rate"])
        """
        if not self._start_time:
            return {
                "queue_size": 0,
                "processed_count": 0,
                "error_count": 0,
                "processing_rate": 0.0,
                "avg_wait_time": 0.0,
                "max_wait_time": 0.0,
            }

        uptime = time.time() - self._start_time
        processing_rate = self._processed_count / uptime if uptime > 0 else 0.0

        avg_wait_time = 0.0
        max_wait_time = 0.0
        if self._wait_times:
            avg_wait_time = sum(self._wait_times) / len(self._wait_times)
            max_wait_time = max(self._wait_times)

        return {
            "queue_size": self.size(),
            "processed_count": self._processed_count,
            "error_count": self._error_count,
            "processing_rate": round(processing_rate, 2),
            "avg_wait_time": round(avg_wait_time, 3),
            "max_wait_time": round(max_wait_time, 3),
            "uptime_seconds": round(uptime, 2),
        }


# Global request queue instance
_request_queue: Optional[RequestQueue] = None


async def get_request_queue(
    max_workers: int = 5,
    rate_limit: Optional[tuple[int, float]] = None
) -> RequestQueue:
    """
    Get global request queue instance.

    Args:
        max_workers: Maximum concurrent workers (only used on first call)
        rate_limit: Optional (max_requests, window_seconds) tuple

    Returns:
        RequestQueue instance

    Example:
        >>> queue = await get_request_queue(max_workers=5)
        >>> await queue.enqueue(handler)
    """
    global _request_queue
    if _request_queue is None:
        _request_queue = RequestQueue(max_workers=max_workers, rate_limit=rate_limit)
        await _request_queue.start()
    return _request_queue
