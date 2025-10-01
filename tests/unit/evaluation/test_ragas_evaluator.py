"""
Unit tests for RAGAS evaluator.

Tests RAGAS metrics computation without requiring Ollama.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from rag.core.config import OllamaConfig, RAGASConfig
from rag.evaluation.ragas_evaluator import RAGASEvaluator


@pytest.fixture
def ollama_config():
    """Fixture for Ollama config."""
    return OllamaConfig(
        host="http://localhost:11434",
        timeout=30,
        max_retries=3,
        embedding_model="bge-m3:latest",
        generation_model="llama3:8b",
    )


@pytest.fixture
def ragas_config():
    """Fixture for RAGAS config."""
    return RAGASConfig(
        enabled=True,
        metrics=["faithfulness", "answer_relevancy", "context_precision", "context_recall"],
        temperature=0.0,
        batch_size=10,
    )


@pytest.fixture
def mock_ollama_client():
    """Mock OllamaClient for testing."""
    with patch('rag.evaluation.ragas_evaluator.OllamaClient') as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        yield mock_client


class TestRAGASEvaluator:
    """Test RAGAS evaluator."""

    def test_initialization(self, ollama_config, ragas_config, mock_ollama_client):
        """Test evaluator initialization."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        assert evaluator.ollama_config == ollama_config
        assert evaluator.ragas_config == ragas_config
        assert evaluator.model == ollama_config.generation_model

    def test_extract_statements(self, ollama_config, ragas_config, mock_ollama_client):
        """Test statement extraction from text."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        text = "This is statement one. This is statement two! And here's a third statement?"
        statements = evaluator._extract_statements(text)

        assert len(statements) == 3
        assert "statement one" in statements[0].lower()
        assert "statement two" in statements[1].lower()
        assert "third statement" in statements[2].lower()

    def test_extract_numeric_score(self, ollama_config, ragas_config, mock_ollama_client):
        """Test numeric score extraction."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        # Test various formats
        assert evaluator._extract_numeric_score("The score is 8.5 out of 10") == 8.5
        assert evaluator._extract_numeric_score("Score: 7") == 7.0
        assert evaluator._extract_numeric_score("10") == 10.0
        assert evaluator._extract_numeric_score("No numbers here") == 5.0  # Default to middle

        # Test clamping
        assert evaluator._extract_numeric_score("15", max_value=10) == 10.0
        # Note: Regex extracts absolute value, so -5 becomes 5
        assert evaluator._extract_numeric_score("-5", max_value=10) == 5.0

    def test_evaluate_all_metrics_called(self, ollama_config, ragas_config, mock_ollama_client):
        """Test that evaluate_all calls all enabled metrics."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        # Mock individual metric methods
        with patch.object(evaluator, 'evaluate_faithfulness', return_value=0.8) as mock_faith, \
             patch.object(evaluator, 'evaluate_answer_relevancy', return_value=0.9) as mock_rel, \
             patch.object(evaluator, 'evaluate_context_precision', return_value=0.7) as mock_prec, \
             patch.object(evaluator, 'evaluate_context_recall', return_value=0.85) as mock_rec:

            results = evaluator.evaluate_all(
                question="What is X?",
                answer="X is Y.",
                contexts=["Context 1", "Context 2"],
            )

            # Verify all metrics were called
            mock_faith.assert_called_once()
            mock_rel.assert_called_once()
            mock_prec.assert_called_once()
            mock_rec.assert_called_once()

            # Verify results
            assert len(results) == 4
            metric_names = [r.name for r in results]
            assert "faithfulness" in metric_names
            assert "answer_relevancy" in metric_names
            assert "context_precision" in metric_names
            assert "context_recall" in metric_names

    def test_evaluate_faithfulness_empty_answer(self, ollama_config, ragas_config, mock_ollama_client):
        """Test faithfulness with empty answer."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        faithfulness = evaluator.evaluate_faithfulness(
            answer="",
            contexts=["Some context"],
        )

        # Empty answer is technically faithful (nothing to contradict)
        assert faithfulness == 1.0

    def test_context_precision_empty_contexts(self, ollama_config, ragas_config, mock_ollama_client):
        """Test context precision with no contexts."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        precision = evaluator.evaluate_context_precision(
            question="What is X?",
            contexts=[],
        )

        # No contexts = zero precision
        assert precision == 0.0


@pytest.mark.integration
class TestRAGASEvaluatorIntegration:
    """Integration tests requiring Ollama."""

    @pytest.mark.skip(reason="Integration test - requires Ollama running")
    def test_full_evaluation(self, ollama_config, ragas_config):
        """Test full evaluation with real Ollama calls."""
        evaluator = RAGASEvaluator(ollama_config, ragas_config)

        question = "What is the speed of light?"
        answer = "The speed of light is approximately 299,792,458 meters per second."
        contexts = [
            "The speed of light in vacuum is exactly 299,792,458 meters per second.",
            "Light travels at different speeds through different materials.",
        ]

        try:
            results = evaluator.evaluate_all(
                question=question,
                answer=answer,
                contexts=contexts,
            )

            # Verify we got results
            assert len(results) > 0

            # Verify all metrics are in 0-1 range
            for result in results:
                assert 0.0 <= result.value <= 1.0

        finally:
            evaluator.close()


