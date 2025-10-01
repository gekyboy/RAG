"""
Unit tests for structured logging system.

Tests correlation ID tracking, structured logging, and log formatting.
"""

import pytest
import json
import tempfile
from pathlib import Path

from rag.core.logging_system import (
    get_structured_logger,
    CorrelationContext,
    get_current_correlation_id,
    log_conversation,
    StructuredFormatter,
)


class TestStructuredLogger:
    """Test StructuredLogger class."""

    def test_logger_creation(self):
        """Test creating structured logger."""
        logger = get_structured_logger("test.module")
        assert logger is not None
        assert logger.logger.name == "test.module"

    def test_logging_methods(self):
        """Test all logging methods exist and work."""
        logger = get_structured_logger("test.logging")

        # Should not raise exceptions
        logger.debug("Debug message")
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")
        logger.critical("Critical message")

    def test_logging_with_extra_fields(self):
        """Test logging with extra fields."""
        logger = get_structured_logger("test.extra")

        # Should not raise exceptions
        logger.info("Test message", extra_fields={"key": "value", "number": 42})


class TestCorrelationContext:
    """Test CorrelationContext functionality."""

    def test_context_manager(self):
        """Test correlation context manager."""
        # No correlation ID set initially
        assert get_current_correlation_id() is None

        # Set correlation ID via context
        with CorrelationContext("test-corr-123") as corr_id:
            assert corr_id == "test-corr-123"
            assert get_current_correlation_id() == "test-corr-123"

        # Correlation ID cleared after context
        assert get_current_correlation_id() is None

    def test_auto_generated_correlation_id(self):
        """Test auto-generated correlation ID."""
        with CorrelationContext() as corr_id:
            assert corr_id is not None
            assert corr_id.startswith("corr-")
            assert get_current_correlation_id() == corr_id

    def test_nested_contexts(self):
        """Test nested correlation contexts."""
        with CorrelationContext("outer") as outer_id:
            assert get_current_correlation_id() == "outer"

            with CorrelationContext("inner") as inner_id:
                assert get_current_correlation_id() == "inner"

            # Outer ID restored
            assert get_current_correlation_id() == "outer"

        assert get_current_correlation_id() is None


class TestStructuredFormatter:
    """Test StructuredFormatter for JSON logging."""

    def test_json_formatting(self):
        """Test that logs are formatted as valid JSON."""
        import logging

        formatter = StructuredFormatter()

        # Create a log record
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        # Format record
        formatted = formatter.format(record)

        # Should be valid JSON
        log_entry = json.loads(formatted)

        # Check required fields
        assert "timestamp" in log_entry
        assert "level" in log_entry
        assert "module" in log_entry
        assert "message" in log_entry
        assert log_entry["level"] == "INFO"
        assert log_entry["message"] == "Test message"

    def test_json_formatting_with_correlation_id(self):
        """Test JSON formatting includes correlation ID."""
        import logging

        formatter = StructuredFormatter()

        with CorrelationContext("test-123"):
            record = logging.LogRecord(
                name="test",
                level=logging.INFO,
                pathname="",
                lineno=0,
                msg="Test message",
                args=(),
                exc_info=None,
            )

            formatted = formatter.format(record)
            log_entry = json.loads(formatted)

            assert log_entry["correlation_id"] == "test-123"


class TestLogConversation:
    """Test conversation logging functionality."""

    def test_log_conversation(self):
        """Test logging a conversation."""
        # Should not raise exceptions
        log_conversation(
            question="What is X?",
            answer="X is Y",
            contexts=[{"content": "Context 1"}, {"content": "Context 2"}],
            metadata={"num_contexts": 2},
            session_id="sess-123",
        )

    def test_log_conversation_with_correlation_id(self):
        """Test conversation logging with correlation ID."""
        with CorrelationContext("conv-456"):
            log_conversation(
                question="Test question",
                answer="Test answer",
                contexts=[],
                metadata={},
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
