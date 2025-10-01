"""
Source quality scoring module for context evaluation.

This module scores retrieved sources on relevance, information density,
and trustworthiness to weight answer generation appropriately.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import math

from ..core.logger import get_logger

logger = get_logger(__name__)


class SourceScoringConfig(BaseModel):
    """Configuration for source quality scoring."""

    use_source_quality: bool = Field(
        default=True,
        description="Enable source quality scoring"
    )
    quality_weight: float = Field(
        default=0.3,
        description="Weight of quality score vs retrieval score (0-1)",
        ge=0.0,
        le=1.0
    )
    min_relevance_score: float = Field(
        default=0.3,
        description="Minimum relevance score to include source",
        ge=0.0,
        le=1.0
    )
    density_weight: float = Field(
        default=0.4,
        description="Weight of information density in quality score",
        ge=0.0,
        le=1.0
    )
    trust_weight: float = Field(
        default=0.3,
        description="Weight of trustworthiness in quality score",
        ge=0.0,
        le=1.0
    )
    relevance_weight: float = Field(
        default=0.3,
        description="Weight of relevance in quality score",
        ge=0.0,
        le=1.0
    )


class SourceQualityScore(BaseModel):
    """Quality scores for a single source."""

    relevance: float = Field(
        description="Relevance to query (0-1)",
        ge=0.0,
        le=1.0
    )
    information_density: float = Field(
        description="Information density (0-1)",
        ge=0.0,
        le=1.0
    )
    trustworthiness: float = Field(
        description="Trustworthiness based on metadata (0-1)",
        ge=0.0,
        le=1.0
    )
    overall_quality: float = Field(
        description="Overall quality score (0-1)",
        ge=0.0,
        le=1.0
    )
    combined_score: float = Field(
        description="Combined retrieval + quality score (0-1)",
        ge=0.0,
        le=1.0
    )


class SourceScorer:
    """
    Scores retrieved sources on multiple quality dimensions.

    Evaluates sources for relevance, information density, and trustworthiness
    to help prioritize high-quality contexts for generation.
    """

    # Trusted source patterns
    TRUSTED_PATTERNS = [
        "standard",
        "regulation",
        "official",
        "certified",
        "iso",
        "en",
        "uni",
        "normativa",
        "decreto",
        "legge"
    ]

    def __init__(self, config: Optional[SourceScoringConfig] = None):
        """
        Initialize source scorer.

        Args:
            config: Source scoring configuration

        Example:
            >>> scorer = SourceScorer()
            >>> scores = scorer.score_sources(query, contexts)
        """
        self.config = config or SourceScoringConfig()

    def score_sources(
        self,
        query: str,
        contexts: List[Dict[str, Any]]
    ) -> List[SourceQualityScore]:
        """
        Score all retrieved sources for quality.

        Args:
            query: User query
            contexts: Retrieved contexts with metadata

        Returns:
            List of SourceQualityScore for each context

        Example:
            >>> scorer = SourceScorer()
            >>> contexts = [{"text": "...", "score": 0.9, "metadata": {...}}]
            >>> scores = scorer.score_sources("query", contexts)
            >>> scores[0].overall_quality
            0.85
        """
        if not self.config.use_source_quality:
            # Return neutral scores if disabled
            return [
                SourceQualityScore(
                    relevance=1.0,
                    information_density=1.0,
                    trustworthiness=1.0,
                    overall_quality=1.0,
                    combined_score=ctx.get("score", 1.0)
                )
                for ctx in contexts
            ]

        scores = []
        query_lower = query.lower()
        query_terms = set(query_lower.split())

        for ctx in contexts:
            score = self._score_single_source(ctx, query_terms)
            scores.append(score)

        if scores:
            avg_quality = sum(s.overall_quality for s in scores) / len(scores)
            logger.info(
                f"Scored {len(scores)} sources, "
                f"avg quality: {avg_quality:.2f}"
            )
        else:
            logger.info("No sources to score")

        return scores

    def _score_single_source(
        self,
        context: Dict[str, Any],
        query_terms: set
    ) -> SourceQualityScore:
        """Score a single source."""
        # Extract components
        text = context.get("text", "")
        retrieval_score = context.get("score", 0.5)
        metadata = context.get("metadata", {})

        # Calculate individual scores
        relevance = self._calculate_relevance(text, query_terms)
        density = self._calculate_information_density(text)
        trust = self._calculate_trustworthiness(metadata, text)

        # Calculate overall quality
        overall_quality = (
            self.config.relevance_weight * relevance +
            self.config.density_weight * density +
            self.config.trust_weight * trust
        )

        # Combine with retrieval score
        combined_score = (
            (1 - self.config.quality_weight) * retrieval_score +
            self.config.quality_weight * overall_quality
        )

        return SourceQualityScore(
            relevance=relevance,
            information_density=density,
            trustworthiness=trust,
            overall_quality=overall_quality,
            combined_score=combined_score
        )

    def _calculate_relevance(self, text: str, query_terms: set) -> float:
        """
        Calculate relevance of text to query terms.

        Uses term overlap and considers term frequency.
        """
        if not text or not query_terms:
            return 0.5

        text_lower = text.lower()
        text_terms = text_lower.split()
        text_terms_set = set(text_terms)

        # Basic term overlap
        overlap = len(query_terms & text_terms_set)
        overlap_ratio = overlap / len(query_terms) if query_terms else 0

        # Term frequency (how many times query terms appear)
        term_freq = sum(1 for term in text_terms if term in query_terms)
        freq_ratio = min(term_freq / (len(text_terms) * 0.1), 1.0)  # Normalize

        # Combine overlap and frequency
        relevance = 0.7 * overlap_ratio + 0.3 * freq_ratio

        return min(relevance, 1.0)

    def _calculate_information_density(self, text: str) -> float:
        """
        Calculate information density of text.

        Considers:
        - Length (not too short, not too long)
        - Presence of numbers/codes
        - Sentence structure
        - Technical terms
        """
        if not text:
            return 0.0

        # Length score (optimal around 200-500 chars)
        length = len(text)
        if length < 50:
            length_score = length / 50
        elif length < 500:
            length_score = 1.0
        else:
            length_score = max(0.5, 1.0 - (length - 500) / 1000)

        # Number/code presence (indicates technical content)
        import re
        numbers = re.findall(r'\d+', text)
        codes = re.findall(r'[A-Z]{2,}-\d+|[A-Z]+\d+[A-Z]*', text)
        technical_score = min((len(numbers) + len(codes) * 2) / 10, 1.0)

        # Sentence structure (not just keywords)
        sentences = text.count('.') + text.count('!') + text.count('?')
        structure_score = min(sentences / 5, 1.0)

        # Combine scores
        density = (
            0.3 * length_score +
            0.4 * technical_score +
            0.3 * structure_score
        )

        return min(density, 1.0)

    def _calculate_trustworthiness(
        self,
        metadata: Dict[str, Any],
        text: str
    ) -> float:
        """
        Calculate trustworthiness based on metadata and content.

        Considers:
        - Source type (official documents score higher)
        - Presence of standards/regulations
        - Metadata quality
        """
        trust_score = 0.5  # Start neutral

        # Check source in metadata
        source = metadata.get("source", "").lower()
        doc_id = metadata.get("doc_id", "").lower()

        # Boost for trusted patterns
        for pattern in self.TRUSTED_PATTERNS:
            if pattern in source or pattern in doc_id or pattern in text.lower():
                trust_score += 0.1
                if trust_score >= 1.0:
                    break

        # Boost for rich metadata
        if len(metadata) > 3:
            trust_score += 0.1

        # Boost for document ID presence (indicates structured data)
        if metadata.get("doc_id"):
            trust_score += 0.1

        # Boost for specific metadata fields
        if metadata.get("doc_type"):
            trust_score += 0.05
        if metadata.get("date") or metadata.get("year"):
            trust_score += 0.05

        return min(trust_score, 1.0)

    def rerank_sources(
        self,
        contexts: List[Dict[str, Any]],
        quality_scores: List[SourceQualityScore]
    ) -> List[Dict[str, Any]]:
        """
        Rerank contexts by combined quality score.

        Args:
            contexts: Original contexts
            quality_scores: Quality scores for each context

        Returns:
            Reranked contexts with quality scores in metadata

        Example:
            >>> scorer = SourceScorer()
            >>> scores = scorer.score_sources(query, contexts)
            >>> reranked = scorer.rerank_sources(contexts, scores)
        """
        # Pair contexts with scores
        paired = list(zip(contexts, quality_scores))

        # Sort by combined score (descending)
        paired.sort(key=lambda x: x[1].combined_score, reverse=True)

        # Add quality scores to metadata and return
        reranked = []
        for ctx, score in paired:
            ctx_copy = ctx.copy()
            ctx_copy["quality_score"] = score.model_dump()
            ctx_copy["score"] = score.combined_score  # Update main score
            reranked.append(ctx_copy)

        logger.info(
            f"Reranked {len(reranked)} sources by quality, "
            f"top score: {reranked[0]['score']:.3f}"
        )

        return reranked

    def filter_low_quality(
        self,
        contexts: List[Dict[str, Any]],
        quality_scores: List[SourceQualityScore]
    ) -> List[Dict[str, Any]]:
        """
        Filter out sources below minimum quality threshold.

        Args:
            contexts: Original contexts
            quality_scores: Quality scores for each context

        Returns:
            Filtered contexts above quality threshold

        Example:
            >>> scorer = SourceScorer()
            >>> scores = scorer.score_sources(query, contexts)
            >>> filtered = scorer.filter_low_quality(contexts, scores)
        """
        filtered = []

        for ctx, score in zip(contexts, quality_scores):
            if score.relevance >= self.config.min_relevance_score:
                ctx_copy = ctx.copy()
                ctx_copy["quality_score"] = score.model_dump()
                filtered.append(ctx_copy)

        logger.info(
            f"Filtered {len(contexts)} → {len(filtered)} contexts "
            f"(min relevance: {self.config.min_relevance_score:.2f})"
        )

        return filtered
