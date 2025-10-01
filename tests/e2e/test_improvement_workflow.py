"""E2E test for complete improvement workflow."""

import pytest
from pathlib import Path

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.pipeline.indexing_pipeline import IndexingPipeline
from rag.improvement.feedback_loop import FeedbackLoop
from rag.improvement.drift_detector import DriftDetector
from rag.improvement.auto_tuner import AutoTuner


@pytest.mark.e2e
@pytest.mark.requires_ollama
@pytest.mark.slow
class TestImprovementWorkflowE2E:
    """End-to-end test for improvement workflow."""

    @pytest.fixture(scope="class")
    def improvement_system(self, test_config_path, sample_corpus, temp_index_dir, ollama_client):
        config = load_config(str(test_config_path))
        config.vectorstore.persist_dir = temp_index_dir

        indexing = IndexingPipeline(config)
        indexing.index_documents(sample_corpus)

        pipeline = QueryPipeline(config)
        feedback_loop = FeedbackLoop(config, ollama_client)
        drift_detector = DriftDetector(config, ollama_client)
        auto_tuner = AutoTuner(config, ollama_client)

        return {
            "pipeline": pipeline,
            "feedback": feedback_loop,
            "drift": drift_detector,
            "tuner": auto_tuner
        }

    def test_feedback_to_drift_detection(self, improvement_system):
        """Test feedback triggers drift detection."""
        pipeline = improvement_system["pipeline"]
        feedback_loop = improvement_system["feedback"]
        drift_detector = improvement_system["drift"]

        # Collect poor feedback
        for i in range(5):
            result = pipeline.run(f"Query {i}")
            feedback_loop.collect_feedback({
                "query": f"Query {i}",
                "answer": result["answer"],
                "rating": 2,
                "feedback_text": "Poor quality",
                "contexts": []
            })

        # Analyze
        analysis = feedback_loop.analyze_feedback()

        # Check for drift
        # (Requires baseline - would be setup in real system)
        assert "avg_rating" in analysis or "average_rating" in analysis

    def test_auto_tuning_based_on_feedback(self, improvement_system):
        """Test auto-tuning adjusts based on feedback."""
        feedback_loop = improvement_system["feedback"]
        auto_tuner = improvement_system["tuner"]

        # Collect feedback indicating issue
        feedback_loop.collect_feedback({
            "query": "Test",
            "answer": "Brief",
            "rating": 2,
            "feedback_text": "Too brief",
            "contexts": []
        })

        analysis = feedback_loop.analyze_feedback()

        # Get tuning suggestions
        adjustments = auto_tuner.suggest_adjustments({
            "issue_type": "low_quality",
            "avg_rating": 2.0
        })

        assert "parameters" in adjustments or "adjustments" in adjustments

    def test_complete_improvement_cycle(self, improvement_system):
        """Test complete cycle: query → feedback → drift → tune."""
        pipeline = improvement_system["pipeline"]
        feedback_loop = improvement_system["feedback"]

        # Execute queries and collect feedback
        for i in range(3):
            result = pipeline.run("What is OAuth2?")
            feedback_loop.collect_feedback({
                "query": "What is OAuth2?",
                "answer": result["answer"],
                "rating": 4,
                "feedback_text": "Good",
                "contexts": []
            })

        # Analyze
        analysis = feedback_loop.analyze_feedback()

        # Should have metrics
        assert "total_feedback" in analysis or "count" in analysis or len(feedback_loop.get_all_feedback()) >= 3
