"""
Response Validator per validazione e rigenerazione risposte.

Enhanced with self-reflection, citation verification, and source quality checks.
"""

from typing import List, Optional, Tuple, Dict, Any
from pydantic import BaseModel, Field

from ..core.logger import get_logger
from ..core.config import ValidationConfig, OllamaConfig
from ..core.exceptions import GenerationError
from .llm_generator import LLMGenerator
from .self_reflection import SelfReflectionValidator, ReflectionConfig, CritiqueResult
from .citation_verifier import CitationVerifier, CitationConfig, CitationVerificationResult
from .source_scorer import SourceScorer, SourceScoringConfig

logger = get_logger(__name__)


class EnhancedValidationConfig(BaseModel):
    """Enhanced validation configuration."""

    # Legacy validation
    validation: ValidationConfig = Field(default_factory=ValidationConfig)

    # Self-reflection
    reflection: ReflectionConfig = Field(default_factory=ReflectionConfig)

    # Citation verification
    citation: CitationConfig = Field(default_factory=CitationConfig)

    # Source quality
    source_quality: SourceScoringConfig = Field(default_factory=SourceScoringConfig)


class ValidationReport(BaseModel):
    """Comprehensive validation report."""

    is_valid: bool = Field(description="Overall validation result")
    was_regenerated: bool = Field(default=False, description="Whether response was regenerated")
    num_attempts: int = Field(default=0, description="Number of validation attempts")

    # Legacy validation
    missing_terms: List[str] = Field(default_factory=list)

    # Self-reflection results
    reflection_critiques: List[CritiqueResult] = Field(default_factory=list)
    final_reflection_score: Optional[float] = None

    # Citation verification results
    citation_result: Optional[CitationVerificationResult] = None

    # Issues summary
    all_issues: List[str] = Field(default_factory=list)

    def add_issue(self, issue: str) -> None:
        """Add an issue to the report."""
        self.all_issues.append(issue)


class ResponseValidator:
    """
    Enhanced response validator for RAG systems.

    Performs comprehensive validation including:
    - Legacy term checking
    - Self-reflection critique
    - Citation verification
    - Source quality assessment
    """

    def __init__(
        self,
        config: Optional[EnhancedValidationConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
        generator: Optional[LLMGenerator] = None,
    ):
        """
        Initialize enhanced validator.

        Args:
            config: Enhanced validation configuration
            ollama_config: Ollama client configuration
            generator: LLM generator for regeneration

        Example:
            >>> validator = ResponseValidator()
            >>> report = validator.validate_enhanced(answer, query, contexts)
        """
        self.config = config or EnhancedValidationConfig()
        self.generator = generator

        # Initialize validation components
        self.reflection_validator = SelfReflectionValidator(
            config=self.config.reflection,
            ollama_config=ollama_config
        )
        self.citation_verifier = CitationVerifier(
            config=self.config.citation,
            ollama_config=ollama_config
        )
        self.source_scorer = SourceScorer(
            config=self.config.source_quality
        )

    def validate(
        self,
        response: str,
        must_include: Optional[List[str]] = None,
    ) -> Tuple[bool, List[str]]:
        """
        Valida risposta.

        Args:
            response: Risposta da validare
            must_include: Termini obbligatori

        Returns:
            (is_valid, missing_terms)

        Example:
            >>> validator = ResponseValidator()
            >>> valid, missing = validator.validate(
            ...     "La norma è UNI EN ISO 9712",
            ...     ["UNI EN ISO"]
            ... )
            >>> valid
            True
        """
        if not self.config.validation.enabled:
            return True, []

        # Usa termini da config se non specificati
        terms_to_check = must_include or self.config.validation.must_include_terms

        if not terms_to_check:
            return True, []

        # Controlla presenza termini
        missing = []
        response_lower = response.lower()

        for term in terms_to_check:
            if term.lower() not in response_lower:
                missing.append(term)

        is_valid = len(missing) == 0

        if not is_valid:
            logger.warning(f"Risposta mancante termini: {missing}")

        return is_valid, missing

    def validate_and_regenerate(
        self,
        prompt: str,
        response: str,
        must_include: Optional[List[str]] = None,
    ) -> Tuple[str, bool, int]:
        """
        Valida e rigenera risposta se necessario.

        Args:
            prompt: Prompt originale
            response: Risposta da validare
            must_include: Termini obbligatori

        Returns:
            (final_response, was_regenerated, num_attempts)

        Example:
            >>> validator = ResponseValidator(generator=llm_gen)
            >>> response, regen, attempts = validator.validate_and_regenerate(
            ...     prompt, response, ["termine"]
            ... )
        """
        if not self.config.validation.enabled:
            return response, False, 0

        # Prima validazione
        is_valid, missing = self.validate(response, must_include)

        if is_valid:
            return response, False, 0

        # Rigenerazione se necessario
        if not self.generator:
            logger.warning("Generator non disponibile per rigenerazione")
            return response, False, 0

        final_response = response
        attempts = 0
        max_attempts = self.config.validation.max_regenerations

        while not is_valid and attempts < max_attempts:
            attempts += 1
            logger.info(f"Rigenerazione tentativo {attempts}/{max_attempts}")

            # Crea prompt migliorato
            improved_prompt = self._create_regeneration_prompt(
                prompt, missing
            )

            try:
                final_response = self.generator.generate(improved_prompt)
                is_valid, missing = self.validate(final_response, must_include)
            except Exception as e:
                logger.error(f"Errore rigenerazione: {e}")
                break

        if is_valid:
            logger.info(f"Risposta valida dopo {attempts} rigenerazioni")
        else:
            logger.warning(f"Risposta ancora invalida dopo {attempts} tentativi")

        return final_response, attempts > 0, attempts

    def validate_enhanced(
        self,
        answer: str,
        query: str,
        contexts: List[Dict[str, Any]],
        must_include: Optional[List[str]] = None
    ) -> ValidationReport:
        """
        Perform comprehensive validation with all checks.

        Args:
            answer: Generated answer to validate
            query: Original query
            contexts: Retrieved contexts
            must_include: Required terms (optional)

        Returns:
            ValidationReport with comprehensive results

        Example:
            >>> validator = ResponseValidator()
            >>> report = validator.validate_enhanced(
            ...     answer="X is Y [1]",
            ...     query="What is X?",
            ...     contexts=[{"text": "X is Y", "metadata": {}}]
            ... )
            >>> report.is_valid
            True
        """
        report = ValidationReport(is_valid=True)

        # 1. Legacy term validation
        is_valid, missing = self.validate(answer, must_include)
        report.missing_terms = missing
        if not is_valid:
            report.is_valid = False
            report.add_issue(f"Missing required terms: {', '.join(missing)}")

        # 2. Self-reflection critique
        if self.config.reflection.enable_reflection:
            critique = self.reflection_validator.critique(query, answer, contexts)
            report.reflection_critiques = [critique]
            report.final_reflection_score = critique.score

            if not critique.is_acceptable:
                report.is_valid = False
                report.add_issue(f"Self-reflection score too low: {critique.score:.2f}")
                for issue in critique.issues:
                    report.add_issue(f"Reflection: {issue}")

        # 3. Citation verification
        if self.config.citation.enable_citation_check:
            citation_result = self.citation_verifier.verify(answer, contexts)
            report.citation_result = citation_result

            if not citation_result.is_acceptable:
                report.is_valid = False
                report.add_issue(
                    f"Citation accuracy too low: {citation_result.citation_accuracy:.2%}"
                )
                for claim in citation_result.unsupported_claims[:3]:  # Show first 3
                    report.add_issue(f"Unsupported claim: {claim.text[:100]}")

        logger.info(
            f"Enhanced validation: valid={report.is_valid}, "
            f"issues={len(report.all_issues)}"
        )

        return report

    def validate_and_regenerate_enhanced(
        self,
        answer: str,
        query: str,
        contexts: List[Dict[str, Any]],
        prompt_builder,
        must_include: Optional[List[str]] = None
    ) -> Tuple[str, ValidationReport]:
        """
        Validate with all checks and regenerate if needed.

        Args:
            answer: Generated answer
            query: Original query
            contexts: Retrieved contexts
            prompt_builder: PromptBuilder for regeneration
            must_include: Required terms

        Returns:
            (final_answer, validation_report)

        Example:
            >>> validator = ResponseValidator(generator=gen)
            >>> answer, report = validator.validate_and_regenerate_enhanced(
            ...     answer, query, contexts, prompt_builder
            ... )
        """
        if not self.generator:
            logger.warning("No generator available for regeneration")
            report = self.validate_enhanced(answer, query, contexts, must_include)
            return answer, report

        # Initial validation
        report = self.validate_enhanced(answer, query, contexts, must_include)

        if report.is_valid:
            return answer, report

        # Try regeneration with self-reflection
        if self.config.reflection.enable_reflection:
            improved_answer, was_regen, iters, critiques = \
                self.reflection_validator.validate_and_regenerate(
                    query,
                    answer,
                    contexts,
                    self.generator,
                    prompt_builder
                )

            report.was_regenerated = was_regen
            report.num_attempts = iters
            report.reflection_critiques = critiques

            # Re-validate improved answer
            final_report = self.validate_enhanced(
                improved_answer,
                query,
                contexts,
                must_include
            )
            final_report.was_regenerated = was_regen
            final_report.num_attempts = iters
            final_report.reflection_critiques = critiques

            return improved_answer, final_report

        # Fallback to legacy regeneration
        final_answer, was_regen, attempts = self.validate_and_regenerate(
            prompt_builder.build(query, contexts),
            answer,
            must_include
        )

        report.was_regenerated = was_regen
        report.num_attempts = attempts

        return final_answer, report

    @staticmethod
    def _create_regeneration_prompt(original_prompt: str, missing_terms: List[str]) -> str:
        """
        Crea prompt per rigenerazione enfatizzando termini mancanti.

        Args:
            original_prompt: Prompt originale
            missing_terms: Termini mancanti

        Returns:
            Prompt migliorato
        """
        terms_str = ", ".join(missing_terms)

        improved_prompt = f"""{original_prompt}

IMPORTANTE: La tua risposta deve includere esplicitamente i seguenti termini/informazioni:
{terms_str}

Assicurati di menzionare questi elementi nella risposta.
"""
        return improved_prompt
