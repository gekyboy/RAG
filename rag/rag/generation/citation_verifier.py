"""
Citation verification module for claim support validation.

This module extracts claims from generated answers and verifies that each
claim is properly supported by the retrieved contexts with citations.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.exceptions import GenerationError
from ..core.ollama_client import OllamaClient

logger = get_logger(__name__)


class CitationConfig(BaseModel):
    """Configuration for citation verification."""

    enable_citation_check: bool = Field(
        default=True,
        description="Enable citation verification"
    )
    min_citation_accuracy: float = Field(
        default=0.8,
        description="Minimum citation accuracy (0-1)",
        ge=0.0,
        le=1.0
    )
    extract_claims_with_llm: bool = Field(
        default=True,
        description="Use LLM to extract claims (vs simple sentence splitting)"
    )
    require_explicit_citations: bool = Field(
        default=True,
        description="Require explicit citation markers like [1], [Doc1]"
    )
    citation_pattern: str = Field(
        default=r'\[([^\]]+)\]',
        description="Regex pattern for citation markers"
    )


class Claim(BaseModel):
    """A factual claim extracted from the answer."""

    text: str = Field(description="The claim text")
    is_supported: bool = Field(description="Whether claim is supported by context")
    supporting_contexts: List[int] = Field(
        default_factory=list,
        description="Indices of supporting contexts"
    )
    citation_markers: List[str] = Field(
        default_factory=list,
        description="Citation markers found near this claim"
    )


class CitationVerificationResult(BaseModel):
    """Result of citation verification."""

    citation_accuracy: float = Field(
        description="Percentage of claims with citations (0-1)",
        ge=0.0,
        le=1.0
    )
    is_acceptable: bool = Field(
        description="Whether citation accuracy meets threshold"
    )
    total_claims: int = Field(
        description="Total number of claims extracted",
        ge=0
    )
    supported_claims: int = Field(
        description="Number of claims with citation support",
        ge=0
    )
    unsupported_claims: List[Claim] = Field(
        default_factory=list,
        description="Claims without proper citations"
    )
    all_claims: List[Claim] = Field(
        default_factory=list,
        description="All extracted claims"
    )


class CitationVerifier:
    """
    Verifies that generated answers properly cite their sources.

    Extracts claims from the answer and checks that each claim is
    supported by the retrieved contexts with proper citations.
    """

    CLAIM_EXTRACTION_PROMPT = """Extract all factual claims from the following answer.

Answer:
{answer}

A claim is a statement that asserts a fact, number, relationship, or piece of information.
Ignore opinions, greetings, and meta-statements.

Respond ONLY with valid JSON in this format:
{{
    "claims": [
        "Claim 1 text",
        "Claim 2 text",
        "Claim 3 text"
    ]
}}
"""

    CLAIM_VERIFICATION_PROMPT = """Determine if the following claim is supported by the given contexts.

Claim:
{claim}

Contexts:
{contexts}

Is the claim explicitly stated or strongly implied by the contexts?

Respond ONLY with valid JSON in this format:
{{
    "is_supported": true,
    "supporting_context_indices": [0, 2],
    "explanation": "Brief explanation of support"
}}
"""

    def __init__(
        self,
        config: Optional[CitationConfig] = None,
        ollama_config: Optional[OllamaConfig] = None
    ):
        """
        Initialize citation verifier.

        Args:
            config: Citation verification configuration
            ollama_config: Ollama client configuration

        Example:
            >>> verifier = CitationVerifier()
            >>> result = verifier.verify(answer, contexts)
        """
        self.config = config or CitationConfig()
        self.client = OllamaClient(ollama_config) if self.config.extract_claims_with_llm else None
        self.citation_pattern = re.compile(self.config.citation_pattern)

    def verify(
        self,
        answer: str,
        contexts: List[Dict[str, Any]]
    ) -> CitationVerificationResult:
        """
        Verify citations in the generated answer.

        Args:
            answer: Generated answer to verify
            contexts: Retrieved contexts that should be cited

        Returns:
            CitationVerificationResult with accuracy metrics

        Example:
            >>> verifier = CitationVerifier()
            >>> result = verifier.verify(
            ...     "The value is 42 [1].",
            ...     [{"text": "The value is 42", "metadata": {}}]
            ... )
            >>> result.is_acceptable
            True
        """
        if not self.config.enable_citation_check:
            # Return perfect score if disabled
            return CitationVerificationResult(
                citation_accuracy=1.0,
                is_acceptable=True,
                total_claims=0,
                supported_claims=0,
                unsupported_claims=[],
                all_claims=[]
            )

        try:
            # Extract claims from answer
            claims = self._extract_claims(answer, contexts)

            if not claims:
                logger.warning("No claims extracted from answer")
                return CitationVerificationResult(
                    citation_accuracy=1.0,  # No claims = no violations
                    is_acceptable=True,
                    total_claims=0,
                    supported_claims=0,
                    unsupported_claims=[],
                    all_claims=[]
                )

            # Calculate metrics
            supported = [c for c in claims if c.is_supported]
            unsupported = [c for c in claims if not c.is_supported]

            citation_accuracy = len(supported) / len(claims) if claims else 1.0
            is_acceptable = citation_accuracy >= self.config.min_citation_accuracy

            logger.info(
                f"Citation verification: {len(supported)}/{len(claims)} claims cited "
                f"(accuracy: {citation_accuracy:.2%})"
            )

            return CitationVerificationResult(
                citation_accuracy=citation_accuracy,
                is_acceptable=is_acceptable,
                total_claims=len(claims),
                supported_claims=len(supported),
                unsupported_claims=unsupported,
                all_claims=claims
            )

        except Exception as e:
            logger.error(f"Citation verification failed: {e}")
            # Return conservative result on error
            return CitationVerificationResult(
                citation_accuracy=0.0,
                is_acceptable=False,
                total_claims=0,
                supported_claims=0,
                unsupported_claims=[],
                all_claims=[]
            )

    def _extract_claims(
        self,
        answer: str,
        contexts: List[Dict[str, Any]]
    ) -> List[Claim]:
        """Extract and verify claims from answer."""
        if self.config.extract_claims_with_llm and self.client:
            return self._extract_claims_with_llm(answer, contexts)
        else:
            return self._extract_claims_simple(answer, contexts)

    def _extract_claims_with_llm(
        self,
        answer: str,
        contexts: List[Dict[str, Any]]
    ) -> List[Claim]:
        """Extract claims using LLM."""
        try:
            # Get claims from LLM
            prompt = self.CLAIM_EXTRACTION_PROMPT.format(answer=answer)
            result = self.client.generate_json(prompt, temperature=0.0)

            claim_texts = result.get("claims", [])
            logger.info(f"Extracted {len(claim_texts)} claims with LLM")

            # Verify each claim
            claims = []
            for claim_text in claim_texts:
                claim = self._verify_claim(claim_text, answer, contexts)
                claims.append(claim)

            return claims

        except Exception as e:
            logger.error(f"LLM claim extraction failed: {e}")
            # Fall back to simple extraction
            return self._extract_claims_simple(answer, contexts)

    def _extract_claims_simple(
        self,
        answer: str,
        contexts: List[Dict[str, Any]]
    ) -> List[Claim]:
        """Extract claims using simple sentence splitting."""
        # Split into sentences
        sentences = re.split(r'[.!?]+', answer)
        sentences = [s.strip() for s in sentences if s.strip()]

        logger.info(f"Extracted {len(sentences)} claims with simple splitting")

        # Check each sentence for citations
        claims = []
        for sentence in sentences:
            # Skip meta-statements and short sentences
            if len(sentence) < 20:
                continue
            if any(skip in sentence.lower() for skip in [
                "i don't", "i cannot", "non ho", "non posso"
            ]):
                continue

            claim = self._verify_claim(sentence, answer, contexts)
            claims.append(claim)

        return claims

    def _verify_claim(
        self,
        claim_text: str,
        full_answer: str,
        contexts: List[Dict[str, Any]]
    ) -> Claim:
        """Verify a single claim for citation support."""
        # Extract citation markers near this claim
        citations = self._extract_citations_for_claim(claim_text, full_answer)

        # Check if claim is supported by contexts
        if self.config.require_explicit_citations:
            # Require explicit citation markers
            is_supported = len(citations) > 0
            supporting_contexts = self._map_citations_to_contexts(citations, contexts)
        else:
            # Check content overlap with contexts
            is_supported, supporting_contexts = self._check_content_support(
                claim_text,
                contexts
            )

        return Claim(
            text=claim_text,
            is_supported=is_supported,
            supporting_contexts=supporting_contexts,
            citation_markers=citations
        )

    def _extract_citations_for_claim(
        self,
        claim_text: str,
        full_answer: str
    ) -> List[str]:
        """Extract citation markers from or near the claim."""
        # Find citation markers in the claim itself
        citations = self.citation_pattern.findall(claim_text)

        # If no citations in claim, look in surrounding context (simple heuristic)
        if not citations:
            # Find claim position in full answer
            claim_pos = full_answer.find(claim_text)
            if claim_pos >= 0:
                # Look 50 chars before and after
                start = max(0, claim_pos - 50)
                end = min(len(full_answer), claim_pos + len(claim_text) + 50)
                surrounding = full_answer[start:end]
                citations = self.citation_pattern.findall(surrounding)

        return citations

    def _map_citations_to_contexts(
        self,
        citations: List[str],
        contexts: List[Dict[str, Any]]
    ) -> List[int]:
        """Map citation markers to context indices."""
        context_indices = []

        for citation in citations:
            # Try to parse as integer (e.g., [1], [2])
            try:
                idx = int(citation.strip()) - 1  # Convert to 0-indexed
                if 0 <= idx < len(contexts):
                    context_indices.append(idx)
            except ValueError:
                # Try to match against context metadata (e.g., [DOC-123])
                for i, ctx in enumerate(contexts):
                    metadata = ctx.get("metadata", {})
                    source = metadata.get("source", "")
                    doc_id = metadata.get("doc_id", "")

                    if citation.lower() in str(source).lower() or \
                       citation.lower() in str(doc_id).lower():
                        context_indices.append(i)
                        break

        return list(set(context_indices))  # Remove duplicates

    def _check_content_support(
        self,
        claim_text: str,
        contexts: List[Dict[str, Any]]
    ) -> Tuple[bool, List[int]]:
        """Check if claim content is supported by contexts."""
        claim_words = set(claim_text.lower().split())
        supporting_contexts = []

        for i, ctx in enumerate(contexts):
            context_text = ctx.get("text", "").lower()
            context_words = set(context_text.split())

            # Calculate word overlap
            overlap = len(claim_words & context_words)
            overlap_ratio = overlap / len(claim_words) if claim_words else 0

            # If >50% word overlap, consider it supported
            if overlap_ratio > 0.5:
                supporting_contexts.append(i)

        is_supported = len(supporting_contexts) > 0
        return is_supported, supporting_contexts

    def close(self) -> None:
        """Close Ollama client."""
        if self.client:
            self.client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
