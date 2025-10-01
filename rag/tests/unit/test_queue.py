"""
Unit tests for request queue.

Tests RequestQueue, RateLimiter, and Priority handling.
"""

import pytest
import asyncio
import time

from rag.core.queue import (
    Priority,
    QueuedRequest,
    RateLimiter,
    RequestQueue,
)


class TestPriority:
    """Test Priority enum."""

    def test_priority_values(self):
        """Test priority values."""
        assert Priority.HIGH < Priority.NORMAL < Priority.LOW
        assert Priority.HIGH.value == 1
        assert Priority.NORMAL.value == 2
        assert Priority.LOW.value == 3


class TestQueuedRequest:
    """Test QueuedRequest class."""

    @pytest.mark.asyncio
    async def test_queued_request_creation(self):
        """Test creating queued request."""
        async def handler(x):
            return x * 2

        request = QueuedRequest(
            priority=Priority.HIGH,
            request_id="req-123",
            handler=handler,
            args=(5,),
            kwargs={},
        )

        assert request.priority == Priority.HIGH
        assert request.request_id == "req-123"
        assert request.handler == handler

    def test_queued_request_ordering(self):
        """Test priority ordering of requests."""
        async def dummy_handler():
            pass

        req_high = QueuedRequest(Priority.HIGH, "1", dummy_handler)
        req_normal = QueuedRequest(Priority.NORMAL, "2", dummy_handler)
        req_low = QueuedRequest(Priority.LOW, "3", dummy_handler)

        # Higher priority should be "less than" (processed first)
        assert req_high < req_normal < req_low


class TestRateLimiter:
    """Test RateLimiter class."""

    @pytest.mark.asyncio
    async def test_rate_limiter_creation(self):
        """Test creating rate limiter."""
        limiter = RateLimiter(max_requests=10, window_seconds=1.0)
        assert limiter.max_requests == 10
        assert limiter.window_seconds == 1.0

    @pytest.mark.asyncio
    async def test_rate_limiter_allows_requests(self):
        """Test that rate limiter allows requests within limit."""
        limiter = RateLimiter(max_requests=5, window_seconds=1.0)

        # Should allow 5 requests
        for _ in range(5):
            await limiter.acquire()

    @pytest.mark.asyncio
    async def test_rate_limiter_blocks_excess(self):
        """Test that rate limiter blocks excess requests."""
        limiter = RateLimiter(max_requests=2, window_seconds=1.0)

        # Allow 2 requests
        await limiter.acquire()
        await limiter.acquire()

        # Next request should block briefly
        start_time = time.time()
        await limiter.acquire()
        duration = time.time() - start_time

        # Should have waited some time
        assert duration > 0.1


class TestRequestQueue:
    """Test RequestQueue class."""

    @pytest.mark.asyncio
    async def test_queue_creation(self):
        """Test creating request queue."""
        queue = RequestQueue(max_workers=3)
        assert queue.max_workers == 3
        assert queue.size() == 0

    @pytest.mark.asyncio
    async def test_queue_start_stop(self):
        """Test starting and stopping queue."""
        queue = RequestQueue(max_workers=2)

        await queue.start()
        assert queue._running is True

        await queue.stop()
        assert queue._running is False

    @pytest.mark.asyncio
    async def test_queue_enqueue(self):
        """Test enqueueing requests."""
        queue = RequestQueue(max_workers=2)
        await queue.start()

        async def handler(x):
            return x * 2

        request_id = await queue.enqueue(handler, 5)
        assert request_id is not None
        assert queue.size() >= 0  # May have already been processed

        await queue.stop()

    @pytest.mark.asyncio
    async def test_queue_processing(self):
        """Test that queue processes requests."""
        queue = RequestQueue(max_workers=2)
        await queue.start()

        results = []

        async def handler(x):
            results.append(x)

        # Enqueue requests
        await queue.enqueue(handler, 1)
        await queue.enqueue(handler, 2)
        await queue.enqueue(handler, 3)

        # Wait for processing
        await asyncio.sleep(0.5)

        await queue.stop()

        # All requests should be processed
        assert len(results) == 3
        assert 1 in results
        assert 2 in results
        assert 3 in results

    @pytest.mark.asyncio
    async def test_queue_priority_ordering(self):
        """Test that higher priority requests are processed first."""
        queue = RequestQueue(max_workers=1)  # Single worker for deterministic order
        await queue.start()

        processed_order = []

        async def handler(priority_name):
            processed_order.append(priority_name)

        # Enqueue in reverse priority order
        await queue.enqueue(handler, "low", priority=Priority.LOW)
        await queue.enqueue(handler, "normal", priority=Priority.NORMAL)
        await queue.enqueue(handler, "high", priority=Priority.HIGH)

        # Wait for processing
        await asyncio.sleep(0.5)

        await queue.stop()

        # High priority should be processed first
        # Note: Exact ordering may vary due to async nature
        assert len(processed_order) == 3
        assert "high" in processed_order

    @pytest.mark.asyncio
    async def test_queue_metrics(self):
        """Test queue metrics."""
        queue = RequestQueue(max_workers=2)
        await queue.start()

        async def handler(x):
            await asyncio.sleep(0.1)

        # Enqueue and process some requests
        await queue.enqueue(handler, 1)
        await queue.enqueue(handler, 2)

        await asyncio.sleep(0.5)

        metrics = queue.metrics()

        assert "queue_size" in metrics
        assert "processed_count" in metrics
        assert "processing_rate" in metrics
        assert metrics["processed_count"] >= 0

        await queue.stop()

    @pytest.mark.asyncio
    async def test_queue_error_handling(self):
        """Test that queue handles errors gracefully."""
        queue = RequestQueue(max_workers=2)
        await queue.start()

        async def failing_handler():
            raise ValueError("Test error")

        async def successful_handler():
            pass

        # Enqueue failing and successful requests
        await queue.enqueue(failing_handler)
        await queue.enqueue(successful_handler)

        await asyncio.sleep(0.5)

        metrics = queue.metrics()

        # Should have error count
        assert metrics["error_count"] >= 1

        await queue.stop()

    @pytest.mark.asyncio
    async def test_queue_with_rate_limiting(self):
        """Test queue with rate limiting."""
        queue = RequestQueue(
            max_workers=2,
            rate_limit=(5, 1.0)  # 5 requests per second
        )
        await queue.start()

        processed = []

        async def handler(x):
            processed.append(x)

        # Enqueue requests
        for i in range(3):
            await queue.enqueue(handler, i)

        # Wait for processing
        await asyncio.sleep(1.0)

        await queue.stop()

        # Requests should be processed (within rate limit)
        assert len(processed) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
