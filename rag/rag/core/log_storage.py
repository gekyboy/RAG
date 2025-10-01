"""
SQLite-based log storage for queryable logs and conversations.

Provides persistent storage for:
- Structured application logs
- Conversation history (question/answer/contexts)
- Query analytics and metrics
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager

from .logger import get_logger

logger = get_logger(__name__)


class LogStorage:
    """
    SQLite-based storage for logs and conversations.

    Provides methods for storing and querying logs, conversations,
    and analytics data.

    Example:
        >>> storage = LogStorage("logs/rag.db")
        >>> storage.store_log("INFO", "module", "message", "corr-123")
        >>> logs = storage.get_logs(level="ERROR", limit=10)
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize log storage.

        Args:
            db_path: Path to SQLite database (default: logs/rag.db)
        """
        if db_path is None:
            db_path = "logs/rag.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_database()
        logger.info(f"Log storage initialized: {self.db_path}")

    @contextmanager
    def _get_connection(self):
        """
        Context manager for database connections.

        Yields:
            SQLite connection
        """
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_database(self) -> None:
        """Initialize database schema."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    module TEXT NOT NULL,
                    message TEXT NOT NULL,
                    correlation_id TEXT,
                    extra_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indices for common queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_logs_timestamp
                ON logs(timestamp)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_logs_level
                ON logs(level)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_logs_correlation_id
                ON logs(correlation_id)
            """)

            # Conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    correlation_id TEXT,
                    timestamp TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    contexts TEXT,
                    metadata TEXT,
                    quality_score REAL,
                    duration_ms INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indices for conversations
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_session
                ON conversations(session_id)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_timestamp
                ON conversations(timestamp)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_correlation_id
                ON conversations(correlation_id)
            """)

    def store_log(
        self,
        level: str,
        module: str,
        message: str,
        correlation_id: Optional[str] = None,
        extra_data: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        Store log entry.

        Args:
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            module: Module name
            message: Log message
            correlation_id: Optional correlation ID
            extra_data: Optional extra data as dict

        Returns:
            Log entry ID

        Example:
            >>> storage = LogStorage()
            >>> log_id = storage.store_log("INFO", "rag.core", "Test message")
        """
        timestamp = datetime.utcnow().isoformat() + "Z"
        extra_json = json.dumps(extra_data) if extra_data else None

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO logs (timestamp, level, module, message, correlation_id, extra_data)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (timestamp, level, module, message, correlation_id, extra_json)
            )
            return cursor.lastrowid

    def get_logs(
        self,
        level: Optional[str] = None,
        module: Optional[str] = None,
        correlation_id: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Query logs with filters.

        Args:
            level: Filter by log level
            module: Filter by module name
            correlation_id: Filter by correlation ID
            start_time: Filter by start timestamp (ISO format)
            end_time: Filter by end timestamp (ISO format)
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of log entries

        Example:
            >>> storage = LogStorage()
            >>> errors = storage.get_logs(level="ERROR", limit=10)
        """
        query = "SELECT * FROM logs WHERE 1=1"
        params = []

        if level:
            query += " AND level = ?"
            params.append(level)

        if module:
            query += " AND module LIKE ?"
            params.append(f"%{module}%")

        if correlation_id:
            query += " AND correlation_id = ?"
            params.append(correlation_id)

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)

            results = []
            for row in cursor.fetchall():
                log_entry = dict(row)
                # Parse JSON extra_data if present
                if log_entry.get("extra_data"):
                    try:
                        log_entry["extra_data"] = json.loads(log_entry["extra_data"])
                    except json.JSONDecodeError:
                        pass
                results.append(log_entry)

            return results

    def store_conversation(
        self,
        question: str,
        answer: str,
        contexts: List[Dict[str, Any]],
        metadata: Dict[str, Any],
        session_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        quality_score: Optional[float] = None,
        duration_ms: Optional[int] = None,
    ) -> int:
        """
        Store conversation entry.

        Args:
            question: User question
            answer: Generated answer
            contexts: Retrieved contexts
            metadata: Query metadata
            session_id: Optional session ID
            correlation_id: Optional correlation ID
            quality_score: Optional quality score (0-1)
            duration_ms: Optional query duration in milliseconds

        Returns:
            Conversation entry ID

        Example:
            >>> storage = LogStorage()
            >>> conv_id = storage.store_conversation(
            ...     question="What is X?",
            ...     answer="X is...",
            ...     contexts=[...],
            ...     metadata={"num_contexts": 5}
            ... )
        """
        timestamp = datetime.utcnow().isoformat() + "Z"
        contexts_json = json.dumps(contexts)
        metadata_json = json.dumps(metadata)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO conversations
                (session_id, correlation_id, timestamp, question, answer,
                 contexts, metadata, quality_score, duration_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, correlation_id, timestamp, question, answer,
                 contexts_json, metadata_json, quality_score, duration_ms)
            )
            return cursor.lastrowid

    def get_conversations(
        self,
        session_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Query conversations with filters.

        Args:
            session_id: Filter by session ID
            correlation_id: Filter by correlation ID
            start_time: Filter by start timestamp (ISO format)
            end_time: Filter by end timestamp (ISO format)
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of conversation entries

        Example:
            >>> storage = LogStorage()
            >>> convs = storage.get_conversations(session_id="sess-123")
        """
        query = "SELECT * FROM conversations WHERE 1=1"
        params = []

        if session_id:
            query += " AND session_id = ?"
            params.append(session_id)

        if correlation_id:
            query += " AND correlation_id = ?"
            params.append(correlation_id)

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)

            results = []
            for row in cursor.fetchall():
                conv_entry = dict(row)
                # Parse JSON fields
                if conv_entry.get("contexts"):
                    try:
                        conv_entry["contexts"] = json.loads(conv_entry["contexts"])
                    except json.JSONDecodeError:
                        conv_entry["contexts"] = []
                if conv_entry.get("metadata"):
                    try:
                        conv_entry["metadata"] = json.loads(conv_entry["metadata"])
                    except json.JSONDecodeError:
                        conv_entry["metadata"] = {}
                results.append(conv_entry)

            return results

    def get_conversation_analytics(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get conversation analytics.

        Args:
            start_time: Filter by start timestamp (ISO format)
            end_time: Filter by end timestamp (ISO format)

        Returns:
            Analytics data including:
            - total_conversations
            - avg_quality_score
            - avg_duration_ms
            - conversations_by_hour

        Example:
            >>> storage = LogStorage()
            >>> analytics = storage.get_conversation_analytics()
            >>> print(analytics["total_conversations"])
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Build base query
            base_filter = "WHERE 1=1"
            params = []

            if start_time:
                base_filter += " AND timestamp >= ?"
                params.append(start_time)

            if end_time:
                base_filter += " AND timestamp <= ?"
                params.append(end_time)

            # Total conversations
            cursor.execute(f"SELECT COUNT(*) FROM conversations {base_filter}", params)
            total_conversations = cursor.fetchone()[0]

            # Average quality score
            cursor.execute(
                f"SELECT AVG(quality_score) FROM conversations {base_filter} AND quality_score IS NOT NULL",
                params
            )
            result = cursor.fetchone()
            avg_quality_score = result[0] if result[0] is not None else 0.0

            # Average duration
            cursor.execute(
                f"SELECT AVG(duration_ms) FROM conversations {base_filter} AND duration_ms IS NOT NULL",
                params
            )
            result = cursor.fetchone()
            avg_duration_ms = result[0] if result[0] is not None else 0.0

            # Conversations by hour
            cursor.execute(
                f"""
                SELECT strftime('%Y-%m-%d %H:00:00', timestamp) as hour, COUNT(*) as count
                FROM conversations {base_filter}
                GROUP BY hour
                ORDER BY hour DESC
                LIMIT 24
                """,
                params
            )
            conversations_by_hour = [
                {"hour": row["hour"], "count": row["count"]}
                for row in cursor.fetchall()
            ]

            return {
                "total_conversations": total_conversations,
                "avg_quality_score": round(avg_quality_score, 3),
                "avg_duration_ms": round(avg_duration_ms, 2),
                "conversations_by_hour": conversations_by_hour,
            }

    def clear_old_logs(self, days: int = 30) -> int:
        """
        Delete logs older than specified days.

        Args:
            days: Number of days to keep

        Returns:
            Number of deleted log entries

        Example:
            >>> storage = LogStorage()
            >>> deleted = storage.clear_old_logs(days=30)
        """
        from datetime import timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        from datetime import timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        cutoff_timestamp = cutoff_date.isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM logs WHERE timestamp < ?",
                (cutoff_timestamp,)
            )
            deleted_count = cursor.rowcount
            logger.info(f"Deleted {deleted_count} old log entries (older than {days} days)")
            return deleted_count


# Global log storage instance
_log_storage: Optional[LogStorage] = None


def get_log_storage(db_path: Optional[str] = None) -> LogStorage:
    """
    Get global log storage instance.

    Args:
        db_path: Path to SQLite database (only used on first call)

    Returns:
        LogStorage instance

    Example:
        >>> storage = get_log_storage()
        >>> storage.store_log("INFO", "module", "message")
    """
    global _log_storage
    if _log_storage is None:
        _log_storage = LogStorage(db_path)
    return _log_storage
