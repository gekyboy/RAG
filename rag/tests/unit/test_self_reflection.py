"""
Unit tests for self-reflection module.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from rag.generation.self_reflection import (
    SelfReflectionValidator,
    ReflectionConfig,
    CritiqueResult,
)


@pytest.fixture
def reflection_config():
    """Default reflection configuration."""
    return ReflectionConfig(
        enable_reflection=True,
        max_reflection_iterations=2,
        reflection_threshold=0.7
    )


@pytest.fixture
def validator(reflection_config):
    """Self-reflection validator with mocked client."""
    with patch('rag.generation.self_reflection.OllamaClient') as mock_client:
        validator = SelfReflectionValidator(config=reflection_config)
        validator.client = mock_client.return_value
        return validator


@pytest.fixture
def sample_contexts():
    """Sample contexts for testing."""
    return [
        {
            "text": "The value of X is 42.",
            "metadata": {"source": "doc1.txt"},
            "score": 0.9
        },
        {
            "text": "X was measured at 42 units.",
            "metadata": {"source": "doc2.txt"},
            "score": 0.8
        }
    ]


def test_critique_disabled(validator, sample_contexts):
    """Test critique when reflection is disabled."""
    validator.config.enable_reflection = False

    result = validator.critique(
        question="What is X?",
        answer="X is 42",
        contexts=sample_contexts
    )

    assert result.score == 1.0
    assert result.is_acceptable is True
    assert len(result.issues) == 0


def test_critique_success(validator, sample_contexts):
    """Test successful critique."""
    # Mock LLM response
    validator.client.generate_json.return_value = {
        "score": 0.85,
        "is_acceptable": True,
        "issues": [],
        "hallucinations": [],
        "unsupported_claims": [],
        "missing_context": [],
        "explanation": "Good answer"
    }

    result = validator.critique(
        question="What is X?",
        answer="X is 42 according to the documentation.",
        contexts=sample_contexts
    )

    assert result.score == 0.85
    assert result.is_acceptable is True
    assert len(result.issues) == 0
    validator.client.generate_json.assert_called_once()


def test_critique_with_issues(validator, sample_contexts):
    """Test critique that finds issues."""
    validator.client.generate_json.return_value = {
        "score": 0.5,
        "is_acceptable": False,
        "issues": ["Answer too vague", "Missing details"],
        "hallucinations": ["Claimed Y which is not in context"],
        "unsupported_claims": ["Statement about Z"],
        "missing_context": ["Important detail from doc1"],
        "explanation": "Multiple issues found"
    }

    result = validator.critique(
        question="What is X?",
        answer="X is something",
        contexts=sample_contexts
    )

    assert result.score == 0.5
    assert result.is_acceptable is False
    assert len(result.issues) == 2
    assert len(result.hallucinations) == 1
    assert len(result.unsupported_claims) == 1
    assert len(result.missing_context) == 1


def test_critique_handles_error(validator, sample_contexts):
    """Test critique error handling."""
    validator.client.generate_json.side_effect = Exception("LLM error")

    result = validator.critique(
        question="What is X?",
        answer="X is 42",
        contexts=sample_contexts
    )

    # Should return conservative critique on error
    assert result.score == 0.5
    assert result.is_acceptable is False
    assert len(result.issues) == 1
    assert "Critique failed" in result.issues[0]


def test_validate_and_regenerate_no_regeneration_needed(validator, sample_contexts):
    """Test validation that passes immediately."""
    # Mock successful critique
    validator.client.generate_json.return_value = {
        "score": 0.9,
        "is_acceptable": True,
        "issues": [],
        "hallucinations": [],
        "unsupported_claims": [],
        "missing_context": []
    }

    mock_generator = Mock()
    mock_prompt_builder = Mock()

    answer, was_regen, iters, critiques = validator.validate_and_regenerate(
        question="What is X?",
        answer="X is 42 [1]",
        contexts=sample_contexts,
        generator=mock_generator,
        prompt_builder=mock_prompt_builder
    )

    assert answer == "X is 42 [1]"
    assert was_regen is False
    assert iters == 0
    assert len(critiques) == 1
    mock_generator.generate.assert_not_called()


def test_validate_and_regenerate_with_regeneration(validator, sample_contexts):
    """Test validation that requires regeneration."""
    # First critique fails, second succeeds
    validator.client.generate_json.side_effect = [
        {
            "score": 0.5,
            "is_acceptable": False,
            "issues": ["Too vague"],
            "hallucinations": [],
            "unsupported_claims": [],
            "missing_context": []
        },
        {
            "score": 0.85,
            "is_acceptable": True,
            "issues": [],
            "hallucinations": [],
            "unsupported_claims": [],
            "missing_context": []
        }
    ]

    mock_generator = Mock()
    mock_generator.generate.return_value = "X is 42, as documented in [1]"
    mock_prompt_builder = Mock()
    mock_prompt_builder.build.return_value = "Base prompt"

    answer, was_regen, iters, critiques = validator.validate_and_regenerate(
        question="What is X?",
        answer="X is something",
        contexts=sample_contexts,
        generator=mock_generator,
        prompt_builder=mock_prompt_builder
    )

    assert answer == "X is 42, as documented in [1]"
    assert was_regen is True
    assert iters == 1
    assert len(critiques) == 2
    mock_generator.generate.assert_called_once()


def test_validate_and_regenerate_max_iterations(validator, sample_contexts):
    """Test validation hitting max iterations."""
    # All critiques fail
    validator.client.generate_json.return_value = {
        "score": 0.5,
        "is_acceptable": False,
        "issues": ["Still bad"],
        "hallucinations": [],
        "unsupported_claims": [],
        "missing_context": []
    }

    mock_generator = Mock()
    mock_generator.generate.return_value = "Still not good enough"
    mock_prompt_builder = Mock()
    mock_prompt_builder.build.return_value = "Base prompt"

    answer, was_regen, iters, critiques = validator.validate_and_regenerate(
        question="What is X?",
        answer="Bad answer",
        contexts=sample_contexts,
        generator=mock_generator,
        prompt_builder=mock_prompt_builder
    )

    # Should return last attempt even if not perfect
    assert was_regen is True
    assert iters >= 1  # At least one regeneration attempt
    assert iters <= validator.config.max_reflection_iterations
    assert len(critiques) >= 2  # Initial + at least one regen


def test_reflection_disabled(sample_contexts):
    """Test with reflection completely disabled."""
    config = ReflectionConfig(enable_reflection=False)

    with patch('rag.generation.self_reflection.OllamaClient'):
        validator = SelfReflectionValidator(config=config)

        mock_generator = Mock()
        mock_prompt_builder = Mock()

        answer, was_regen, iters, critiques = validator.validate_and_regenerate(
            question="What is X?",
            answer="X is 42",
            contexts=sample_contexts,
            generator=mock_generator,
            prompt_builder=mock_prompt_builder
        )

        assert answer == "X is 42"
        assert was_regen is False
        assert iters == 0
        assert len(critiques) == 0


def test_critique_result_model():
    """Test CritiqueResult model validation."""
    result = CritiqueResult(
        score=0.75,
        is_acceptable=True,
        issues=["minor issue"],
        hallucinations=[],
        unsupported_claims=[],
        missing_context=[]
    )

    assert result.score == 0.75
    assert result.is_acceptable is True

    # Test score validation
    with pytest.raises(Exception):
        CritiqueResult(
            score=1.5,  # Invalid: >1.0
            is_acceptable=True,
            issues=[],
            hallucinations=[],
            unsupported_claims=[],
            missing_context=[]
        )


def test_format_contexts(validator, sample_contexts):
    """Test context formatting."""
    formatted = validator._format_contexts(sample_contexts)

    assert "[Context 1]" in formatted
    assert "[Context 2]" in formatted
    assert "The value of X is 42" in formatted
    assert "X was measured at 42" in formatted
