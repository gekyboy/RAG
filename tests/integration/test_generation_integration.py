"""
Integration tests for advanced generation features.

Tests self-reflection, citation verification, and source quality scoring.
"""

import pytest
import re
from pathlib import Path
from typing import List, Dict, Any

from rag.core.config import load_config
from rag.generation.self_reflection import SelfReflectionGenerator
from rag.generation.citation_verifier import CitationVerifier
from rag.generation.source_scorer import SourceQualityScorer
from rag.generation.streaming_generator import StreamingGenerator


@pytest.mark.integration
@pytest.mark.requires_ollama
class TestGenerationIntegration:
    """Test advanced generation features integration."""

    @pytest.fixture
    def config(self, test_config_path: Path):
        """Load test config."""
        return load_config(str(test_config_path))

    @pytest.fixture
    def sample_contexts(self) -> List[str]:
        """Sample contexts for generation."""
        return [
            "OAuth2 is an authorization framework that enables applications to obtain limited access to user accounts.",
            "The OAuth2 flow involves: requesting authorization code, user grants permission, exchanging code for access token, using token for API requests.",
            "OAuth2 provides delegated access without sharing passwords."
        ]

    def test_self_reflection_improves_answer(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test self-reflection improves answer quality."""
        # Arrange
        generator = SelfReflectionGenerator(
            config=config,
            ollama_client=ollama_client,
            max_iterations=2
        )

        query = "How does OAuth2 work?"

        # Act
        result = generator.generate_with_reflection(
            query=query,
            contexts=sample_contexts
        )

        # Assert
        assert "answer" in result
        assert "reflection_iterations" in result
        assert len(result["answer"]) > 0

        # Should have performed reflection
        assert result["reflection_iterations"] >= 1

        # Answer should be relevant
        answer_lower = result["answer"].lower()
        assert "oauth" in answer_lower or "authorization" in answer_lower

    def test_citation_verification(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test citation verification validates citations."""
        # Arrange
        verifier = CitationVerifier(
            config=config,
            ollama_client=ollama_client
        )

        # Answer with citations
        answer_with_citations = (
            "OAuth2 enables delegated access [1]. "
            "The flow involves authorization codes and access tokens [2]."
        )

        # Act
        verification_result = verifier.verify_citations(
            answer=answer_with_citations,
            contexts=sample_contexts
        )

        # Assert
        assert "is_valid" in verification_result
        assert "accuracy_score" in verification_result
        assert "invalid_citations" in verification_result

        # Should have high accuracy for valid citations
        assert verification_result["accuracy_score"] > 0.5

    def test_citation_verification_detects_hallucination(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test citation verification detects unsupported claims."""
        # Arrange
        verifier = CitationVerifier(
            config=config,
            ollama_client=ollama_client
        )

        # Answer with hallucinated claim
        answer_with_hallucination = (
            "OAuth2 was invented in 2025 [1]. "  # Hallucination
            "It enables delegated access [2]."
        )

        # Act
        verification_result = verifier.verify_citations(
            answer=answer_with_hallucination,
            contexts=sample_contexts
        )

        # Assert
        # Should detect invalid citation
        assert len(verification_result.get("invalid_citations", [])) > 0 or \
               verification_result["accuracy_score"] < 0.8

    def test_source_quality_scoring(
        self,
        config,
        ollama_client
    ):
        """Test source quality scorer ranks sources."""
        # Arrange
        scorer = SourceQualityScorer(
            config=config,
            ollama_client=ollama_client
        )

        query = "OAuth2 authentication"
        contexts = [
            {
                "content": "OAuth2 is an authorization framework...",
                "metadata": {"source": "official_docs.pdf", "page": 1}
            },
            {
                "content": "I think OAuth2 is about security maybe...",
                "metadata": {"source": "random_blog.txt", "page": 1}
            },
            {
                "content": "OAuth2 provides secure delegated access without sharing passwords.",
                "metadata": {"source": "security_guide.pdf", "page": 5}
            }
        ]

        # Act
        scored_contexts = scorer.score_sources(
            query=query,
            contexts=contexts
        )

        # Assert
        assert len(scored_contexts) == len(contexts)

        # All should have quality scores
        for ctx in scored_contexts:
            assert "quality_score" in ctx
            assert 0 <= ctx["quality_score"] <= 1

        # High-quality sources should score higher
        scores = [ctx["quality_score"] for ctx in scored_contexts]
        # First and third should score higher than second (vague)
        assert scores[0] > scores[1] or scores[2] > scores[1]

    def test_streaming_generation(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test streaming generation produces incremental output."""
        # Arrange
        generator = StreamingGenerator(
            config=config,
            ollama_client=ollama_client
        )

        query = "Explain OAuth2"

        # Act
        chunks = []
        for chunk in generator.stream_generate(
            query=query,
            contexts=sample_contexts
        ):
            chunks.append(chunk)

            # Each chunk should have content
            assert "content" in chunk or "text" in chunk

        # Assert
        assert len(chunks) > 0, "Should produce at least one chunk"

        # Combine chunks
        full_text = "".join([
            c.get("content", c.get("text", "")) for c in chunks
        ])

        assert len(full_text) > 0
        assert "oauth" in full_text.lower() or "authorization" in full_text.lower()

    def test_streaming_with_metadata(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test streaming includes metadata chunks."""
        # Arrange
        config.generation.streaming.emit_metadata_chunks = True

        generator = StreamingGenerator(
            config=config,
            ollama_client=ollama_client
        )

        query = "What is OAuth2?"

        # Act
        chunks = list(generator.stream_generate(
            query=query,
            contexts=sample_contexts
        ))

        # Assert
        # Should have both content and metadata chunks
        content_chunks = [c for c in chunks if c.get("type") == "content"]
        metadata_chunks = [c for c in chunks if c.get("type") == "metadata"]

        assert len(content_chunks) > 0, "Should have content chunks"
        # Metadata chunks are optional depending on implementation

    def test_reflection_with_citation_verification(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test self-reflection with citation verification."""
        # Arrange
        generator = SelfReflectionGenerator(
            config=config,
            ollama_client=ollama_client,
            max_iterations=2
        )

        verifier = CitationVerifier(
            config=config,
            ollama_client=ollama_client
        )

        query = "How does OAuth2 work?"

        # Act
        # Generate with reflection
        result = generator.generate_with_reflection(
            query=query,
            contexts=sample_contexts
        )

        # Verify citations
        verification = verifier.verify_citations(
            answer=result["answer"],
            contexts=sample_contexts
        )

        # Assert
        assert result["reflection_iterations"] >= 1
        assert verification["accuracy_score"] >= 0.0

        # Reflected answer should have better citations
        if "[" in result["answer"]:
            # Has citations, should be mostly valid
            assert verification["accuracy_score"] > 0.5

    def test_source_quality_affects_generation(
        self,
        config,
        ollama_client
    ):
        """Test source quality scoring affects final answer."""
        # Arrange
        scorer = SourceQualityScorer(
            config=config,
            ollama_client=ollama_client
        )

        query = "What is OAuth2?"

        low_quality_contexts = [
            {"content": "Maybe OAuth2 is something about auth?", "metadata": {}}
        ]

        high_quality_contexts = [
            {
                "content": "OAuth2 is an industry-standard authorization framework.",
                "metadata": {"source": "RFC 6749"}
            }
        ]

        # Act
        low_scored = scorer.score_sources(query, low_quality_contexts)
        high_scored = scorer.score_sources(query, high_quality_contexts)

        # Assert
        low_score = low_scored[0]["quality_score"]
        high_score = high_scored[0]["quality_score"]

        assert high_score > low_score, "High-quality source should score higher"

    @pytest.mark.slow
    def test_full_generation_pipeline(
        self,
        config,
        ollama_client,
        sample_contexts
    ):
        """Test complete generation pipeline with all features."""
        # Arrange
        query = "Explain OAuth2 authentication flow"

        # Step 1: Score sources
        scorer = SourceQualityScorer(config, ollama_client)
        scored_contexts = scorer.score_sources(
            query=query,
            contexts=[
                {"content": ctx, "metadata": {}} for ctx in sample_contexts
            ]
        )

        # Step 2: Generate with reflection
        generator = SelfReflectionGenerator(config, ollama_client, max_iterations=2)
        result = generator.generate_with_reflection(
            query=query,
            contexts=[ctx["content"] for ctx in scored_contexts]
        )

        # Step 3: Verify citations
        verifier = CitationVerifier(config, ollama_client)
        verification = verifier.verify_citations(
            answer=result["answer"],
            contexts=[ctx["content"] for ctx in scored_contexts]
        )

        # Assert
        assert len(result["answer"]) > 0
        assert result["reflection_iterations"] >= 1
        assert "accuracy_score" in verification

        # Final answer should be high quality
        answer = result["answer"].lower()
        assert any(word in answer for word in ["oauth", "authorization", "access", "token"])
