"""
Unit tests for source quality scoring module.
"""

import pytest
from rag.generation.source_scorer import (
    SourceScorer,
    SourceScoringConfig,
    SourceQualityScore,
)


@pytest.fixture
def scorer_config():
    """Default source scoring configuration."""
    return SourceScoringConfig(
        use_source_quality=True,
        quality_weight=0.3,
        min_relevance_score=0.3
    )


@pytest.fixture
def scorer(scorer_config):
    """Source scorer instance."""
    return SourceScorer(config=scorer_config)


@pytest.fixture
def sample_contexts():
    """Sample contexts with varying quality."""
    return [
        {
            "text": "According to ISO 9001:2015, quality management systems must...",
            "score": 0.9,
            "metadata": {
                "source": "ISO-9001-2015.pdf",
                "doc_id": "ISO-9001",
                "doc_type": "standard"
            }
        },
        {
            "text": "X is something",
            "score": 0.7,
            "metadata": {
                "source": "unknown.txt"
            }
        },
        {
            "text": "The regulation EN 12345 specifies that measurements must be performed with calibrated instruments. The tolerance is ±0.5mm. Reference codes: A1, B2, C3.",
            "score": 0.85,
            "metadata": {
                "source": "EN-12345-regulation.pdf",
                "doc_id": "EN-12345",
                "doc_type": "regulation",
                "year": 2020
            }
        }
    ]


def test_score_sources_disabled(scorer, sample_contexts):
    """Test scoring when disabled."""
    scorer.config.use_source_quality = False

    scores = scorer.score_sources("test query", sample_contexts)

    # Should return neutral scores
    assert len(scores) == len(sample_contexts)
    for score in scores:
        assert score.relevance == 1.0
        assert score.information_density == 1.0
        assert score.trustworthiness == 1.0


def test_score_sources_enabled(scorer, sample_contexts):
    """Test active source scoring."""
    query = "ISO 9001 quality management"

    scores = scorer.score_sources(query, sample_contexts)

    assert len(scores) == len(sample_contexts)
    for score in scores:
        assert isinstance(score, SourceQualityScore)
        assert 0.0 <= score.overall_quality <= 1.0
        assert 0.0 <= score.combined_score <= 1.0


def test_calculate_relevance(scorer):
    """Test relevance calculation."""
    query_terms = {"iso", "9001", "quality"}

    # High relevance text
    text1 = "ISO 9001 quality management system requirements"
    relevance1 = scorer._calculate_relevance(text1, query_terms)
    assert relevance1 > 0.5

    # Low relevance text
    text2 = "The weather is nice today"
    relevance2 = scorer._calculate_relevance(text2, query_terms)
    assert relevance2 < relevance1


def test_calculate_information_density(scorer):
    """Test information density calculation."""
    # High density: technical content with numbers and codes
    text1 = "ISO 9001:2015 specifies requirements. Tolerance: ±0.5mm. Code: A123-B456."
    density1 = scorer._calculate_information_density(text1)

    # Low density: short vague text
    text2 = "Something happens"
    density2 = scorer._calculate_information_density(text2)

    assert density1 > density2
    assert 0.0 <= density1 <= 1.0
    assert 0.0 <= density2 <= 1.0


def test_calculate_information_density_optimal_length(scorer):
    """Test that optimal length text scores well."""
    # ~300 chars, technical content
    text = """ISO 9001:2015 Quality Management Systems - Requirements.
    This standard specifies requirements for a quality management system.
    Organizations can use it to demonstrate their ability to consistently
    provide products and services. Measurement codes: A1, B2, C3."""

    density = scorer._calculate_information_density(text)

    assert density > 0.5  # Should score reasonably high


def test_calculate_trustworthiness(scorer):
    """Test trustworthiness calculation."""
    # High trust: official standard
    metadata1 = {
        "source": "ISO-9001-2015.pdf",
        "doc_id": "ISO-9001",
        "doc_type": "standard",
        "year": 2015
    }
    text1 = "ISO standard regulation certified"
    trust1 = scorer._calculate_trustworthiness(metadata1, text1)

    # Low trust: minimal metadata
    metadata2 = {"source": "unknown.txt"}
    text2 = "Some information"
    trust2 = scorer._calculate_trustworthiness(metadata2, text2)

    assert trust1 > trust2
    assert trust1 > 0.5  # Should be high
    assert 0.0 <= trust2 <= 1.0


def test_trusted_patterns(scorer):
    """Test trusted pattern recognition."""
    patterns_to_test = [
        ("ISO 9001 standard", True),
        ("Official regulation EN 12345", True),
        ("Certified document UNI EN ISO", True),
        ("Random blog post", False),
    ]

    for text, should_be_trusted in patterns_to_test:
        metadata = {"source": text}
        trust = scorer._calculate_trustworthiness(metadata, text)

        if should_be_trusted:
            assert trust > 0.5
        # Note: untrusted doesn't guarantee low score due to base 0.5


def test_rerank_sources(scorer, sample_contexts):
    """Test source reranking."""
    query = "ISO quality"

    # Score sources
    scores = scorer.score_sources(query, sample_contexts)

    # Rerank
    reranked = scorer.rerank_sources(sample_contexts, scores)

    assert len(reranked) == len(sample_contexts)

    # Check descending order
    for i in range(len(reranked) - 1):
        assert reranked[i]["score"] >= reranked[i + 1]["score"]

    # Check quality_score added to metadata
    for ctx in reranked:
        assert "quality_score" in ctx


def test_filter_low_quality(scorer, sample_contexts):
    """Test filtering low quality sources."""
    scorer.config.min_relevance_score = 0.5

    query = "ISO quality management"

    # Score sources
    scores = scorer.score_sources(query, sample_contexts)

    # Filter
    filtered = scorer.filter_low_quality(sample_contexts, scores)

    # Should have fewer or equal contexts
    assert len(filtered) <= len(sample_contexts)

    # All remaining should be above threshold
    for ctx in filtered:
        quality = ctx["quality_score"]
        assert quality["relevance"] >= scorer.config.min_relevance_score


def test_score_single_source(scorer):
    """Test scoring a single source."""
    query_terms = {"test", "query"}

    context = {
        "text": "This is a test query document with some content.",
        "score": 0.8,
        "metadata": {"source": "test.pdf", "doc_id": "TEST-001"}
    }

    score = scorer._score_single_source(context, query_terms)

    assert isinstance(score, SourceQualityScore)
    assert 0.0 <= score.relevance <= 1.0
    assert 0.0 <= score.information_density <= 1.0
    assert 0.0 <= score.trustworthiness <= 1.0
    assert 0.0 <= score.overall_quality <= 1.0
    assert 0.0 <= score.combined_score <= 1.0


def test_combined_score_calculation(scorer):
    """Test that combined score properly weights retrieval and quality."""
    query_terms = {"test"}

    context = {
        "text": "Test document",
        "score": 0.8,  # High retrieval score
        "metadata": {}
    }

    score = scorer._score_single_source(context, query_terms)

    # Combined should be between retrieval score and quality score
    # weighted by quality_weight (0.3)
    expected_range_min = min(0.8, score.overall_quality)
    expected_range_max = max(0.8, score.overall_quality)

    assert expected_range_min <= score.combined_score <= expected_range_max


def test_source_quality_score_model():
    """Test SourceQualityScore model validation."""
    score = SourceQualityScore(
        relevance=0.8,
        information_density=0.7,
        trustworthiness=0.9,
        overall_quality=0.8,
        combined_score=0.85
    )

    assert score.relevance == 0.8
    assert score.combined_score == 0.85

    # Test validation (scores must be 0-1)
    with pytest.raises(Exception):
        SourceQualityScore(
            relevance=1.5,  # Invalid
            information_density=0.7,
            trustworthiness=0.9,
            overall_quality=0.8,
            combined_score=0.85
        )


def test_empty_contexts(scorer):
    """Test scoring with empty contexts."""
    scores = scorer.score_sources("query", [])

    assert len(scores) == 0


def test_relevance_with_empty_query(scorer):
    """Test relevance calculation with empty query."""
    relevance = scorer._calculate_relevance("some text", set())

    assert relevance == 0.5  # Default/neutral


def test_information_density_empty_text(scorer):
    """Test density calculation with empty text."""
    density = scorer._calculate_information_density("")

    assert density == 0.0
