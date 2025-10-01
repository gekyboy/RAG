"""
Middleware configuration for FastAPI application.
"""

import time
import os
from typing import Callable
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from ..core.logger import get_logger

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for logging all HTTP requests and responses.

    Logs request method, path, duration, and status code.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and log details.

        Args:
            request: Incoming request
            call_next: Next middleware/endpoint

        Returns:
            Response from endpoint
        """
        # Start timer
        start_time = time.time()

        # Get request details
        method = request.method
        path = request.url.path
        client = request.client.host if request.client else "unknown"

        # Skip logging for health checks to reduce noise
        if path != "/health":
            logger.info(f"Request: {method} {path} from {client}")

        try:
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

            # Add custom headers
            response.headers["X-Process-Time"] = str(duration)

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
            raise


def setup_middleware(app: FastAPI) -> None:
    """
    Setup middleware for FastAPI application.

    Configures:
    - CORS for cross-origin requests
    - Request logging
    - GZip compression

    Args:
        app: FastAPI application instance
    """
    # CORS configuration
    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Process-Time"],  # Expose custom headers
    )

    # Request logging middleware
    app.add_middleware(RequestLoggingMiddleware)

    # GZip compression for responses
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    logger.info(f"Middleware configured - CORS origins: {cors_origins}")
