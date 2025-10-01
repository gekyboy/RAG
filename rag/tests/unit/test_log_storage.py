"""
Unit tests for log storage.

Tests SQLite-based storage for logs and conversations.
"""

import pytest
import tempfile
import time
from pathlib import Path
from datetime import datetime

from rag.core.log_storage import LogStorage, get_log_storage


class TestLogStorage:
    """Test LogStorage class."""

    @pytest.fixture
    def temp_db(self):
        """Create temporary database for testing."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        yield db_path
        # Cleanup
        Path(db_path).unlink(missing_ok=True)

    def test_storage_creation(self, temp_db):
        """Test creating log storage."""
        storage = LogStorage(temp_db)
        assert Path(temp_db).exists()

    def test_store_log(self, temp_db):
        """Test storing log entries."""
        storage = LogStorage(temp_db)

        log_id = storage.store_log(
            level="INFO",
            module="test.module",
            message="Test message",
            correlation_id="corr-123",
            extra_data={"key": "value"},
        )

        assert log_id > 0

    def test_get_logs(self, temp_db):
        """Test retrieving logs."""
        storage = LogStorage(temp_db)

        # Store some logs
        storage.store_log("INFO", "module1", "Message 1", "corr-1")
        storage.store_log("ERROR", "module2", "Message 2", "corr-2")
        storage.store_log("INFO", "module1", "Message 3", "corr-1")

        # Get all logs
        all_logs = storage.get_logs(limit=10)
        assert len(all_logs) == 3

        # Filter by level
        error_logs = storage.get_logs(level="ERROR")
        assert len(error_logs) == 1
        assert error_logs[0]["level"] == "ERROR"

        # Filter by module
        module1_logs = storage.get_logs(module="module1")
        assert len(module1_logs) == 2

        # Filter by correlation ID
        corr1_logs = storage.get_logs(correlation_id="corr-1")
        assert len(corr1_logs) == 2

    def test_store_conversation(self, temp_db):
        """Test storing conversations."""
        storage = LogStorage(temp_db)

        conv_id = storage.store_conversation(
            question="What is X?",
            answer="X is Y",
            contexts=[{"content": "Context 1"}],
            metadata={"num_contexts": 1},
            session_id="sess-123",
            correlation_id="corr-456",
            quality_score=0.85,
            duration_ms=150,
        )

        assert conv_id > 0

    def test_get_conversations(self, temp_db):
        """Test retrieving conversations."""
        storage = LogStorage(temp_db)

        # Store conversations
        storage.store_conversation(
            question="Q1",
            answer="A1",
            contexts=[],
            metadata={},
            session_id="sess-1",
        )
        storage.store_conversation(
            question="Q2",
            answer="A2",
            contexts=[],
            metadata={},
            session_id="sess-2",
        )
        storage.store_conversation(
            question="Q3",
            answer="A3",
            contexts=[],
            metadata={},
            session_id="sess-1",
        )

        # Get all conversations
        all_convs = storage.get_conversations(limit=10)
        assert len(all_convs) == 3

        # Filter by session
        sess1_convs = storage.get_conversations(session_id="sess-1")
        assert len(sess1_convs) == 2
        assert all(c["session_id"] == "sess-1" for c in sess1_convs)

    def test_get_conversation_analytics(self, temp_db):
        """Test conversation analytics."""
        storage = LogStorage(temp_db)

        # Store conversations with metrics
        storage.store_conversation(
            question="Q1",
            answer="A1",
            contexts=[],
            metadata={},
            quality_score=0.8,
            duration_ms=100,
        )
        storage.store_conversation(
            question="Q2",
            answer="A2",
            contexts=[],
            metadata={},
            quality_score=0.9,
            duration_ms=200,
        )

        analytics = storage.get_conversation_analytics()

        assert analytics["total_conversations"] == 2
        assert 0.8 <= analytics["avg_quality_score"] <= 0.9
        assert 100 <= analytics["avg_duration_ms"] <= 200

    def test_clear_old_logs(self, temp_db):
        """Test clearing old logs."""
        storage = LogStorage(temp_db)

        # Store some logs
        storage.store_log("INFO", "module", "Message 1")
        storage.store_log("INFO", "module", "Message 2")

        # Clear (won't actually delete recent logs in this test)
        deleted = storage.clear_old_logs(days=30)

        # Should be 0 since logs are recent
        assert deleted == 0

    def test_log_pagination(self, temp_db):
        """Test log pagination."""
        storage = LogStorage(temp_db)

        # Store 10 logs
        for i in range(10):
            storage.store_log("INFO", "module", f"Message {i}")

        # Get first page
        page1 = storage.get_logs(limit=5, offset=0)
        assert len(page1) == 5

        # Get second page
        page2 = storage.get_logs(limit=5, offset=5)
        assert len(page2) == 5

        # Ensure different results
        assert page1[0]["id"] != page2[0]["id"]


class TestGlobalLogStorage:
    """Test global log storage instance."""

    def test_get_log_storage(self):
        """Test getting global log storage."""
        storage1 = get_log_storage()
        storage2 = get_log_storage()

        assert storage1 is storage2  # Singleton


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
