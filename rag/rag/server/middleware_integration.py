"""
Enhanced middleware with correlation ID tracking and structured logging.

This file provides an updated version of RequestLoggingMiddleware
that integrates the new logging_system and log_storage modules.

To use: Replace the RequestLoggingMiddleware class in middleware.py
"""

import time
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..core.logger import get_logger
from ..core.logging_system import get_structured_logger, CorrelationContext
from ..core.log_storage import get_log_storage

logger = get_logger(__name__)
structured_logger = get_structured_logger(__name__)


class EnhancedRequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Enhanced middleware for logging all HTTP requests and responses.

    Features:
    - Correlation ID tracking for request tracing
    - Structured JSON logging
    - SQLite log storage for queryable logs
    - Performance metrics
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and log details with correlation ID.

        Args:
            request: Incoming request
            call_next: Next middleware/endpoint

        Returns:
            Response from endpoint
        """
        # Get or generate correlation ID
        correlation_id = request.headers.get("X-Correlation-ID")

        # Use correlation context for structured logging
        with CorrelationContext(correlation_id) as corr_id:
            # Start timer
            start_time = time.time()

            # Get request details
            method = request.method
            path = request.url.path
            client = request.client.host if request.client else "unknown"

            # Skip logging for health checks to reduce noise
            if path != "/health":
                logger.info(f"Request: {method} {path} from {client}")
                structured_logger.info(
                    f"Request received: {method} {path}",
                    extra_fields={
                        "method": method,
                        "path": path,
                        "client": client,
                        "correlation_id": corr_id,
                    }
                )

            try:
                # Store correlation ID in request state
                request.state.correlation_id = corr_id

                # Process request
                response = await call_next(request)

                # Calculate duration
                duration = time.time() - start_time

                # Log response
                if path != "/health":
                    logger.info(
                        f"Response: {method} {path} "
                        f"status={response.status_code} "
                        f"duration={duration:.3f}s"
                    )
                    structured_logger.info(
                        f"Request completed: {method} {path}",
                        extra_fields={
                            "method": method,
                            "path": path,
                            "status_code": response.status_code,
                            "duration_ms": int(duration * 1000),
                        }
                    )

                    # Store request log in database
                    try:
                        log_storage = get_log_storage()
                        log_storage.store_log(
                            level="INFO",
                            module="api.request",
                            message=f"{method} {path} - {response.status_code}",
                            correlation_id=corr_id,
                            extra_data={
                                "method": method,
                                "path": path,
                                "status_code": response.status_code,
                                "duration_ms": int(duration * 1000),
                                "client": client,
                            }
                        )
                    except Exception as log_err:
                        logger.warning(f"Failed to store request log: {log_err}")

                # Add custom headers
                response.headers["X-Process-Time"] = str(duration)
                response.headers["X-Correlation-ID"] = corr_id

                return response

            except Exception as e:
                # Log error
                duration = time.time() - start_time
                logger.error(
                    f"Error: {method} {path} "
                    f"error={type(e).__name__}: {str(e)} "
                    f"duration={duration:.3f}s",
                    exc_info=True
                )
                structured_logger.error(
                    f"Request failed: {method} {path}",
                    extra_fields={
                        "method": method,
                        "path": path,
                        "error": str(e),
                        "error_type": type(e).__name__,
                        "duration_ms": int(duration * 1000),
                    }
                )
                raise
