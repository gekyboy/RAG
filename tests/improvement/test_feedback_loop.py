"""
Unit tests for FeedbackLoop.

Tests feedback collection, analysis, pattern detection, and improvement suggestions.
"""

import pytest
from pathlib import Path
from datetime import datetime, timedelta
import tempfile
import shutil

from rag.improvement.feedback_loop import (
    FeedbackLoop,
    FeedbackRecord,
    FeedbackAnalysis,
    FailurePattern,
    ImprovementSuggestion,
)
from rag.evaluation.metrics import MetricResult


@pytest.fixture
def temp_storage():
    """Create temporary storage for feedback records."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir)


@pytest.fixture
def feedback_loop(temp_storage):
    """Create FeedbackLoop instance."""
    return FeedbackLoop(storage_path=temp_storage)


class TestFeedbackLoop:
    """Test suite for FeedbackLoop."""

    def test_initialization(self, feedback_loop, temp_storage):
        """Test feedback loop initialization."""
        assert feedback_loop.storage_path == temp_storage
        assert (temp_storage / "feedback_records.jsonl").exists()

    def test_record_feedback(self, feedback_loop):
        """Test recording feedback."""
        # Arrange
        ragas_metrics = [
            MetricResult(name="faithfulness", value=0.85),
            MetricResult(name="answer_relevancy", value=0.90),
        ]

        # Act
        record = feedback_loop.record_feedback(
            feedback_id="test-001",
            session_id="session-123",
            question="What is the test question?",
            answer="This is a test answer.",
            contexts=["Context 1", "Context 2"],
            latency_ms=250.5,
            config_snapshot={"top_k": 5},
            rating=4,
            thumbs="up",
            ragas_metrics=ragas_metrics,
        )

        # Assert
        assert record.feedback_id == "test-001"
        assert record.session_id == "session-123"
        assert record.rating == 4
        assert record.thumbs == "up"
        assert len(record.ragas_metrics) == 2
        assert record.get_metric_value("faithfulness") == 0.85

    def test_load_feedback(self, feedback_loop):
        """Test loading feedback records."""
        # Arrange - create multiple records
        for i in range(5):
            feedback_loop.record_feedback(
                feedback_id=f"test-{i:03d}",
                session_id=f"session-{i}",
                question=f"Question {i}",
                answer=f"Answer {i}",
                contexts=[f"Context {i}"],
                latency_ms=100 + i * 50,
                config_snapshot={},
            )

        # Act
        records = feedback_loop.load_feedback()

        # Assert
        assert len(records) == 5
        assert all(isinstance(r, FeedbackRecord) for r in records)

    def test_load_feedback_with_date_filter(self, feedback_loop):
        """Test loading feedback with date filters."""
        # Arrange
        now = datetime.now()
        feedback_loop.record_feedback(
            feedback_id="recent",
            session_id="s1",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
        )

        # Act - filter from future (should get nothing)
        future_date = now + timedelta(days=1)
        records = feedback_loop.load_feedback(start_date=future_date)

        # Assert
        assert len(records) == 0

        # Act - filter from past (should get record)
        past_date = now - timedelta(days=1)
        records = feedback_loop.load_feedback(start_date=past_date)
        assert len(records) == 1

    def test_is_low_quality_by_thumbs(self, feedback_loop):
        """Test low quality detection by thumbs down."""
        # Arrange
        record = feedback_loop.record_feedback(
            feedback_id="low-quality",
            session_id="s1",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
            thumbs="down",
        )

        # Act & Assert
        assert record.is_low_quality()

    def test_is_low_quality_by_rating(self, feedback_loop):
        """Test low quality detection by low rating."""
        # Arrange
        record = feedback_loop.record_feedback(
            feedback_id="low-rating",
            session_id="s1",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
            rating=2,  # Low rating
        )

        # Act & Assert
        assert record.is_low_quality()

    def test_is_low_quality_by_metrics(self, feedback_loop):
        """Test low quality detection by RAGAS metrics."""
        # Arrange
        ragas_metrics = [
            MetricResult(name="faithfulness", value=0.3),  # Below 0.5 threshold
        ]

        record = feedback_loop.record_feedback(
            feedback_id="low-metrics",
            session_id="s1",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
            ragas_metrics=ragas_metrics,
        )

        # Act & Assert
        assert record.is_low_quality(threshold=0.5)

    def test_analyze_feedback_empty(self, feedback_loop):
        """Test feedback analysis with no data."""
        # Act
        analysis = feedback_loop.analyze_feedback(lookback_days=7)

        # Assert
        assert analysis.total_feedback == 0
        assert analysis.low_quality_count == 0
        assert analysis.low_quality_rate == 0.0

    def test_analyze_feedback_with_data(self, feedback_loop):
        """Test feedback analysis with mixed quality data."""
        # Arrange - add good and bad feedback
        # Good feedback
        for i in range(3):
            feedback_loop.record_feedback(
                feedback_id=f"good-{i}",
                session_id=f"s{i}",
                question="Q",
                answer="A",
                contexts=["C"],
                latency_ms=200,
                config_snapshot={},
                rating=5,
                thumbs="up",
                ragas_metrics=[
                    MetricResult(name="faithfulness", value=0.9),
                    MetricResult(name="answer_relevancy", value=0.85),
                ],
            )

        # Bad feedback
        for i in range(2):
            feedback_loop.record_feedback(
                feedback_id=f"bad-{i}",
                session_id=f"sb{i}",
                question="Q",
                answer="A",
                contexts=["C"],
                latency_ms=200,
                config_snapshot={},
                rating=2,
                thumbs="down",
                ragas_metrics=[
                    MetricResult(name="faithfulness", value=0.3),
                ],
            )

        # Act
        analysis = feedback_loop.analyze_feedback(lookback_days=7)

        # Assert
        assert analysis.total_feedback == 5
        assert analysis.low_quality_count == 2
        assert analysis.low_quality_rate == 0.4  # 2/5
        assert analysis.avg_faithfulness > 0  # Should have average
        assert analysis.avg_rating is not None

    def test_identify_failure_patterns(self, feedback_loop):
        """Test failure pattern identification."""
        # Arrange - create feedback with low faithfulness (hallucination pattern)
        for i in range(5):
            feedback_loop.record_feedback(
                feedback_id=f"hallucination-{i}",
                session_id=f"s{i}",
                question=f"Hallucination question {i}",
                answer="Hallucinated answer",
                contexts=["Context"],
                latency_ms=200,
                config_snapshot={},
                thumbs="down",
                ragas_metrics=[
                    MetricResult(name="faithfulness", value=0.2),  # Very low
                ],
            )

        # Act
        analysis = feedback_loop.analyze_feedback(lookback_days=7)

        # Assert
        assert len(analysis.failure_patterns) > 0
        hallucination_pattern = next(
            (p for p in analysis.failure_patterns if p.pattern_type == "HALLUCINATION"),
            None,
        )
        assert hallucination_pattern is not None
        assert hallucination_pattern.frequency >= 3

    def test_generate_suggestions(self, feedback_loop):
        """Test improvement suggestion generation."""
        # Arrange - create feedback with retrieval issues
        for i in range(5):
            feedback_loop.record_feedback(
                feedback_id=f"retrieval-{i}",
                session_id=f"s{i}",
                question=f"Question {i}",
                answer="Incomplete answer",
                contexts=["Insufficient context"],
                latency_ms=200,
                config_snapshot={},
                thumbs="down",
                ragas_metrics=[
                    MetricResult(name="context_recall", value=0.3),  # Low recall
                ],
            )

        # Act
        analysis = feedback_loop.analyze_feedback(lookback_days=7)

        # Assert
        assert len(analysis.improvement_suggestions) > 0

        # Check for retrieval suggestion
        retrieval_suggestion = next(
            (s for s in analysis.improvement_suggestions if s.suggestion_type == "RETRIEVAL"),
            None,
        )
        assert retrieval_suggestion is not None
        assert "top_k" in retrieval_suggestion.config_changes or "multi_query" in retrieval_suggestion.config_changes

    def test_get_low_quality_responses(self, feedback_loop):
        """Test getting low quality responses for review."""
        # Arrange
        # Add mix of good and bad
        feedback_loop.record_feedback(
            feedback_id="good",
            session_id="s1",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
            rating=5,
        )

        feedback_loop.record_feedback(
            feedback_id="bad",
            session_id="s2",
            question="Q",
            answer="A",
            contexts=["C"],
            latency_ms=100,
            config_snapshot={},
            rating=1,
        )

        # Act
        low_quality = feedback_loop.get_low_quality_responses(lookback_days=1)

        # Assert
        assert len(low_quality) == 1
        assert low_quality[0].feedback_id == "bad"
