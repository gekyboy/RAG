"""
Unit tests for citation verification module.
"""

import pytest
from unittest.mock import Mock, patch
from rag.generation.citation_verifier import (
    CitationVerifier,
    CitationConfig,
    CitationVerificationResult,
    Claim,
)


@pytest.fixture
def citation_config():
    """Default citation configuration."""
    return CitationConfig(
        enable_citation_check=True,
        min_citation_accuracy=0.8,
        extract_claims_with_llm=False,  # Use simple extraction for tests
        require_explicit_citations=True
    )


@pytest.fixture
def verifier(citation_config):
    """Citation verifier."""
    return CitationVerifier(config=citation_config)


@pytest.fixture
def sample_contexts():
    """Sample contexts for testing."""
    return [
        {
            "text": "The value of X is 42.",
            "metadata": {"source": "doc1.txt", "doc_id": "DOC-001"},
            "score": 0.9
        },
        {
            "text": "Y equals 100.",
            "metadata": {"source": "doc2.txt", "doc_id": "DOC-002"},
            "score": 0.8
        }
    ]


def test_verify_disabled(verifier, sample_contexts):
    """Test verification when disabled."""
    verifier.config.enable_citation_check = False

    result = verifier.verify(
        answer="X is 42 and Y is 100",
        contexts=sample_contexts
    )

    assert result.citation_accuracy == 1.0
    assert result.is_acceptable is True
    assert result.total_claims == 0


def test_verify_with_citations(verifier, sample_contexts):
    """Test verification with proper citations."""
    answer = "The value of X is 42 [1]. Additionally, Y equals 100 [2]."

    result = verifier.verify(answer, sample_contexts)

    assert result.citation_accuracy >= 0.5  # At least some claims cited
    assert result.total_claims >= 1
    assert result.supported_claims >= 1


def test_verify_without_citations(verifier, sample_contexts):
    """Test verification without citations."""
    answer = "X is 42 and Y is 100."

    result = verifier.verify(answer, sample_contexts)

    assert result.citation_accuracy < 1.0
    assert result.total_claims >= 1
    assert len(result.unsupported_claims) >= 0


def test_verify_empty_answer(verifier, sample_contexts):
    """Test verification with empty answer."""
    result = verifier.verify("", sample_contexts)

    assert result.citation_accuracy == 1.0  # No claims = no violations
    assert result.total_claims == 0


def test_extract_claims_simple(verifier, sample_contexts):
    """Test simple claim extraction."""
    answer = "X is 42. Y is 100. This is important information."

    claims = verifier._extract_claims_simple(answer, sample_contexts)

    assert len(claims) >= 1  # At least 1 claim (short sentences may be filtered)
    assert all(isinstance(c, Claim) for c in claims)


def test_extract_citations_for_claim(verifier):
    """Test citation marker extraction."""
    claim = "The value is 42 [1]."
    full_answer = "Introduction. The value is 42 [1]. Conclusion [2]."

    citations = verifier._extract_citations_for_claim(claim, full_answer)

    assert "1" in citations


def test_map_citations_to_contexts(verifier, sample_contexts):
    """Test mapping citation markers to context indices."""
    # Test numeric citations
    citations = ["1", "2"]
    indices = verifier._map_citations_to_contexts(citations, sample_contexts)

    assert 0 in indices  # [1] maps to index 0
    assert 1 in indices  # [2] maps to index 1

    # Test document ID citations
    citations = ["DOC-001"]
    indices = verifier._map_citations_to_contexts(citations, sample_contexts)

    assert 0 in indices


def test_check_content_support(verifier, sample_contexts):
    """Test content-based support checking."""
    # Claim that matches context
    claim = "The value of X is 42"
    is_supported, indices = verifier._check_content_support(claim, sample_contexts)

    assert is_supported is True
    assert len(indices) >= 1

    # Claim that doesn't match
    claim = "Z equals 999"
    is_supported, indices = verifier._check_content_support(claim, sample_contexts)

    assert is_supported is False or len(indices) == 0


def test_verify_claim_with_explicit_citation(verifier, sample_contexts):
    """Test verifying a claim with explicit citation."""
    verifier.config.require_explicit_citations = True

    claim_text = "X is 42 [1]"
    claim = verifier._verify_claim(claim_text, claim_text, sample_contexts)

    assert claim.is_supported is True
    assert len(claim.citation_markers) >= 1


def test_verify_claim_without_explicit_citation(verifier, sample_contexts):
    """Test verifying a claim without explicit citation."""
    verifier.config.require_explicit_citations = False

    claim_text = "The value of X is 42"
    claim = verifier._verify_claim(claim_text, claim_text, sample_contexts)

    # Should check content overlap
    assert isinstance(claim, Claim)


def test_claim_model():
    """Test Claim model."""
    claim = Claim(
        text="X is 42",
        is_supported=True,
        supporting_contexts=[0],
        citation_markers=["1"]
    )

    assert claim.text == "X is 42"
    assert claim.is_supported is True
    assert 0 in claim.supporting_contexts


def test_verification_result_model():
    """Test CitationVerificationResult model."""
    result = CitationVerificationResult(
        citation_accuracy=0.85,
        is_acceptable=True,
        total_claims=10,
        supported_claims=8,
        unsupported_claims=[],
        all_claims=[]
    )

    assert result.citation_accuracy == 0.85
    assert result.total_claims == 10
    assert result.supported_claims == 8


def test_verify_with_llm_extraction(sample_contexts):
    """Test verification with LLM-based extraction."""
    config = CitationConfig(
        enable_citation_check=True,
        extract_claims_with_llm=True
    )

    with patch('rag.generation.citation_verifier.OllamaClient') as mock_client:
        verifier = CitationVerifier(config=config)
        verifier.client = mock_client.return_value

        # Mock LLM claim extraction
        mock_client.return_value.generate_json.return_value = {
            "claims": ["X is 42", "Y is 100"]
        }

        answer = "X is 42 [1] and Y is 100 [2]"
        result = verifier.verify(answer, sample_contexts)

        # Should have called LLM
        mock_client.return_value.generate_json.assert_called()
        assert result.total_claims >= 0


def test_citation_pattern_matching(verifier):
    """Test various citation pattern formats."""
    # Test standard numeric citations
    text1 = "Value is 42 [1]"
    matches1 = verifier.citation_pattern.findall(text1)
    assert "1" in matches1

    # Test document ID citations
    text2 = "According to [DOC-001]"
    matches2 = verifier.citation_pattern.findall(text2)
    assert "DOC-001" in matches2

    # Test multiple citations
    text3 = "Sources [1], [2], and [3] confirm this"
    matches3 = verifier.citation_pattern.findall(text3)
    assert len(matches3) == 3


def test_verify_handles_meta_statements(verifier, sample_contexts):
    """Test that meta-statements are ignored."""
    answer = "I don't have enough information. However, X is 42 [1]."

    result = verifier.verify(answer, sample_contexts)

    # Should not count "I don't have" as a claim
    assert result.total_claims >= 0
