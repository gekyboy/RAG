"""Integration tests for RAGAS evaluation."""

import pytest
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config
from rag.evaluation.ragas_evaluator import RAGASEvaluator


@pytest.mark.integration
@pytest.mark.requires_ollama
class TestEvaluationIntegration:
    """Test RAGAS evaluation integration."""

    @pytest.fixture
    def ragas_evaluator(self, test_config: Any, ollama_client):
        """Create RAGAS evaluator."""
        if hasattr(test_config, 'evaluation') and test_config.evaluation:
            ragas_config = test_config.evaluation.ragas
        else:
            from rag.core.config import RAGASConfig
            ragas_config = RAGASConfig()

        return RAGASEvaluator(
            ollama_config=test_config.ollama,
            ragas_config=ragas_config
        )

    def test_faithfulness_evaluation(
        self,
        ragas_evaluator: RAGASEvaluator,
        sample_contexts: List[str]
    ):
        """Test faithfulness metric."""
        # Arrange
        faithful_answer = "OAuth2 enables delegated access without sharing passwords."
        unfaithful_answer = "OAuth2 was invented in 2025 and requires blockchain."

        # Act
        faithful_score = ragas_evaluator.evaluate_faithfulness(
            faithful_answer, sample_contexts
        )
        unfaithful_score = ragas_evaluator.evaluate_faithfulness(
            unfaithful_answer, sample_contexts
        )

        # Assert
        assert 0 <= faithful_score <= 1
        assert 0 <= unfaithful_score <= 1
        assert faithful_score > unfaithful_score, "Faithful answer should score higher"

    def test_answer_relevancy_evaluation(
        self,
        ragas_evaluator: RAGASEvaluator
    ):
        """Test answer relevancy metric."""
        # Arrange
        question = "How does OAuth2 work?"
        relevant_answer = "OAuth2 works by exchanging authorization codes for access tokens."
        irrelevant_answer = "The sky is blue and grass is green."

        # Act
        relevant_score = ragas_evaluator.evaluate_answer_relevancy(
            question, relevant_answer
        )
        irrelevant_score = ragas_evaluator.evaluate_answer_relevancy(
            question, irrelevant_answer
        )

        # Assert
        assert 0 <= relevant_score <= 1
        assert 0 <= irrelevant_score <= 1
        assert relevant_score > irrelevant_score

    def test_context_precision_evaluation(
        self,
        ragas_evaluator: RAGASEvaluator
    ):
        """Test context precision metric."""
        # Arrange
        question = "How does OAuth2 authentication work?"
        relevant_contexts = [
            "OAuth2 is an authorization framework.",
            "OAuth2 uses access tokens for API requests."
        ]
        mixed_contexts = relevant_contexts + [
            "Python is a programming language.",
            "The weather is nice today."
        ]

        # Act
        relevant_precision = ragas_evaluator.evaluate_context_precision(
            question, relevant_contexts
        )
        mixed_precision = ragas_evaluator.evaluate_context_precision(
            question, mixed_contexts
        )

        # Assert
        assert 0 <= relevant_precision <= 1
        assert 0 <= mixed_precision <= 1
        assert relevant_precision >= mixed_precision

    def test_evaluate_all_metrics(
        self,
        ragas_evaluator: RAGASEvaluator,
        sample_contexts: List[str]
    ):
        """Test evaluating all RAGAS metrics."""
        # Arrange
        question = "What is OAuth2?"
        answer = "OAuth2 is an authorization framework for delegated access."
        expected_answer = "OAuth2 enables applications to access user accounts without passwords."

        # Act
        metrics = ragas_evaluator.evaluate_all(
            question=question,
            answer=answer,
            contexts=sample_contexts,
            expected_answer=expected_answer
        )

        # Assert
        assert len(metrics) > 0

        metric_names = [m.name for m in metrics]
        assert "faithfulness" in metric_names
        assert "answer_relevancy" in metric_names

        for metric in metrics:
            assert 0 <= metric.value <= 1, f"{metric.name} score out of range"
