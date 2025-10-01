"""
RAGAS Evaluator using Ollama LLM.

Implements RAGAS metrics for RAG evaluation:
- Faithfulness: Is answer grounded in context?
- Answer Relevancy: Is answer relevant to question?
- Context Precision: Quality of retrieved contexts
- Context Recall: Sufficient context retrieved?

All metrics use Ollama for LLM-based evaluation (no external APIs).
"""

from typing import Dict, List, Any, Optional
import re
from statistics import mean

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import RAGASConfig, OllamaConfig
from .metrics import MetricResult

logger = get_logger(__name__)


class RAGASEvaluator:
    """
    RAGAS metrics evaluator using Ollama LLM.

    Provides comprehensive evaluation of RAG system quality.
    All metrics are 0-1 normalized (higher is better).
    """

    def __init__(
        self,
        ollama_config: OllamaConfig,
        ragas_config: Optional[RAGASConfig] = None,
    ):
        """
        Initialize RAGAS evaluator.

        Args:
            ollama_config: Ollama configuration
            ragas_config: RAGAS configuration (default if None)
        """
        self.ollama_config = ollama_config
        self.ragas_config = ragas_config or RAGASConfig()
        self.client = OllamaClient(ollama_config)
        self.model = self.ragas_config.model or ollama_config.generation_model

        logger.info(f"RAGAS Evaluator initialized with model: {self.model}")

    def evaluate_all(
        self,
        question: str,
        answer: str,
        contexts: List[str],
        expected_answer: Optional[str] = None,
    ) -> List[MetricResult]:
        """
        Evaluate all enabled RAGAS metrics.

        Args:
            question: User question
            answer: Generated answer
            contexts: Retrieved contexts (documents)
            expected_answer: Ground truth answer (optional, for context recall)

        Returns:
            List of metric results
        """
        results = []
        metrics_to_compute = self.ragas_config.metrics

        if "faithfulness" in metrics_to_compute:
            faithfulness = self.evaluate_faithfulness(answer, contexts)
            results.append(MetricResult(name="faithfulness", value=faithfulness))

        if "answer_relevancy" in metrics_to_compute:
            relevancy = self.evaluate_answer_relevancy(question, answer)
            results.append(MetricResult(name="answer_relevancy", value=relevancy))

        if "context_precision" in metrics_to_compute:
            precision = self.evaluate_context_precision(question, contexts)
            results.append(MetricResult(name="context_precision", value=precision))

        if "context_recall" in metrics_to_compute:
            recall = self.evaluate_context_recall(
                question, answer, contexts, expected_answer
            )
            results.append(MetricResult(name="context_recall", value=recall))

        return results

    def evaluate_faithfulness(self, answer: str, contexts: List[str]) -> float:
        """
        Evaluate faithfulness: Is answer grounded in contexts?

        Metric: Proportion of statements in answer that can be verified
        from contexts.

        Args:
            answer: Generated answer
            contexts: Retrieved contexts

        Returns:
            Faithfulness score (0-1)
        """
        try:
            # Step 1: Extract statements from answer
            statements = self._extract_statements(answer)
            if not statements:
                logger.warning("No statements extracted from answer")
                return 1.0  # Empty answer is technically faithful

            # Step 2: Check each statement against contexts
            context_text = "\n\n".join(contexts)
            verified_count = 0

            for statement in statements:
                is_verified = self._verify_statement(statement, context_text)
                if is_verified:
                    verified_count += 1

            # Faithfulness = verified statements / total statements
            faithfulness = verified_count / len(statements)
            logger.debug(f"Faithfulness: {verified_count}/{len(statements)} = {faithfulness:.3f}")

            return faithfulness

        except Exception as e:
            logger.error(f"Error evaluating faithfulness: {e}")
            return 0.5  # Neutral score on error

    def evaluate_answer_relevancy(self, question: str, answer: str) -> float:
        """
        Evaluate answer relevancy: Is answer relevant to question?

        Uses LLM to assess if answer addresses the question.

        Args:
            question: User question
            answer: Generated answer

        Returns:
            Relevancy score (0-1)
        """
        try:
            prompt = f"""Evaluate if the answer is relevant to the question.

Question: {question}

Answer: {answer}

Is the answer relevant and does it address the question?
Rate relevancy on a scale of 0-10, where:
- 0: Completely irrelevant, doesn't address question at all
- 5: Partially relevant, addresses some aspects
- 10: Highly relevant, directly and fully addresses the question

Respond with ONLY a number between 0 and 10."""

            response = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=self.ragas_config.temperature,
            )

            # Extract numeric score
            score = self._extract_numeric_score(response, max_value=10)
            relevancy = score / 10.0  # Normalize to 0-1

            logger.debug(f"Answer relevancy: {relevancy:.3f}")
            return relevancy

        except Exception as e:
            logger.error(f"Error evaluating answer relevancy: {e}")
            return 0.5

    def evaluate_context_precision(self, question: str, contexts: List[str]) -> float:
        """
        Evaluate context precision: Quality of retrieved contexts.

        Metric: Proportion of retrieved contexts that are relevant to question.

        Args:
            question: User question
            contexts: Retrieved contexts

        Returns:
            Precision score (0-1)
        """
        if not contexts:
            return 0.0

        try:
            relevant_count = 0

            for idx, context in enumerate(contexts):
                is_relevant = self._is_context_relevant(question, context)
                if is_relevant:
                    relevant_count += 1
                logger.debug(f"Context {idx+1} relevant: {is_relevant}")

            precision = relevant_count / len(contexts)
            logger.debug(f"Context precision: {relevant_count}/{len(contexts)} = {precision:.3f}")

            return precision

        except Exception as e:
            logger.error(f"Error evaluating context precision: {e}")
            return 0.5

    def evaluate_context_recall(
        self,
        question: str,
        answer: str,
        contexts: List[str],
        expected_answer: Optional[str] = None,
    ) -> float:
        """
        Evaluate context recall: Sufficient context retrieved?

        Metric: Proportion of information needed to answer question
        that is present in contexts.

        Args:
            question: User question
            answer: Generated answer (used if no expected_answer)
            contexts: Retrieved contexts
            expected_answer: Ground truth answer (optional)

        Returns:
            Recall score (0-1)
        """
        try:
            # Use expected answer if available, otherwise use generated answer
            reference_answer = expected_answer or answer

            # Extract key information from reference answer
            key_info = self._extract_key_information(question, reference_answer)

            if not key_info:
                logger.warning("No key information extracted")
                return 1.0  # If nothing to recall, full recall achieved

            # Check how much key info is in contexts
            context_text = "\n\n".join(contexts)
            found_count = 0

            for info_item in key_info:
                is_present = self._is_information_present(info_item, context_text)
                if is_present:
                    found_count += 1

            recall = found_count / len(key_info)
            logger.debug(f"Context recall: {found_count}/{len(key_info)} = {recall:.3f}")

            return recall

        except Exception as e:
            logger.error(f"Error evaluating context recall: {e}")
            return 0.5

    # ============================================================================
    # Helper Methods
    # ============================================================================

    def _extract_statements(self, text: str) -> List[str]:
        """
        Extract individual statements from text.

        Args:
            text: Input text

        Returns:
            List of statements
        """
        # Simple sentence splitting
        sentences = re.split(r'[.!?]+', text)
        statements = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]
        return statements

    def _verify_statement(self, statement: str, context: str) -> bool:
        """
        Verify if statement is supported by context.

        Args:
            statement: Statement to verify
            context: Context text

        Returns:
            True if statement is verified by context
        """
        try:
            prompt = f"""Verify if the statement can be inferred from the context.

Context:
{context[:2000]}

Statement: {statement}

Can this statement be verified from the context? Answer ONLY 'yes' or 'no'."""

            response = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=0.0,  # Deterministic
            )

            # Parse yes/no
            response_lower = response.strip().lower()
            return "yes" in response_lower and "no" not in response_lower

        except Exception as e:
            logger.error(f"Error verifying statement: {e}")
            return False

    def _is_context_relevant(self, question: str, context: str) -> bool:
        """
        Check if context is relevant to question.

        Args:
            question: User question
            context: Context text

        Returns:
            True if context is relevant
        """
        try:
            prompt = f"""Is the following context relevant for answering the question?

Question: {question}

Context: {context[:1000]}

Is this context relevant? Answer ONLY 'yes' or 'no'."""

            response = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=0.0,
            )

            response_lower = response.strip().lower()
            return "yes" in response_lower and "no" not in response_lower

        except Exception as e:
            logger.error(f"Error checking context relevance: {e}")
            return False

    def _extract_key_information(self, question: str, answer: str) -> List[str]:
        """
        Extract key information from answer that's needed to answer question.

        Args:
            question: Question
            answer: Answer

        Returns:
            List of key information items
        """
        try:
            prompt = f"""Extract the key facts and information from the answer that are needed to answer the question.

Question: {question}

Answer: {answer}

List the key facts (one per line, maximum 5):"""

            response = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=0.0,
            )

            # Parse list
            lines = response.strip().split('\n')
            key_info = []
            for line in lines:
                # Remove bullet points, numbers, etc.
                cleaned = re.sub(r'^[\d\.\-\*\)]+\s*', '', line).strip()
                if cleaned and len(cleaned) > 5:
                    key_info.append(cleaned)

            return key_info[:5]  # Max 5 items

        except Exception as e:
            logger.error(f"Error extracting key information: {e}")
            return []

    def _is_information_present(self, information: str, context: str) -> bool:
        """
        Check if information is present in context.

        Args:
            information: Information to check
            context: Context text

        Returns:
            True if information is in context
        """
        try:
            # Simple keyword matching first (fast path)
            keywords = information.lower().split()[:3]  # First 3 words
            if all(kw in context.lower() for kw in keywords):
                return True

            # LLM verification (slower but more accurate)
            prompt = f"""Is the following information present in the context?

Context:
{context[:2000]}

Information: {information}

Is this information present? Answer ONLY 'yes' or 'no'."""

            response = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=0.0,
            )

            response_lower = response.strip().lower()
            return "yes" in response_lower and "no" not in response_lower

        except Exception as e:
            logger.error(f"Error checking information presence: {e}")
            return False

    def _extract_numeric_score(self, text: str, max_value: int = 10) -> float:
        """
        Extract numeric score from text.

        Args:
            text: Text containing score
            max_value: Maximum expected value

        Returns:
            Extracted score (0 to max_value)
        """
        # Extract all numbers
        numbers = re.findall(r'\d+\.?\d*', text)

        if not numbers:
            logger.warning(f"No numeric score found in: {text}")
            return max_value / 2  # Neutral score

        # Use first number found
        try:
            score = float(numbers[0])
            # Clamp to valid range
            score = max(0, min(score, max_value))
            return score
        except ValueError:
            return max_value / 2

    def close(self) -> None:
        """Close resources."""
        self.client.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False
