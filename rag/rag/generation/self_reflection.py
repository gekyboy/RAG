"""
Self-reflection module for LLM response critique and regeneration.

This module enables the LLM to critique its own responses for quality,
hallucinations, and unsupported claims, then regenerate if needed.
"""

from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.exceptions import GenerationError
from ..core.ollama_client import OllamaClient

logger = get_logger(__name__)


class ReflectionConfig(BaseModel):
    """Configuration for self-reflection."""

    enable_reflection: bool = Field(
        default=True,
        description="Enable self-reflection critique"
    )
    max_reflection_iterations: int = Field(
        default=2,
        description="Maximum reflection iterations",
        ge=0,
        le=5
    )
    reflection_threshold: float = Field(
        default=0.7,
        description="Minimum critique score to accept (0-1)",
        ge=0.0,
        le=1.0
    )
    check_hallucinations: bool = Field(
        default=True,
        description="Check for hallucinations"
    )
    check_unsupported_claims: bool = Field(
        default=True,
        description="Check for unsupported claims"
    )
    check_missing_context: bool = Field(
        default=True,
        description="Check for missing important context"
    )


class CritiqueResult(BaseModel):
    """Result of self-reflection critique."""

    score: float = Field(
        description="Overall quality score (0-1)",
        ge=0.0,
        le=1.0
    )
    is_acceptable: bool = Field(
        description="Whether response is acceptable"
    )
    issues: List[str] = Field(
        default_factory=list,
        description="List of identified issues"
    )
    hallucinations: List[str] = Field(
        default_factory=list,
        description="Potential hallucinations"
    )
    unsupported_claims: List[str] = Field(
        default_factory=list,
        description="Claims not supported by context"
    )
    missing_context: List[str] = Field(
        default_factory=list,
        description="Important missing information"
    )


class SelfReflectionValidator:
    """
    Self-reflection validator using LLM to critique its own responses.

    This validator prompts the LLM to critically evaluate its own answer
    for quality, hallucinations, and claim support.
    """

    CRITIQUE_PROMPT_TEMPLATE = """You are a critical evaluator. Analyze the following answer for quality and accuracy.

Question: {question}

Context provided:
{contexts}

Generated answer:
{answer}

Evaluate the answer on the following criteria:
1. Hallucinations: Does the answer contain information NOT present in the contexts?
2. Unsupported claims: Are all claims backed by the provided contexts?
3. Missing context: Is important information from contexts omitted?
4. Completeness: Does the answer fully address the question?
5. Accuracy: Is the answer factually correct based on contexts?

Respond ONLY with valid JSON in this format:
{{
    "score": 0.85,
    "is_acceptable": true,
    "issues": ["minor issue 1", "minor issue 2"],
    "hallucinations": ["hallucinated claim 1"],
    "unsupported_claims": ["unsupported claim 1"],
    "missing_context": ["missing info 1"],
    "explanation": "Brief explanation of the evaluation"
}}

Score should be 0.0 to 1.0, where 1.0 is perfect. Set is_acceptable to false if score is below 0.7.
"""

    def __init__(
        self,
        config: Optional[ReflectionConfig] = None,
        ollama_config: Optional[OllamaConfig] = None
    ):
        """
        Initialize self-reflection validator.

        Args:
            config: Reflection configuration
            ollama_config: Ollama client configuration

        Example:
            >>> validator = SelfReflectionValidator()
            >>> critique = validator.critique(question, answer, contexts)
        """
        self.config = config or ReflectionConfig()
        self.client = OllamaClient(ollama_config)

    def critique(
        self,
        question: str,
        answer: str,
        contexts: List[Dict[str, Any]]
    ) -> CritiqueResult:
        """
        Critique a generated answer using LLM self-reflection.

        Args:
            question: Original question
            answer: Generated answer to critique
            contexts: Retrieved contexts used for generation

        Returns:
            CritiqueResult with score and identified issues

        Raises:
            GenerationError: If critique fails

        Example:
            >>> validator = SelfReflectionValidator()
            >>> critique = validator.critique(
            ...     "What is X?",
            ...     "X is Y",
            ...     [{"text": "X is Y", "metadata": {}}]
            ... )
            >>> critique.is_acceptable
            True
        """
        if not self.config.enable_reflection:
            # If disabled, return perfect score
            return CritiqueResult(
                score=1.0,
                is_acceptable=True,
                issues=[],
                hallucinations=[],
                unsupported_claims=[],
                missing_context=[]
            )

        try:
            # Format contexts for prompt
            contexts_text = self._format_contexts(contexts)

            # Build critique prompt
            critique_prompt = self.CRITIQUE_PROMPT_TEMPLATE.format(
                question=question,
                contexts=contexts_text,
                answer=answer
            )

            # Get LLM critique
            logger.info("Requesting LLM self-reflection critique")
            critique_json = self.client.generate_json(
                prompt=critique_prompt,
                temperature=0.0  # Low temperature for consistent critique
            )

            # Parse critique result
            return self._parse_critique(critique_json)

        except Exception as e:
            logger.error(f"Self-reflection critique failed: {e}")
            # On error, return conservative critique
            return CritiqueResult(
                score=0.5,
                is_acceptable=False,
                issues=[f"Critique failed: {str(e)}"],
                hallucinations=[],
                unsupported_claims=[],
                missing_context=[]
            )

    def validate_and_regenerate(
        self,
        question: str,
        answer: str,
        contexts: List[Dict[str, Any]],
        generator,
        prompt_builder
    ) -> Tuple[str, bool, int, List[CritiqueResult]]:
        """
        Validate answer with self-reflection and regenerate if needed.

        Args:
            question: Original question
            answer: Generated answer
            contexts: Retrieved contexts
            generator: LLMGenerator instance for regeneration
            prompt_builder: PromptBuilder instance

        Returns:
            (final_answer, was_regenerated, iterations, critiques)

        Example:
            >>> validator = SelfReflectionValidator()
            >>> answer, regen, iters, critiques = validator.validate_and_regenerate(
            ...     question, answer, contexts, generator, prompt_builder
            ... )
        """
        if not self.config.enable_reflection:
            return answer, False, 0, []

        critiques = []
        current_answer = answer
        iterations = 0

        while iterations < self.config.max_reflection_iterations:
            # Critique current answer
            critique = self.critique(question, current_answer, contexts)
            critiques.append(critique)

            logger.info(
                f"Reflection iteration {iterations + 1}: "
                f"score={critique.score:.2f}, "
                f"acceptable={critique.is_acceptable}"
            )

            # Check if acceptable
            if critique.is_acceptable and critique.score >= self.config.reflection_threshold:
                logger.info(f"Answer accepted after {iterations + 1} reflections")
                return current_answer, iterations > 0, iterations, critiques

            # Reached max iterations
            if iterations >= self.config.max_reflection_iterations - 1:
                logger.warning(
                    f"Max reflection iterations reached, "
                    f"final score: {critique.score:.2f}"
                )
                break

            # Regenerate with critique feedback
            try:
                improved_prompt = self._create_improvement_prompt(
                    question,
                    contexts,
                    current_answer,
                    critique,
                    prompt_builder
                )
                current_answer = generator.generate(improved_prompt)
                iterations += 1
            except Exception as e:
                logger.error(f"Regeneration failed: {e}")
                break

        # Return best attempt
        return current_answer, iterations > 0, iterations, critiques

    def _parse_critique(self, critique_json: Dict[str, Any]) -> CritiqueResult:
        """Parse critique JSON into CritiqueResult."""
        try:
            return CritiqueResult(
                score=float(critique_json.get("score", 0.5)),
                is_acceptable=bool(critique_json.get("is_acceptable", False)),
                issues=critique_json.get("issues", []),
                hallucinations=critique_json.get("hallucinations", []),
                unsupported_claims=critique_json.get("unsupported_claims", []),
                missing_context=critique_json.get("missing_context", [])
            )
        except Exception as e:
            logger.error(f"Failed to parse critique JSON: {e}")
            return CritiqueResult(
                score=0.5,
                is_acceptable=False,
                issues=[f"Parse error: {str(e)}"],
                hallucinations=[],
                unsupported_claims=[],
                missing_context=[]
            )

    def _format_contexts(self, contexts: List[Dict[str, Any]]) -> str:
        """Format contexts for critique prompt."""
        formatted = []
        for i, ctx in enumerate(contexts, 1):
            text = ctx.get("text", "")
            formatted.append(f"[Context {i}]\n{text}\n")
        return "\n".join(formatted)

    def _create_improvement_prompt(
        self,
        question: str,
        contexts: List[Dict[str, Any]],
        previous_answer: str,
        critique: CritiqueResult,
        prompt_builder
    ) -> str:
        """
        Create improved prompt based on critique feedback.

        Args:
            question: Original question
            contexts: Retrieved contexts
            previous_answer: Previous answer that was critiqued
            critique: Critique result with issues
            prompt_builder: PromptBuilder instance

        Returns:
            Enhanced prompt for regeneration
        """
        # Build base prompt
        base_prompt = prompt_builder.build(question, contexts)

        # Add critique feedback
        feedback = "\n\nIMPORTANT FEEDBACK FROM PREVIOUS ATTEMPT:\n"
        feedback += f"Previous answer score: {critique.score:.2f}\n"

        if critique.hallucinations:
            feedback += "\nAvoid hallucinations:\n"
            for h in critique.hallucinations:
                feedback += f"- {h}\n"

        if critique.unsupported_claims:
            feedback += "\nEnsure all claims are supported by context:\n"
            for c in critique.unsupported_claims:
                feedback += f"- {c}\n"

        if critique.missing_context:
            feedback += "\nInclude this important information:\n"
            for m in critique.missing_context:
                feedback += f"- {m}\n"

        if critique.issues:
            feedback += "\nAddress these issues:\n"
            for i in critique.issues:
                feedback += f"- {i}\n"

        feedback += "\nPlease regenerate the answer addressing the above feedback.\n"

        return base_prompt + feedback

    def close(self) -> None:
        """Close Ollama client."""
        self.client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
