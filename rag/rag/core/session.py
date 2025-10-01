"""
Session management for conversation context.

Provides session storage and management for:
- Multi-turn conversations
- User context tracking
- Message history
- Session metadata
"""

import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

from .logger import get_logger

logger = get_logger(__name__)


@dataclass
class Message:
    """
    Single message in a conversation.

    Attributes:
        role: Message role (user/assistant/system)
        content: Message content
        timestamp: Message timestamp
        metadata: Optional metadata
    """
    role: str
    content: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary."""
        return asdict(self)


@dataclass
class Session:
    """
    Conversation session.

    Attributes:
        session_id: Unique session ID
        created_at: Session creation timestamp
        last_activity: Last activity timestamp
        messages: List of messages in conversation
        metadata: Session metadata (user_id, preferences, etc.)
        active: Whether session is active
    """
    session_id: str = field(default_factory=lambda: f"sess-{uuid.uuid4().hex[:16]}")
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    last_activity: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    messages: List[Message] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    active: bool = True

    def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Message:
        """
        Add message to session.

        Args:
            role: Message role (user/assistant/system)
            content: Message content
            metadata: Optional message metadata

        Returns:
            Created message

        Example:
            >>> session = Session()
            >>> msg = session.add_message("user", "Hello!")
        """
        message = Message(
            role=role,
            content=content,
            metadata=metadata or {}
        )
        self.messages.append(message)
        self.last_activity = datetime.utcnow().isoformat() + "Z"
        return message

    def get_messages(
        self,
        role: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Message]:
        """
        Get messages from session.

        Args:
            role: Filter by role (None = all messages)
            limit: Maximum number of messages (None = all)

        Returns:
            List of messages

        Example:
            >>> session = Session()
            >>> user_msgs = session.get_messages(role="user")
        """
        messages = self.messages

        if role:
            messages = [m for m in messages if m.role == role]

        if limit:
            messages = messages[-limit:]

        return messages

    def get_context(self, max_messages: int = 10) -> List[Dict[str, str]]:
        """
        Get conversation context for LLM.

        Args:
            max_messages: Maximum number of recent messages

        Returns:
            List of message dicts with role and content

        Example:
            >>> session = Session()
            >>> context = session.get_context(max_messages=5)
        """
        recent_messages = self.messages[-max_messages:]
        return [
            {"role": msg.role, "content": msg.content}
            for msg in recent_messages
        ]

    def clear_messages(self) -> int:
        """
        Clear all messages from session.

        Returns:
            Number of messages cleared

        Example:
            >>> session = Session()
            >>> count = session.clear_messages()
        """
        count = len(self.messages)
        self.messages.clear()
        self.last_activity = datetime.utcnow().isoformat() + "Z"
        return count

    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary."""
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "last_activity": self.last_activity,
            "messages": [msg.to_dict() for msg in self.messages],
            "metadata": self.metadata,
            "active": self.active,
        }

    def is_expired(self, timeout_minutes: int = 30) -> bool:
        """
        Check if session is expired based on last activity.

        Args:
            timeout_minutes: Timeout in minutes

        Returns:
            True if expired, False otherwise

        Example:
            >>> session = Session()
            >>> expired = session.is_expired(timeout_minutes=30)
        """
        last_activity_dt = datetime.fromisoformat(self.last_activity.replace("Z", ""))
        timeout_delta = timedelta(minutes=timeout_minutes)
        return datetime.utcnow() - last_activity_dt > timeout_delta


class SessionManager:
    """
    Manager for conversation sessions.

    Provides methods for creating, retrieving, updating, and deleting sessions.
    Automatically cleans up expired sessions.

    Example:
        >>> manager = SessionManager()
        >>> session = manager.create_session(metadata={"user_id": "user-123"})
        >>> manager.add_message(session.session_id, "user", "Hello!")
    """

    def __init__(self, session_timeout_minutes: int = 30):
        """
        Initialize session manager.

        Args:
            session_timeout_minutes: Session timeout in minutes
        """
        self._sessions: Dict[str, Session] = {}
        self.session_timeout_minutes = session_timeout_minutes
        logger.info(f"Session manager initialized (timeout={session_timeout_minutes}min)")

    def create_session(
        self,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Session:
        """
        Create new session.

        Args:
            session_id: Optional custom session ID (auto-generated if None)
            metadata: Optional session metadata

        Returns:
            Created session

        Example:
            >>> manager = SessionManager()
            >>> session = manager.create_session(metadata={"user_id": "user-123"})
        """
        session = Session(
            session_id=session_id or f"sess-{uuid.uuid4().hex[:16]}",
            metadata=metadata or {}
        )
        self._sessions[session.session_id] = session
        logger.info(f"Session created: {session.session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        """
        Get session by ID.

        Args:
            session_id: Session ID

        Returns:
            Session or None if not found

        Example:
            >>> manager = SessionManager()
            >>> session = manager.get_session("sess-123")
        """
        session = self._sessions.get(session_id)

        if session is None:
            logger.warning(f"Session not found: {session_id}")
            return None

        # Check if expired
        if session.is_expired(self.session_timeout_minutes):
            logger.info(f"Session expired: {session_id}")
            self.delete_session(session_id)
            return None

        return session

    def update_session(
        self,
        session_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Session]:
        """
        Update session metadata.

        Args:
            session_id: Session ID
            metadata: New metadata (merged with existing)

        Returns:
            Updated session or None if not found

        Example:
            >>> manager = SessionManager()
            >>> session = manager.update_session("sess-123", {"key": "value"})
        """
        session = self.get_session(session_id)
        if session is None:
            return None

        if metadata:
            session.metadata.update(metadata)
            session.last_activity = datetime.utcnow().isoformat() + "Z"

        logger.debug(f"Session updated: {session_id}")
        return session

    def delete_session(self, session_id: str) -> bool:
        """
        Delete session.

        Args:
            session_id: Session ID

        Returns:
            True if deleted, False if not found

        Example:
            >>> manager = SessionManager()
            >>> deleted = manager.delete_session("sess-123")
        """
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info(f"Session deleted: {session_id}")
            return True
        return False

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Message]:
        """
        Add message to session.

        Args:
            session_id: Session ID
            role: Message role (user/assistant/system)
            content: Message content
            metadata: Optional message metadata

        Returns:
            Created message or None if session not found

        Example:
            >>> manager = SessionManager()
            >>> msg = manager.add_message("sess-123", "user", "Hello!")
        """
        session = self.get_session(session_id)
        if session is None:
            return None

        return session.add_message(role, content, metadata)

    def get_messages(
        self,
        session_id: str,
        role: Optional[str] = None,
        limit: Optional[int] = None
    ) -> Optional[List[Message]]:
        """
        Get messages from session.

        Args:
            session_id: Session ID
            role: Filter by role (None = all messages)
            limit: Maximum number of messages (None = all)

        Returns:
            List of messages or None if session not found

        Example:
            >>> manager = SessionManager()
            >>> messages = manager.get_messages("sess-123", limit=10)
        """
        session = self.get_session(session_id)
        if session is None:
            return None

        return session.get_messages(role=role, limit=limit)

    def get_context(
        self,
        session_id: str,
        max_messages: int = 10
    ) -> Optional[List[Dict[str, str]]]:
        """
        Get conversation context for LLM.

        Args:
            session_id: Session ID
            max_messages: Maximum number of recent messages

        Returns:
            List of message dicts or None if session not found

        Example:
            >>> manager = SessionManager()
            >>> context = manager.get_context("sess-123", max_messages=5)
        """
        session = self.get_session(session_id)
        if session is None:
            return None

        return session.get_context(max_messages=max_messages)

    def list_sessions(self, active_only: bool = True) -> List[Session]:
        """
        List all sessions.

        Args:
            active_only: Only return active sessions

        Returns:
            List of sessions

        Example:
            >>> manager = SessionManager()
            >>> sessions = manager.list_sessions(active_only=True)
        """
        sessions = list(self._sessions.values())

        if active_only:
            sessions = [s for s in sessions if s.active]

        return sessions

    def cleanup_expired_sessions(self) -> int:
        """
        Remove expired sessions.

        Returns:
            Number of sessions removed

        Example:
            >>> manager = SessionManager()
            >>> removed = manager.cleanup_expired_sessions()
        """
        expired_ids = [
            sid for sid, session in self._sessions.items()
            if session.is_expired(self.session_timeout_minutes)
        ]

        for session_id in expired_ids:
            self.delete_session(session_id)

        if expired_ids:
            logger.info(f"Cleaned up {len(expired_ids)} expired sessions")

        return len(expired_ids)

    def stats(self) -> Dict[str, Any]:
        """
        Get session statistics.

        Returns:
            Dictionary with session stats

        Example:
            >>> manager = SessionManager()
            >>> stats = manager.stats()
        """
        sessions = list(self._sessions.values())
        active_sessions = [s for s in sessions if s.active]
        total_messages = sum(len(s.messages) for s in sessions)

        return {
            "total_sessions": len(sessions),
            "active_sessions": len(active_sessions),
            "total_messages": total_messages,
            "avg_messages_per_session": round(total_messages / len(sessions), 2) if sessions else 0,
        }


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager(timeout_minutes: int = 30) -> SessionManager:
    """
    Get global session manager instance.

    Args:
        timeout_minutes: Session timeout in minutes (only used on first call)

    Returns:
        SessionManager instance

    Example:
        >>> manager = get_session_manager()
        >>> session = manager.create_session()
    """
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager(session_timeout_minutes=timeout_minutes)
    return _session_manager
