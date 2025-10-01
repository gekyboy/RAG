"""
Structured logging system with correlation IDs and JSON logging.

Extends the existing logger.py to provide:
- Correlation ID tracking for request tracing
- Structured JSON logging with timestamps and extra fields
- Integration with log storage for queryable logs
- Conversation-specific logging
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from contextvars import ContextVar
from pathlib import Path

from .logger import get_logger

# Context variable for correlation ID tracking
_correlation_id: ContextVar[Optional[str]] = ContextVar("correlation_id", default=None)


class StructuredFormatter(logging.Formatter):
    """
    JSON formatter for structured logging.

    Outputs logs as JSON with consistent structure including:
    - timestamp
    - level
    - module
    - correlation_id
    - message
    - extra fields
    """

    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record as JSON.

        Args:
            record: Log record to format

        Returns:
            JSON-formatted log string
        """
        # Build base log entry
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "module": record.name,
            "message": record.getMessage(),
            "correlation_id": _correlation_id.get(),
        }

        # Add extra fields if present
        if hasattr(record, "extra_fields") and record.extra_fields:
            log_entry["extra"] = record.extra_fields

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Add stack info if present
        if hasattr(record, "stack_info") and record.stack_info:
            log_entry["stack_info"] = record.stack_info

        return json.dumps(log_entry, ensure_ascii=False)


class StructuredLogger:
    """
    Wrapper for standard logger with structured logging capabilities.

    Provides methods for logging with correlation IDs and extra fields,
    and supports conversation logging.

    Example:
        >>> logger = get_structured_logger(__name__)
        >>> with logger.correlation_context("req-123"):
        ...     logger.info("Processing request", extra_fields={"user_id": "user-456"})
    """

    def __init__(self, name: str):
        """
        Initialize structured logger.

        Args:
            name: Logger name (usually __name__)
        """
        self.logger = get_logger(name)
        self._setup_json_handler()

    def _setup_json_handler(self) -> None:
        """Setup JSON file handler for structured logging."""
        # Create logs directory
        log_dir = Path("logs/structured")
        log_dir.mkdir(parents=True, exist_ok=True)

        # Add JSON handler if not already present
        json_log_file = log_dir / "rag_structured.jsonl"

        # Check if handler already exists
        for handler in self.logger.handlers:
            if hasattr(handler, "baseFilename") and handler.baseFilename == str(json_log_file):
                return

        # Create new JSON handler
        json_handler = logging.FileHandler(json_log_file, encoding="utf-8")
        json_handler.setFormatter(StructuredFormatter())
        self.logger.addHandler(json_handler)

    def _log(
        self,
        level: int,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """
        Internal log method with extra fields support.

        Args:
            level: Log level
            message: Log message
            extra_fields: Extra fields to include in JSON log
            **kwargs: Additional logging arguments
        """
        # Prepare extra fields
        if extra_fields:
            kwargs["extra"] = {"extra_fields": extra_fields}

        self.logger.log(level, message, **kwargs)

    def debug(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log debug message with optional extra fields."""
        self._log(logging.DEBUG, message, extra_fields, **kwargs)

    def info(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log info message with optional extra fields."""
        self._log(logging.INFO, message, extra_fields, **kwargs)

    def warning(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log warning message with optional extra fields."""
        self._log(logging.WARNING, message, extra_fields, **kwargs)

    def error(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log error message with optional extra fields."""
        self._log(logging.ERROR, message, extra_fields, **kwargs)

    def critical(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log critical message with optional extra fields."""
        self._log(logging.CRITICAL, message, extra_fields, **kwargs)

    def exception(
        self,
        message: str,
        extra_fields: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Log exception with traceback and optional extra fields."""
        kwargs["exc_info"] = True
        self._log(logging.ERROR, message, extra_fields, **kwargs)

    @staticmethod
    def correlation_context(correlation_id: Optional[str] = None):
        """
        Context manager for correlation ID tracking.

        Args:
            correlation_id: Correlation ID (auto-generated if None)

        Returns:
            Context manager that sets correlation ID

        Example:
            >>> logger = get_structured_logger(__name__)
            >>> with logger.correlation_context("req-123"):
            ...     logger.info("Processing request")
        """
        return CorrelationContext(correlation_id)


class CorrelationContext:
    """
    Context manager for correlation ID tracking.

    Sets and clears correlation ID in context variable for request tracing.
    """

    def __init__(self, correlation_id: Optional[str] = None):
        """
        Initialize correlation context.

        Args:
            correlation_id: Correlation ID (auto-generated if None)
        """
        self.correlation_id = correlation_id or f"corr-{uuid.uuid4().hex[:16]}"
        self.token = None

    def __enter__(self) -> str:
        """
        Enter context and set correlation ID.

        Returns:
            Correlation ID
        """
        self.token = _correlation_id.set(self.correlation_id)
        return self.correlation_id

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context and clear correlation ID."""
        if self.token is not None:
            _correlation_id.reset(self.token)
        return False


def get_structured_logger(name: str) -> StructuredLogger:
    """
    Get structured logger instance.

    Args:
        name: Logger name (usually __name__)

    Returns:
        StructuredLogger instance

    Example:
        >>> logger = get_structured_logger(__name__)
        >>> logger.info("Message", extra_fields={"key": "value"})
    """
    return StructuredLogger(name)


def get_current_correlation_id() -> Optional[str]:
    """
    Get current correlation ID from context.

    Returns:
        Current correlation ID or None

    Example:
        >>> with StructuredLogger.correlation_context("req-123"):
        ...     corr_id = get_current_correlation_id()
        ...     print(corr_id)  # "req-123"
    """
    return _correlation_id.get()


def log_conversation(
    question: str,
    answer: str,
    contexts: list,
    metadata: Dict[str, Any],
    session_id: Optional[str] = None,
) -> None:
    """
    Log conversation interaction with full context.

    This is a convenience function for logging RAG query/answer pairs
    with associated contexts and metadata.

    Args:
        question: User question
        answer: Generated answer
        contexts: Retrieved contexts
        metadata: Query metadata
        session_id: Optional session ID

    Example:
        >>> log_conversation(
        ...     question="What is X?",
        ...     answer="X is...",
        ...     contexts=[...],
        ...     metadata={"num_contexts": 5},
        ...     session_id="sess-123"
        ... )
    """
    logger = get_structured_logger("rag.conversation")

    extra_fields = {
        "event_type": "conversation",
        "session_id": session_id,
        "question": question,
        "answer": answer,
        "num_contexts": len(contexts),
        "metadata": metadata,
    }

    logger.info(
        f"Conversation logged: {question[:50]}...",
        extra_fields=extra_fields
    )
