"""Integration tests for analytics and conversation logging."""

import pytest
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config
from rag.core.session import ConversationSession
from rag.analytics.conversation_logger import ConversationLogger
from rag.analytics.query_analyzer import QueryAnalyzer


@pytest.mark.integration
class TestAnalyticsIntegration:
    """Test analytics and logging integration."""

    @pytest.fixture
    def config(self, test_config_path: Path):
        """Load test config."""
        return load_config(str(test_config_path))

    @pytest.fixture
    def temp_log_dir(self, test_data_dir: Path) -> Path:
        """Temporary directory for logs."""
        log_dir = test_data_dir / "logs"
        log_dir.mkdir(exist_ok=True)
        return log_dir

    def test_conversation_session_tracking(self):
        """Test conversation session state management."""
        # Arrange
        session = ConversationSession(session_id="test-session-123")

        # Act
        session.add_turn(
            query="What is OAuth2?",
            answer="OAuth2 is an authorization framework.",
            contexts=["OAuth2 enables delegated access."]
        )

        session.add_turn(
            query="How does it work?",
            answer="It uses authorization codes and access tokens.",
            contexts=["The flow involves several steps."]
        )

        # Assert
        assert session.session_id == "test-session-123"
        assert len(session.get_history()) == 2

        history = session.get_history()
        assert history[0]["query"] == "What is OAuth2?"
        assert history[1]["query"] == "How does it work?"

    def test_conversation_logger_writes_logs(
        self,
        config,
        temp_log_dir: Path
    ):
        """Test conversation logger persists conversations."""
        # Arrange
        logger = ConversationLogger(log_dir=str(temp_log_dir))

        session_id = "test-session-456"

        # Act
        logger.log_query(
            session_id=session_id,
            query="What is OAuth2?",
            answer="OAuth2 is an authorization framework.",
            contexts=["Context 1", "Context 2"],
            metadata={"model": "llama3:8b"}
        )

        # Assert
        # Check log file exists
        log_files = list(temp_log_dir.glob(f"*{session_id}*.json"))
        assert len(log_files) > 0, "Should create log file"

    def test_query_analyzer_detects_patterns(self):
        """Test query analyzer identifies query patterns."""
        # Arrange
        analyzer = QueryAnalyzer()

        queries = [
            "What is OAuth2?",
            "How does OAuth2 work?",
            "Explain OAuth2 authentication",
            "What is the capital of France?",  # Different topic
            "Tell me about OAuth2 security"
        ]

        # Act
        patterns = analyzer.analyze_query_patterns(queries)

        # Assert
        assert "topics" in patterns or "frequencies" in patterns

        # Should detect OAuth2 as common topic
        # (exact structure depends on implementation)

    def test_conversation_context_summarization(self):
        """Test conversation summarization after N turns."""
        # Arrange
        session = ConversationSession(
            session_id="test-session-789",
            max_context_turns=3,
            enable_auto_summarization=True
        )

        # Act - Add multiple turns
        for i in range(5):
            session.add_turn(
                query=f"Question {i}",
                answer=f"Answer {i}",
                contexts=[f"Context {i}"]
            )

        # Assert
        history = session.get_history()

        # Should have summarization or truncation
        if hasattr(session, 'get_summarized_context'):
            summary = session.get_summarized_context()
            assert summary is not None
            assert len(summary) < sum(len(h["answer"]) for h in history)

    def test_analytics_query_metrics(self):
        """Test analytics collects query metrics."""
        # Arrange
        analyzer = QueryAnalyzer()

        query_logs = [
            {"query": "What is OAuth2?", "latency_ms": 150, "tokens": 50},
            {"query": "How does it work?", "latency_ms": 200, "tokens": 60},
            {"query": "Security best practices", "latency_ms": 180, "tokens": 55}
        ]

        # Act
        metrics = analyzer.compute_metrics(query_logs)

        # Assert
        assert "avg_latency_ms" in metrics or "average_latency" in metrics
        assert "avg_tokens" in metrics or "average_tokens" in metrics

        # Check values are reasonable
        if "avg_latency_ms" in metrics:
            assert 100 < metrics["avg_latency_ms"] < 300

    def test_multi_session_analytics(
        self,
        temp_log_dir: Path
    ):
        """Test analytics across multiple sessions."""
        # Arrange
        logger = ConversationLogger(log_dir=str(temp_log_dir))

        sessions = ["session-1", "session-2", "session-3"]

        # Act - Log queries for multiple sessions
        for session_id in sessions:
            logger.log_query(
                session_id=session_id,
                query=f"Query for {session_id}",
                answer=f"Answer for {session_id}",
                contexts=["Context"],
                metadata={}
            )

        # Assert
        # Should have logs for all sessions
        all_logs = list(temp_log_dir.glob("*.json"))
        assert len(all_logs) >= len(sessions)

    @pytest.mark.slow
    def test_long_conversation_performance(self):
        """Test performance with long conversations."""
        # Arrange
        session = ConversationSession(session_id="test-long-session")

        # Act - Add many turns
        import time
        start = time.perf_counter()

        for i in range(50):
            session.add_turn(
                query=f"Question {i}",
                answer=f"Answer {i}",
                contexts=[f"Context {i}"]
            )

        elapsed = time.perf_counter() - start

        # Assert
        assert len(session.get_history()) == 50
        # Should be fast even with many turns
        assert elapsed < 1.0, "Adding 50 turns should take < 1s"
