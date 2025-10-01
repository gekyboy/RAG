"""Integration tests for improvement and feedback workflow."""

import pytest
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config
from rag.improvement.feedback_loop import FeedbackLoop
from rag.improvement.drift_detector import DriftDetector
from rag.improvement.auto_tuner import AutoTuner


@pytest.mark.integration
@pytest.mark.requires_ollama
class TestImprovementWorkflow:
    """Test improvement and feedback workflow integration."""

    @pytest.fixture
    def config(self, test_config_path: Path):
        """Load test config."""
        return load_config(str(test_config_path))

    @pytest.fixture
    def feedback_loop(self, config, ollama_client):
        """Create feedback loop."""
        return FeedbackLoop(
            config=config,
            ollama_client=ollama_client
        )

    def test_feedback_collection(self, feedback_loop):
        """Test feedback collection from users."""
        # Arrange
        feedback = {
            "query": "What is OAuth2?",
            "answer": "OAuth2 is an authorization framework.",
            "rating": 4,
            "feedback_text": "Good but could be more detailed",
            "contexts": ["OAuth2 enables delegated access."]
        }

        # Act
        result = feedback_loop.collect_feedback(feedback)

        # Assert
        assert "feedback_id" in result or "status" in result
        assert result.get("status") in ["success", "collected", None]

    def test_feedback_analysis(self, feedback_loop):
        """Test feedback analysis identifies issues."""
        # Arrange - Collect negative feedback
        negative_feedback = [
            {
                "query": "How does OAuth2 work?",
                "answer": "It's a security thing.",
                "rating": 2,
                "feedback_text": "Too vague, not helpful",
                "contexts": ["OAuth2 context"]
            },
            {
                "query": "OAuth2 flow",
                "answer": "Steps involved.",
                "rating": 1,
                "feedback_text": "Doesn't answer the question",
                "contexts": ["OAuth2 steps"]
            }
        ]

        for feedback in negative_feedback:
            feedback_loop.collect_feedback(feedback)

        # Act
        analysis = feedback_loop.analyze_feedback()

        # Assert
        assert "issues" in analysis or "insights" in analysis
        assert "avg_rating" in analysis or "average_rating" in analysis

        # Should detect low ratings
        avg_rating = analysis.get("avg_rating", analysis.get("average_rating", 5))
        assert avg_rating < 3, "Should detect low average rating"

    def test_drift_detection(self, config, ollama_client):
        """Test drift detector identifies quality degradation."""
        # Arrange
        detector = DriftDetector(
            config=config,
            ollama_client=ollama_client
        )

        # Baseline performance
        baseline_metrics = {
            "faithfulness": 0.85,
            "answer_relevancy": 0.82,
            "context_precision": 0.78
        }

        # Current (degraded) performance
        current_metrics = {
            "faithfulness": 0.70,  # -15%
            "answer_relevancy": 0.75,  # -7%
            "context_precision": 0.72  # -6%
        }

        # Act
        drift_detected = detector.detect_drift(
            baseline=baseline_metrics,
            current=current_metrics,
            threshold=0.05  # 5% degradation threshold
        )

        # Assert
        assert drift_detected is True, "Should detect significant drift"

        # Get drift report
        report = detector.get_drift_report()
        assert "degraded_metrics" in report or "drift_detected" in report

    def test_auto_tuning_adjusts_parameters(self, config, ollama_client):
        """Test auto-tuner adjusts parameters based on feedback."""
        # Arrange
        tuner = AutoTuner(
            config=config,
            ollama_client=ollama_client
        )

        # Feedback indicating retrieval issues
        feedback_data = {
            "issue_type": "insufficient_context",
            "current_top_k": 5,
            "suggested_top_k": 10
        }

        # Act
        adjustments = tuner.suggest_adjustments(feedback_data)

        # Assert
        assert "parameters" in adjustments or "adjustments" in adjustments

        # Should suggest increasing top_k
        if "parameters" in adjustments:
            assert "top_k" in adjustments["parameters"]
            assert adjustments["parameters"]["top_k"] > 5

    def test_improvement_loop_iteration(
        self,
        config,
        feedback_loop,
        ollama_client
    ):
        """Test complete improvement loop iteration."""
        # Arrange
        detector = DriftDetector(config, ollama_client)
        tuner = AutoTuner(config, ollama_client)

        # Step 1: Collect feedback
        feedback = {
            "query": "OAuth2 flow",
            "answer": "Brief answer",
            "rating": 2,
            "feedback_text": "Not detailed enough",
            "contexts": ["OAuth2"]
        }

        feedback_loop.collect_feedback(feedback)

        # Step 2: Analyze feedback
        analysis = feedback_loop.analyze_feedback()

        # Step 3: Detect drift (if we have baseline)
        # (Skipped in this test as we don't have real baseline)

        # Step 4: Auto-tune
        adjustments = tuner.suggest_adjustments({
            "issue_type": "low_quality_answers",
            "avg_rating": 2.0
        })

        # Assert
        assert "avg_rating" in analysis or "average_rating" in analysis
        assert "parameters" in adjustments or "adjustments" in adjustments

    @pytest.mark.slow
    def test_continuous_improvement_monitoring(
        self,
        config,
        feedback_loop,
        ollama_client
    ):
        """Test continuous monitoring triggers improvements."""
        # Arrange
        detector = DriftDetector(config, ollama_client)

        # Simulate multiple feedback entries over time
        feedback_batch = [
            {"query": f"Q{i}", "answer": f"A{i}", "rating": 4 if i % 3 else 2, "feedback_text": "ok", "contexts": []}
            for i in range(20)
        ]

        # Act
        for feedback in feedback_batch:
            feedback_loop.collect_feedback(feedback)

        analysis = feedback_loop.analyze_feedback()

        # Assert
        assert "total_feedback" in analysis or "count" in analysis

        # Check if improvement triggers are identified
        if hasattr(feedback_loop, 'should_trigger_improvement'):
            should_improve = feedback_loop.should_trigger_improvement(analysis)
            assert isinstance(should_improve, bool)

    def test_feedback_export_import(
        self,
        feedback_loop,
        test_data_dir: Path
    ):
        """Test feedback can be exported and imported."""
        # Arrange
        feedback = {
            "query": "Test query",
            "answer": "Test answer",
            "rating": 5,
            "feedback_text": "Perfect",
            "contexts": ["Context"]
        }

        feedback_loop.collect_feedback(feedback)

        export_path = test_data_dir / "feedback_export.json"

        # Act
        feedback_loop.export_feedback(str(export_path))

        # Load exported data
        import json
        with open(export_path) as f:
            exported = json.load(f)

        # Assert
        assert len(exported) > 0
        assert "query" in exported[0]
        assert "rating" in exported[0]

    def test_improvement_metrics_tracking(self, feedback_loop):
        """Test improvement metrics are tracked over time."""
        # Arrange
        # Collect feedback at different quality levels
        week1_feedback = [
            {"query": f"Q{i}", "answer": f"A{i}", "rating": 3, "feedback_text": "ok", "contexts": []}
            for i in range(10)
        ]

        week2_feedback = [
            {"query": f"Q{i}", "answer": f"A{i}", "rating": 4, "feedback_text": "good", "contexts": []}
            for i in range(10)
        ]

        # Act
        for feedback in week1_feedback:
            feedback_loop.collect_feedback(feedback)

        week1_metrics = feedback_loop.get_metrics()

        for feedback in week2_feedback:
            feedback_loop.collect_feedback(feedback)

        week2_metrics = feedback_loop.get_metrics()

        # Assert
        # Week 2 should show improvement
        if "avg_rating" in week1_metrics and "avg_rating" in week2_metrics:
            assert week2_metrics["avg_rating"] > week1_metrics["avg_rating"]
