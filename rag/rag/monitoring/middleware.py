"""
Middleware for automatic request tracking and metric collection.

Automatically tracks all FastAPI requests and records metrics:
- Request latency
- Request counts
- Error rates
- Endpoint-specific metrics

Integrates with PerformanceTracker for seamless monitoring.
"""

import time
import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from ..core.logger import get_logger
from .performance_tracker import PerformanceTracker

logger = get_logger(__name__)


class MetricsMiddleware(BaseHTTPMiddleware):
    """
    Middleware for automatic request metrics collection.

    Tracks every HTTP request:
    - Start time
    - End time
    - Duration
    - Status code
    - Endpoint
    - Errors

    Example:
        >>> from fastapi import FastAPI
        >>> from rag.monitoring import MetricsMiddleware, PerformanceTracker
        >>>
        >>> app = FastAPI()
        >>> tracker = PerformanceTracker(metrics_collector)
        >>> app.add_middleware(MetricsMiddleware, performance_tracker=tracker)
    """

    def __init__(self, app: ASGIApp, performance_tracker: PerformanceTracker):
        """
        Initialize metrics middleware.

        Args:
            app: FastAPI application
            performance_tracker: Performance tracker instance
        """
        super().__init__(app)
        self.tracker = performance_tracker

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and track metrics.

        Args:
            request: Incoming request
            call_next: Next middleware/endpoint

        Returns:
            Response from endpoint
        """
        # Generate unique query ID
        query_id = str(uuid.uuid4())
        request.state.query_id = query_id

        # Get endpoint path
        endpoint = f"{request.method} {request.url.path}"

        # Start tracking
        self.tracker.start_query(query_id, endpoint)

        # Process request
        try:
            response = await call_next(request)

            # Record success
            status = "success" if response.status_code < 400 else "error"
            error = None if status == "success" else f"HTTP {response.status_code}"

            self.tracker.end_query(query_id, status=status, error=error)

            # Add query ID to response headers
            response.headers["X-Query-ID"] = query_id

            return response

        except Exception as e:
            # Record error
            self.tracker.end_query(query_id, status="error", error=str(e))
            raise
