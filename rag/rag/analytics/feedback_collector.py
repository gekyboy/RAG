"""
User feedback collector for RAG conversations.

Handles:
- Thumbs up/down feedback
- Star ratings (1-5 stars)
- Text comments
- Feedback aggregation and analysis
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import contextmanager

from ..core.logger import get_logger

logger = get_logger(__name__)


class FeedbackCollector:
    """
    Collect and analyze user feedback on RAG responses.

    Supports:
    - Thumbs up/down feedback
    - Star ratings (1-5)
    - Text comments
    - Feedback statistics and trends
    - Low-rated response identification

    Example:
        >>> collector = FeedbackCollector()
        >>> collector.add_feedback(
        ...     conversation_id=123,
        ...     feedback_type="thumbs_up"
        ... )
        >>> stats = collector.get_feedback_stats()
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize feedback collector.

        Args:
            db_path: Path to SQLite database (default: logs/analytics.db)
        """
        if db_path is None:
            db_path = "logs/analytics.db"

        self.db_path = Path(db_path)
        if not self.db_path.exists():
            logger.warning(f"Database not found: {self.db_path}")

        logger.info(f"Feedback collector initialized: {self.db_path}")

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

    def add_feedback(
        self,
        conversation_id: int,
        feedback_type: str,
        rating: Optional[int] = None,
        comment: Optional[str] = None,
    ) -> bool:
        """
        Add user feedback to a conversation.

        Args:
            conversation_id: ID of conversation
            feedback_type: Type ("thumbs_up", "thumbs_down", "rating")
            rating: Optional rating (1-5 stars)
            comment: Optional text comment

        Returns:
            True if feedback was added successfully

        Example:
            >>> collector = FeedbackCollector()
            >>> collector.add_feedback(123, "thumbs_up")
            >>> collector.add_feedback(124, "rating", rating=4, comment="Good answer")
        """
        # Validate feedback type
        valid_types = ["thumbs_up", "thumbs_down", "rating"]
        if feedback_type not in valid_types:
            raise ValueError(f"Invalid feedback_type: {feedback_type}. Use: {', '.join(valid_types)}")

        # Validate rating if provided
        if rating is not None and (rating < 1 or rating > 5):
            raise ValueError("Rating must be between 1 and 5")

        # Require rating for "rating" type
        if feedback_type == "rating" and rating is None:
            raise ValueError("Rating required for feedback_type='rating'")

        timestamp = datetime.utcnow().isoformat() + "Z"

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Check if conversation exists
                cursor.execute(
                    "SELECT id FROM conversations WHERE id = ?",
                    (conversation_id,)
                )

                if cursor.fetchone() is None:
                    logger.warning(f"Conversation {conversation_id} not found")
                    return False

                # Update conversation with feedback
                cursor.execute("""
                    UPDATE conversations
                    SET feedback_type = ?,
                        feedback_rating = ?,
                        feedback_comment = ?,
                        feedback_timestamp = ?
                    WHERE id = ?
                """, (feedback_type, rating, comment, timestamp, conversation_id))

                logger.info(f"Feedback added to conversation {conversation_id}: {feedback_type}")
                return True

        except Exception as e:
            logger.error(f"Failed to add feedback: {e}")
            return False

    def get_feedback_stats(
        self,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get feedback statistics.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with:
            - total_feedback: Total feedback count
            - thumbs_up: Count of thumbs up
            - thumbs_down: Count of thumbs down
            - avg_rating: Average star rating
            - feedback_rate: Percentage of conversations with feedback

        Example:
            >>> collector = FeedbackCollector()
            >>> stats = collector.get_feedback_stats(days=7)
            >>> print(stats["avg_rating"])
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Total conversations
            cursor.execute(
                "SELECT COUNT(*) as count FROM conversations WHERE timestamp >= ?",
                (cutoff,)
            )
            total_conversations = cursor.fetchone()["count"]

            # Total feedback
            cursor.execute(
                """
                SELECT COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ? AND feedback_type IS NOT NULL
                """,
                (cutoff,)
            )
            total_feedback = cursor.fetchone()["count"]

            # Thumbs up
            cursor.execute(
                """
                SELECT COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ? AND feedback_type = 'thumbs_up'
                """,
                (cutoff,)
            )
            thumbs_up = cursor.fetchone()["count"]

            # Thumbs down
            cursor.execute(
                """
                SELECT COUNT(*) as count
                FROM conversations
                WHERE timestamp >= ? AND feedback_type = 'thumbs_down'
                """,
                (cutoff,)
            )
            thumbs_down = cursor.fetchone()["count"]

            # Average rating
            cursor.execute(
                """
                SELECT AVG(feedback_rating) as avg_rating
                FROM conversations
                WHERE timestamp >= ?
                AND feedback_type = 'rating'
                AND feedback_rating IS NOT NULL
                """,
                (cutoff,)
            )
            result = cursor.fetchone()
            avg_rating = result["avg_rating"] if result["avg_rating"] else None

            # Feedback rate
            feedback_rate = (
                (total_feedback / total_conversations * 100)
                if total_conversations > 0 else 0
            )

            return {
                "total_conversations": total_conversations,
                "total_feedback": total_feedback,
                "thumbs_up": thumbs_up,
                "thumbs_down": thumbs_down,
                "avg_rating": round(avg_rating, 2) if avg_rating else None,
                "feedback_rate": round(feedback_rate, 2),
                "period_days": days,
            }

    def get_low_rated_responses(
        self,
        days: int = 7,
        max_rating: int = 2,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get low-rated responses for improvement.

        Args:
            days: Number of days to look back
            max_rating: Maximum rating to include (1-5)
            limit: Maximum number of results

        Returns:
            List of dicts with:
            - id: Conversation ID
            - question: User question
            - answer: Generated answer
            - rating: User rating
            - comment: User comment
            - timestamp: Feedback timestamp

        Example:
            >>> collector = FeedbackCollector()
            >>> low_rated = collector.get_low_rated_responses(max_rating=2)
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    id,
                    question,
                    answer,
                    feedback_rating,
                    feedback_comment,
                    feedback_timestamp,
                    faithfulness,
                    answer_relevancy
                FROM conversations
                WHERE timestamp >= ?
                AND feedback_type = 'rating'
                AND feedback_rating <= ?
                ORDER BY feedback_timestamp DESC
                LIMIT ?
                """,
                (cutoff, max_rating, limit)
            )

            return [
                {
                    "id": row["id"],
                    "question": row["question"][:200],  # Truncate
                    "answer": row["answer"][:300],  # Truncate
                    "rating": row["feedback_rating"],
                    "comment": row["feedback_comment"],
                    "timestamp": row["feedback_timestamp"],
                    "faithfulness": row["faithfulness"],
                    "answer_relevancy": row["answer_relevancy"],
                }
                for row in cursor.fetchall()
            ]

    def get_feedback_trends(
        self,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        Get feedback trends over time.

        Args:
            days: Number of days to analyze

        Returns:
            Dict with:
            - time_series: Daily feedback stats
            - trend: "improving", "declining", or "stable"

        Example:
            >>> collector = FeedbackCollector()
            >>> trends = collector.get_feedback_trends(days=30)
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    DATE(feedback_timestamp) as date,
                    COUNT(*) as total_feedback,
                    SUM(CASE WHEN feedback_type = 'thumbs_up' THEN 1 ELSE 0 END) as thumbs_up,
                    SUM(CASE WHEN feedback_type = 'thumbs_down' THEN 1 ELSE 0 END) as thumbs_down,
                    AVG(feedback_rating) as avg_rating
                FROM conversations
                WHERE feedback_timestamp >= ?
                AND feedback_type IS NOT NULL
                GROUP BY date
                ORDER BY date ASC
                """,
                (cutoff,)
            )

            time_series = [
                {
                    "date": row["date"],
                    "total_feedback": row["total_feedback"],
                    "thumbs_up": row["thumbs_up"],
                    "thumbs_down": row["thumbs_down"],
                    "avg_rating": round(row["avg_rating"], 2) if row["avg_rating"] else None,
                    "satisfaction_rate": round(
                        (row["thumbs_up"] / row["total_feedback"] * 100)
                        if row["total_feedback"] > 0 else 0,
                        2
                    ),
                }
                for row in cursor.fetchall()
            ]

            # Calculate trend based on satisfaction rate
            trend = self._calculate_trend([item["satisfaction_rate"] for item in time_series])

            return {
                "time_series": time_series,
                "trend": trend,
                "period_days": days,
            }

    def export_feedback_data(
        self,
        output_path: Path,
        days: int = 30,
    ) -> int:
        """
        Export feedback data to JSON file.

        Args:
            output_path: Path to output JSON file
            days: Number of days to export

        Returns:
            Number of feedback entries exported

        Example:
            >>> collector = FeedbackCollector()
            >>> count = collector.export_feedback_data(Path("feedback.json"))
        """
        import json

        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    id,
                    session_id,
                    timestamp,
                    question,
                    answer,
                    feedback_type,
                    feedback_rating,
                    feedback_comment,
                    feedback_timestamp,
                    faithfulness,
                    answer_relevancy
                FROM conversations
                WHERE feedback_timestamp >= ?
                AND feedback_type IS NOT NULL
                ORDER BY feedback_timestamp DESC
                """,
                (cutoff,)
            )

            feedback_data = [dict(row) for row in cursor.fetchall()]

        # Write to file
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(feedback_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Exported {len(feedback_data)} feedback entries to {output_path}")
        return len(feedback_data)

    def _calculate_trend(self, values: List[float]) -> str:
        """
        Calculate trend from time series values.

        Args:
            values: List of values (e.g., satisfaction rates)

        Returns:
            "improving", "declining", or "stable"
        """
        if len(values) < 2:
            return "stable"

        # Simple linear regression slope
        n = len(values)
        x_mean = (n - 1) / 2
        y_mean = sum(values) / n

        numerator = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(values))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return "stable"

        slope = numerator / denominator

        # Classify based on slope
        if slope > 1.0:  # More than 1% improvement per day
            return "improving"
        elif slope < -1.0:  # More than 1% decline per day
            return "declining"
        else:
            return "stable"
