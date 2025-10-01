"""
Unit tests for session management.

Tests Session and SessionManager classes.
"""

import pytest
import time
from datetime import datetime, timedelta

from rag.core.session import (
    Message,
    Session,
    SessionManager,
    get_session_manager,
)


class TestMessage:
    """Test Message class."""

    def test_message_creation(self):
        """Test creating a message."""
        msg = Message(role="user", content="Hello!")
        assert msg.role == "user"
        assert msg.content == "Hello!"
        assert msg.timestamp is not None

    def test_message_to_dict(self):
        """Test converting message to dictionary."""
        msg = Message(role="assistant", content="Hi!", metadata={"key": "value"})
        msg_dict = msg.to_dict()

        assert msg_dict["role"] == "assistant"
        assert msg_dict["content"] == "Hi!"
        assert msg_dict["metadata"]["key"] == "value"


class TestSession:
    """Test Session class."""

    def test_session_creation(self):
        """Test creating a session."""
        session = Session()
        assert session.session_id is not None
        assert session.session_id.startswith("sess-")
        assert session.active is True
        assert len(session.messages) == 0

    def test_add_message(self):
        """Test adding messages to session."""
        session = Session()

        msg = session.add_message("user", "Hello!")
        assert len(session.messages) == 1
        assert msg.role == "user"
        assert msg.content == "Hello!"

    def test_get_messages(self):
        """Test getting messages from session."""
        session = Session()

        session.add_message("user", "Question 1")
        session.add_message("assistant", "Answer 1")
        session.add_message("user", "Question 2")

        # Get all messages
        all_msgs = session.get_messages()
        assert len(all_msgs) == 3

        # Get only user messages
        user_msgs = session.get_messages(role="user")
        assert len(user_msgs) == 2
        assert all(m.role == "user" for m in user_msgs)

        # Get limited messages
        limited = session.get_messages(limit=2)
        assert len(limited) == 2

    def test_get_context(self):
        """Test getting conversation context for LLM."""
        session = Session()

        session.add_message("user", "Q1")
        session.add_message("assistant", "A1")
        session.add_message("user", "Q2")

        context = session.get_context(max_messages=2)
        assert len(context) == 2
        assert context[0]["role"] == "assistant"
        assert context[1]["role"] == "user"

    def test_clear_messages(self):
        """Test clearing messages."""
        session = Session()

        session.add_message("user", "Message 1")
        session.add_message("user", "Message 2")
        assert len(session.messages) == 2

        count = session.clear_messages()
        assert count == 2
        assert len(session.messages) == 0

    def test_session_to_dict(self):
        """Test converting session to dictionary."""
        session = Session(metadata={"user_id": "user-123"})
        session.add_message("user", "Hello!")

        session_dict = session.to_dict()

        assert session_dict["session_id"] == session.session_id
        assert session_dict["active"] is True
        assert len(session_dict["messages"]) == 1
        assert session_dict["metadata"]["user_id"] == "user-123"

    def test_session_expiration(self):
        """Test session expiration check."""
        session = Session()

        # Not expired (just created)
        assert session.is_expired(timeout_minutes=30) is False

        # Simulate old session by modifying last_activity
        old_time = (datetime.utcnow() - timedelta(minutes=31)).isoformat() + "Z"
        session.last_activity = old_time

        assert session.is_expired(timeout_minutes=30) is True


class TestSessionManager:
    """Test SessionManager class."""

    @pytest.fixture
    def manager(self):
        """Create fresh session manager for each test."""
        return SessionManager(session_timeout_minutes=30)

    def test_create_session(self, manager):
        """Test creating a session."""
        session = manager.create_session(metadata={"user_id": "user-123"})

        assert session is not None
        assert session.metadata["user_id"] == "user-123"
        assert manager.get_session(session.session_id) == session

    def test_get_session(self, manager):
        """Test getting a session."""
        session = manager.create_session()
        session_id = session.session_id

        # Retrieve session
        retrieved = manager.get_session(session_id)
        assert retrieved == session

        # Non-existent session
        assert manager.get_session("nonexistent") is None

    def test_update_session(self, manager):
        """Test updating session metadata."""
        session = manager.create_session(metadata={"key1": "value1"})

        updated = manager.update_session(session.session_id, metadata={"key2": "value2"})
        assert updated.metadata["key1"] == "value1"
        assert updated.metadata["key2"] == "value2"

    def test_delete_session(self, manager):
        """Test deleting a session."""
        session = manager.create_session()
        session_id = session.session_id

        # Delete session
        assert manager.delete_session(session_id) is True
        assert manager.get_session(session_id) is None

        # Delete non-existent
        assert manager.delete_session("nonexistent") is False

    def test_add_message(self, manager):
        """Test adding message to session."""
        session = manager.create_session()

        msg = manager.add_message(session.session_id, "user", "Hello!")
        assert msg is not None
        assert msg.content == "Hello!"

        # Verify message was added
        retrieved_session = manager.get_session(session.session_id)
        assert len(retrieved_session.messages) == 1

    def test_get_messages(self, manager):
        """Test getting messages from session."""
        session = manager.create_session()

        manager.add_message(session.session_id, "user", "Q1")
        manager.add_message(session.session_id, "assistant", "A1")

        messages = manager.get_messages(session.session_id)
        assert len(messages) == 2

    def test_get_context(self, manager):
        """Test getting conversation context."""
        session = manager.create_session()

        manager.add_message(session.session_id, "user", "Q1")
        manager.add_message(session.session_id, "assistant", "A1")

        context = manager.get_context(session.session_id, max_messages=2)
        assert len(context) == 2

    def test_list_sessions(self, manager):
        """Test listing sessions."""
        manager.create_session()
        manager.create_session()

        sessions = manager.list_sessions()
        assert len(sessions) == 2

    def test_cleanup_expired_sessions(self, manager):
        """Test cleaning up expired sessions."""
        # Create session with short timeout
        short_timeout_manager = SessionManager(session_timeout_minutes=0)

        session = short_timeout_manager.create_session()
        session_id = session.session_id

        # Simulate old session
        old_time = (datetime.utcnow() - timedelta(minutes=1)).isoformat() + "Z"
        session.last_activity = old_time

        # Cleanup
        removed = short_timeout_manager.cleanup_expired_sessions()
        assert removed == 1
        assert short_timeout_manager.get_session(session_id) is None

    def test_stats(self, manager):
        """Test session statistics."""
        session1 = manager.create_session()
        session2 = manager.create_session()

        manager.add_message(session1.session_id, "user", "Q1")
        manager.add_message(session2.session_id, "user", "Q2")
        manager.add_message(session2.session_id, "assistant", "A2")

        stats = manager.stats()
        assert stats["total_sessions"] == 2
        assert stats["active_sessions"] == 2
        assert stats["total_messages"] == 3


class TestGlobalSessionManager:
    """Test global session manager instance."""

    def test_get_session_manager(self):
        """Test getting global session manager."""
        manager1 = get_session_manager()
        manager2 = get_session_manager()

        assert manager1 is manager2  # Singleton


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
