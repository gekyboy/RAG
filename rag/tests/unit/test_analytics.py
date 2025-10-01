"""
Unit tests for analytics modules.

Tests:
- ConversationLogger: Batch insertion, metrics tracking
- AnalyticsEngine: Query volume, quality trends, performance
- FeedbackCollector: Feedback submission and stats
- ReportGenerator: Report generation
"""

import pytest
import tempfile
import time
from pathlib import Path
from datetime import datetime, timedelta

from rag.analytics.conversation_logger import ConversationLogger
from rag.analytics.analytics_engine import AnalyticsEngine
from rag.analytics.feedback_collector import FeedbackCollector
from rag.analytics.report_generator import ReportGenerator


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def temp_db():
    """Create temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    yield db_path
    # Cleanup
    Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def conversation_logger(temp_db):
    """Create ConversationLogger instance."""
    logger = ConversationLogger(db_path=temp_db, batch_size=3, flush_interval=0.5)
    yield logger
    logger.close()


@pytest.fixture
def analytics_engine(temp_db):
    """Create AnalyticsEngine instance."""
    return AnalyticsEngine(db_path=temp_db)


@pytest.fixture
def feedback_collector(temp_db):
    """Create FeedbackCollector instance."""
    return FeedbackCollector(db_path=temp_db)


@pytest.fixture
def report_generator(temp_db):
    """Create ReportGenerator instance."""
    return ReportGenerator(db_path=temp_db)


@pytest.fixture
def sample_conversations(conversation_logger):
    """Create sample conversations for testing."""
    conversations = []

    for i in range(10):
        conversation_logger.log_conversation(
            question=f"What is test question {i}?",
            answer=f"This is test answer {i}",
            contexts=[{"content": f"Context {i}", "score": 0.8}],
            session_id="test-session-1",
            user_id="test-user-1",
            correlation_id=f"corr-{i}",
            metadata={"num_contexts": 1},
            faithfulness=0.8 + (i % 3) * 0.05,
            answer_relevancy=0.75 + (i % 4) * 0.05,
            context_precision=0.85,
            context_recall=0.80,
            latency_ms=100 + i * 10,
            tokens_used=50 + i * 5,
            query_category="factual" if i % 2 == 0 else "reasoning",
            query_difficulty="easy" if i % 3 == 0 else "medium",
        )

    # Force flush
    conversation_logger.flush()
    time.sleep(0.1)  # Ensure data is written

    return conversations


# ============================================================================
# ConversationLogger Tests
# ============================================================================


class TestConversationLogger:
    """Test ConversationLogger functionality."""

    def test_initialization(self, temp_db):
        """Test logger initialization."""
        logger = ConversationLogger(db_path=temp_db)
        assert Path(temp_db).exists()
        logger.close()

    def test_log_conversation(self, conversation_logger):
        """Test logging single conversation."""
        conversation_logger.log_conversation(
            question="Test question?",
            answer="Test answer",
            contexts=[{"content": "Context", "score": 0.9}],
            faithfulness=0.95,
            answer_relevancy=0.88,
        )

        conversation_logger.flush()
        time.sleep(0.1)

        # Verify logged
        conv = conversation_logger.get_conversation(1)
        assert conv is not None
        assert conv["question"] == "Test question?"
        assert conv["faithfulness"] == 0.95

    def test_batch_insertion(self, conversation_logger):
        """Test batch insertion triggers flush."""
        # Batch size is 3
        for i in range(3):
            conversation_logger.log_conversation(
                question=f"Question {i}",
                answer=f"Answer {i}",
                contexts=[],
            )

        # Wait for flush
        time.sleep(0.2)

        # Verify all logged
        conv = conversation_logger.get_conversation(3)
        assert conv is not None

    def test_add_feedback(self, conversation_logger):
        """Test adding feedback to conversation."""
        # Create conversation
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        # Add feedback
        conversation_logger.add_feedback(
            conversation_id=1,
            feedback_type="thumbs_up",
        )

        # Verify feedback
        conv = conversation_logger.get_conversation(1)
        assert conv["feedback_type"] == "thumbs_up"

    def test_metrics_tracking(self, conversation_logger):
        """Test RAGAS metrics are tracked."""
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
            faithfulness=0.92,
            answer_relevancy=0.87,
            context_precision=0.85,
            context_recall=0.80,
            latency_ms=150,
            tokens_used=75,
        )
        conversation_logger.flush()
        time.sleep(0.1)

        conv = conversation_logger.get_conversation(1)
        assert conv["faithfulness"] == 0.92
        assert conv["answer_relevancy"] == 0.87
        assert conv["latency_ms"] == 150
        assert conv["tokens_used"] == 75


# ============================================================================
# AnalyticsEngine Tests
# ============================================================================


class TestAnalyticsEngine:
    """Test AnalyticsEngine functionality."""

    def test_get_query_volume(self, analytics_engine, sample_conversations):
        """Test query volume analysis."""
        volume = analytics_engine.get_query_volume(period="hour", limit=24)

        assert volume["total_queries"] == 10
        assert "time_series" in volume
        assert "avg_per_period" in volume

    def test_get_quality_trends(self, analytics_engine, sample_conversations):
        """Test quality trends analysis."""
        trends = analytics_engine.get_quality_trends(days=1, metric="faithfulness")

        assert "avg_score" in trends
        assert trends["avg_score"] > 0
        assert "time_series" in trends
        assert "trend" in trends
        assert trends["trend"] in ["improving", "declining", "stable"]

    def test_get_performance_trends(self, analytics_engine, sample_conversations):
        """Test performance analysis."""
        performance = analytics_engine.get_performance_trends(days=1)

        assert "avg_latency_ms" in performance
        assert performance["avg_latency_ms"] > 0
        assert "p95_latency_ms" in performance
        assert "p99_latency_ms" in performance

    def test_get_query_patterns(self, analytics_engine, sample_conversations):
        """Test query pattern identification."""
        patterns = analytics_engine.get_query_patterns(limit=10, min_count=1)

        assert len(patterns) > 0
        assert "question" in patterns[0]
        assert "count" in patterns[0]

    def test_get_user_engagement(self, analytics_engine, sample_conversations):
        """Test user engagement metrics."""
        engagement = analytics_engine.get_user_engagement(days=1)

        assert engagement["total_sessions"] >= 1
        assert engagement["total_users"] >= 1

    def test_get_failure_analysis(self, analytics_engine, sample_conversations):
        """Test failure analysis."""
        failures = analytics_engine.get_failure_analysis(days=1, low_quality_threshold=0.9)

        assert "total_low_quality" in failures
        assert "low_quality_rate" in failures
        assert "failed_queries" in failures

    def test_invalid_metric(self, analytics_engine):
        """Test invalid metric raises error."""
        with pytest.raises(ValueError):
            analytics_engine.get_quality_trends(days=7, metric="invalid_metric")

    def test_invalid_period(self, analytics_engine):
        """Test invalid period raises error."""
        with pytest.raises(ValueError):
            analytics_engine.get_query_volume(period="invalid_period")


# ============================================================================
# FeedbackCollector Tests
# ============================================================================


class TestFeedbackCollector:
    """Test FeedbackCollector functionality."""

    def test_add_feedback_thumbs_up(self, feedback_collector, conversation_logger):
        """Test thumbs up feedback."""
        # Create conversation
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        # Add feedback
        success = feedback_collector.add_feedback(1, "thumbs_up")
        assert success is True

    def test_add_feedback_rating(self, feedback_collector, conversation_logger):
        """Test rating feedback."""
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        success = feedback_collector.add_feedback(
            1, "rating", rating=4, comment="Good answer"
        )
        assert success is True

    def test_invalid_feedback_type(self, feedback_collector, conversation_logger):
        """Test invalid feedback type raises error."""
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        with pytest.raises(ValueError):
            feedback_collector.add_feedback(1, "invalid_type")

    def test_invalid_rating(self, feedback_collector, conversation_logger):
        """Test invalid rating raises error."""
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        with pytest.raises(ValueError):
            feedback_collector.add_feedback(1, "rating", rating=6)

    def test_get_feedback_stats(self, feedback_collector, conversation_logger):
        """Test feedback statistics."""
        # Create conversations with feedback
        for i in range(5):
            conversation_logger.log_conversation(
                question=f"Test {i}?",
                answer=f"Answer {i}",
                contexts=[],
            )
        conversation_logger.flush()
        time.sleep(0.1)

        # Add feedback
        feedback_collector.add_feedback(1, "thumbs_up")
        feedback_collector.add_feedback(2, "thumbs_up")
        feedback_collector.add_feedback(3, "thumbs_down")

        stats = feedback_collector.get_feedback_stats(days=1)

        assert stats["total_conversations"] == 5
        assert stats["total_feedback"] == 3
        assert stats["thumbs_up"] == 2
        assert stats["thumbs_down"] == 1

    def test_get_low_rated_responses(self, feedback_collector, conversation_logger):
        """Test low-rated response retrieval."""
        # Create conversation
        conversation_logger.log_conversation(
            question="Test?",
            answer="Answer",
            contexts=[],
        )
        conversation_logger.flush()
        time.sleep(0.1)

        # Add low rating
        feedback_collector.add_feedback(1, "rating", rating=2, comment="Not good")

        low_rated = feedback_collector.get_low_rated_responses(days=1, max_rating=2)

        assert len(low_rated) == 1
        assert low_rated[0]["rating"] == 2

    def test_feedback_trends(self, feedback_collector, conversation_logger):
        """Test feedback trends analysis."""
        # Create conversations with feedback
        for i in range(3):
            conversation_logger.log_conversation(
                question=f"Test {i}?",
                answer=f"Answer {i}",
                contexts=[],
            )
        conversation_logger.flush()
        time.sleep(0.1)

        feedback_collector.add_feedback(1, "thumbs_up")
        feedback_collector.add_feedback(2, "thumbs_up")
        feedback_collector.add_feedback(3, "thumbs_down")

        trends = feedback_collector.get_feedback_trends(days=1)

        assert "time_series" in trends
        assert "trend" in trends


# ============================================================================
# ReportGenerator Tests
# ============================================================================


class TestReportGenerator:
    """Test ReportGenerator functionality."""

    def test_generate_daily_report(self, report_generator, sample_conversations):
        """Test daily report generation."""
        report = report_generator.generate_daily_report()

        assert report["report_type"] == "daily"
        assert "volume" in report
        assert "quality" in report
        assert "performance" in report
        assert "feedback" in report

    def test_generate_weekly_report(self, report_generator, sample_conversations):
        """Test weekly report generation."""
        report = report_generator.generate_weekly_report()

        assert report["report_type"] == "weekly"
        assert "volume" in report
        assert "quality_trends" in report
        assert "engagement" in report

    def test_generate_monthly_report(self, report_generator, sample_conversations):
        """Test monthly report generation."""
        report = report_generator.generate_monthly_report()

        assert report["report_type"] == "monthly"
        assert "volume" in report
        assert "quality_trends" in report

    def test_generate_quality_report(self, report_generator, sample_conversations):
        """Test quality report generation."""
        report = report_generator.generate_quality_report(days=1)

        assert report["report_type"] == "quality"
        assert "metrics" in report
        assert "faithfulness" in report["metrics"]

    def test_generate_performance_report(self, report_generator, sample_conversations):
        """Test performance report generation."""
        report = report_generator.generate_performance_report(days=1)

        assert report["report_type"] == "performance"
        assert "latency" in report
        assert "throughput" in report

    def test_export_json(self, report_generator, sample_conversations, tmp_path):
        """Test JSON export."""
        report = report_generator.generate_daily_report()
        output_path = tmp_path / "report.json"

        report_generator.export_json(report, output_path)

        assert output_path.exists()
        import json
        with open(output_path) as f:
            loaded = json.load(f)
        assert loaded["report_type"] == "daily"

    def test_export_html(self, report_generator, sample_conversations, tmp_path):
        """Test HTML export."""
        report = report_generator.generate_daily_report()
        output_path = tmp_path / "report.html"

        report_generator.export_html(report, output_path)

        assert output_path.exists()
        content = output_path.read_text()
        assert "<!DOCTYPE html>" in content
        assert "RAG Analytics Report" in content
