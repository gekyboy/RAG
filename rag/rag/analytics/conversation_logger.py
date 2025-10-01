"""
Conversation logger with RAGAS metrics tracking and batch insertion.

Extends log_storage.py with enhanced conversation tracking including:
- RAGAS metrics (faithfulness, relevancy)
- User feedback (thumbs up/down, ratings)
- Latency and token tracking
- Batch insertion for performance
"""

import json
import queue
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

from ..core.logger import get_logger

logger = get_logger(__name__)


class ConversationLogger:
    """
    Enhanced conversation logger with metrics tracking and batch insertion.

    Features:
    - Tracks Q&A interactions with contexts
    - Records RAGAS metrics (faithfulness, answer_relevancy, etc.)
    - Captures latency and token usage
    - Supports user feedback (thumbs up/down, ratings)
    - Batch insertion for high performance

    Example:
        >>> logger = ConversationLogger()
        >>> logger.log_conversation(
        ...     question="What is X?",
        ...     answer="X is...",
        ...     contexts=[...],
        ...     faithfulness=0.95,
        ...     answer_relevancy=0.88
        ... )
    """

    def __init__(
        self,
        db_path: Optional[str] = None,
        batch_size: int = 10,
        flush_interval: float = 5.0,
    ):
        """
        Initialize conversation logger.

        Args:
            db_path: Path to SQLite database (default: logs/analytics.db)
            batch_size: Number of entries to batch before flushing
            flush_interval: Seconds between automatic flushes
        """
        if db_path is None:
            db_path = "logs/analytics.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.batch_size = batch_size
        self.flush_interval = flush_interval

        # Batch queue
        self._queue: queue.Queue = queue.Queue()
        self._running = True
        self._lock = threading.Lock()

        # Initialize database
        self._init_database()

        # Start background flush thread
        self._flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self._flush_thread.start()

        logger.info(f"Conversation logger initialized: {self.db_path}")

    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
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
        """Initialize enhanced conversations table with analytics fields."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Enhanced conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    user_id TEXT,
                    correlation_id TEXT,
                    timestamp TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    contexts TEXT,
                    metadata TEXT,

                    -- RAGAS metrics
                    faithfulness REAL,
                    answer_relevancy REAL,
                    context_precision REAL,
                    context_recall REAL,

                    -- Performance metrics
                    latency_ms INTEGER,
                    tokens_used INTEGER,

                    -- User feedback
                    feedback_type TEXT,
                    feedback_rating INTEGER,
                    feedback_comment TEXT,
                    feedback_timestamp TEXT,

                    -- Query classification
                    query_category TEXT,
                    query_difficulty TEXT,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indices for fast analytics queries
            indices = [
                ("idx_conversations_session", "session_id"),
                ("idx_conversations_user", "user_id"),
                ("idx_conversations_timestamp", "timestamp"),
                ("idx_conversations_correlation", "correlation_id"),
                ("idx_conversations_feedback", "feedback_type"),
                ("idx_conversations_category", "query_category"),
                ("idx_conversations_faithfulness", "faithfulness"),
            ]

            for idx_name, column in indices:
                cursor.execute(f"""
                    CREATE INDEX IF NOT EXISTS {idx_name}
                    ON conversations({column})
                """)

            # Query patterns table for trend analysis
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS query_patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pattern TEXT NOT NULL,
                    category TEXT,
                    count INTEGER DEFAULT 1,
                    avg_faithfulness REAL,
                    avg_relevancy REAL,
                    last_seen TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(pattern)
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_patterns_category
                ON query_patterns(category)
            """)

    def log_conversation(
        self,
        question: str,
        answer: str,
        contexts: List[Dict[str, Any]],
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        faithfulness: Optional[float] = None,
        answer_relevancy: Optional[float] = None,
        context_precision: Optional[float] = None,
        context_recall: Optional[float] = None,
        latency_ms: Optional[int] = None,
        tokens_used: Optional[int] = None,
        query_category: Optional[str] = None,
        query_difficulty: Optional[str] = None,
    ) -> None:
        """
        Log conversation with metrics.

        This method queues the conversation for batch insertion.

        Args:
            question: User question
            answer: Generated answer
            contexts: Retrieved contexts
            session_id: Optional session ID
            user_id: Optional user ID
            correlation_id: Optional correlation ID
            metadata: Query metadata
            faithfulness: RAGAS faithfulness score (0-1)
            answer_relevancy: RAGAS answer relevancy score (0-1)
            context_precision: RAGAS context precision score (0-1)
            context_recall: RAGAS context recall score (0-1)
            latency_ms: Query latency in milliseconds
            tokens_used: Number of tokens used
            query_category: Query category (e.g., "factual", "reasoning")
            query_difficulty: Query difficulty (e.g., "easy", "hard")
        """
        entry = {
            "session_id": session_id,
            "user_id": user_id,
            "correlation_id": correlation_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "question": question,
            "answer": answer,
            "contexts": json.dumps(contexts),
            "metadata": json.dumps(metadata or {}),
            "faithfulness": faithfulness,
            "answer_relevancy": answer_relevancy,
            "context_precision": context_precision,
            "context_recall": context_recall,
            "latency_ms": latency_ms,
            "tokens_used": tokens_used,
            "query_category": query_category,
            "query_difficulty": query_difficulty,
        }

        self._queue.put(entry)

        # Flush if batch size reached
        if self._queue.qsize() >= self.batch_size:
            self.flush()

    def add_feedback(
        self,
        conversation_id: int,
        feedback_type: str,
        rating: Optional[int] = None,
        comment: Optional[str] = None,
    ) -> None:
        """
        Add user feedback to a conversation.

        Args:
            conversation_id: ID of conversation to add feedback to
            feedback_type: Type of feedback ("thumbs_up", "thumbs_down", "rating")
            rating: Optional rating (1-5 stars)
            comment: Optional feedback comment
        """
        timestamp = datetime.utcnow().isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE conversations
                SET feedback_type = ?,
                    feedback_rating = ?,
                    feedback_comment = ?,
                    feedback_timestamp = ?
                WHERE id = ?
            """, (feedback_type, rating, comment, timestamp, conversation_id))

            if cursor.rowcount > 0:
                logger.info(f"Feedback added to conversation {conversation_id}")
            else:
                logger.warning(f"Conversation {conversation_id} not found")

    def flush(self) -> int:
        """
        Flush queued conversations to database.

        Returns:
            Number of entries flushed
        """
        entries = []

        with self._lock:
            while not self._queue.empty():
                try:
                    entries.append(self._queue.get_nowait())
                except queue.Empty:
                    break

        if not entries:
            return 0

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.executemany("""
                    INSERT INTO conversations (
                        session_id, user_id, correlation_id, timestamp,
                        question, answer, contexts, metadata,
                        faithfulness, answer_relevancy, context_precision, context_recall,
                        latency_ms, tokens_used, query_category, query_difficulty
                    ) VALUES (
                        :session_id, :user_id, :correlation_id, :timestamp,
                        :question, :answer, :contexts, :metadata,
                        :faithfulness, :answer_relevancy, :context_precision, :context_recall,
                        :latency_ms, :tokens_used, :query_category, :query_difficulty
                    )
                """, entries)

                logger.debug(f"Flushed {len(entries)} conversation entries")
                return len(entries)

        except Exception as e:
            logger.error(f"Failed to flush conversation entries: {e}")
            # Re-queue entries
            for entry in entries:
                self._queue.put(entry)
            return 0

    def _flush_loop(self) -> None:
        """Background thread that flushes queue periodically."""
        while self._running:
            time.sleep(self.flush_interval)
            self.flush()

    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        """
        Get single conversation by ID.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation dict or None if not found
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM conversations WHERE id = ?",
                (conversation_id,)
            )
            row = cursor.fetchone()

            if row is None:
                return None

            conv = dict(row)
            # Parse JSON fields
            if conv.get("contexts"):
                try:
                    conv["contexts"] = json.loads(conv["contexts"])
                except json.JSONDecodeError:
                    conv["contexts"] = []
            if conv.get("metadata"):
                try:
                    conv["metadata"] = json.loads(conv["metadata"])
                except json.JSONDecodeError:
                    conv["metadata"] = {}

            return conv

    def close(self) -> None:
        """Close logger and flush remaining entries."""
        logger.info("Closing conversation logger...")
        self._running = False

        # Wait for flush thread
        if self._flush_thread.is_alive():
            self._flush_thread.join(timeout=5.0)

        # Final flush
        self.flush()
        logger.info("Conversation logger closed")


# Global conversation logger instance
_conversation_logger: Optional[ConversationLogger] = None


def get_conversation_logger(
    db_path: Optional[str] = None,
    batch_size: int = 10,
    flush_interval: float = 5.0,
) -> ConversationLogger:
    """
    Get global conversation logger instance.

    Args:
        db_path: Path to SQLite database (only used on first call)
        batch_size: Batch size for insertions
        flush_interval: Flush interval in seconds

    Returns:
        ConversationLogger instance
    """
    global _conversation_logger
    if _conversation_logger is None:
        _conversation_logger = ConversationLogger(
            db_path=db_path,
            batch_size=batch_size,
            flush_interval=flush_interval,
        )
    return _conversation_logger
