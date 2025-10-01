"""
Synthetic Test Set Generator using Ollama LLM.

Generates diverse question-answer pairs from corpus for evaluation.
Supports different difficulty levels and question types.
"""

from typing import Dict, List, Any, Optional
from pathlib import Path
import json
import random
from datetime import datetime

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig, SyntheticGenerationConfig

logger = get_logger(__name__)


class SyntheticTestGenerator:
    """
    Generate synthetic test sets from corpus using LLM.

    Creates diverse questions of varying difficulty from documents.
    """

    def __init__(
        self,
        ollama_config: OllamaConfig,
        synthetic_config: Optional[SyntheticGenerationConfig] = None,
    ):
        """
        Initialize synthetic generator.

        Args:
            ollama_config: Ollama configuration
            synthetic_config: Synthetic generation config (default if None)
        """
        self.ollama_config = ollama_config
        self.synthetic_config = synthetic_config or SyntheticGenerationConfig()
        self.client = OllamaClient(ollama_config)
        self.model = self.synthetic_config.model or ollama_config.generation_model

        logger.info(f"Synthetic generator initialized with model: {self.model}")

    def generate_test_set(
        self,
        documents: List[Dict[str, Any]],
        output_path: Optional[Path] = None,
    ) -> List[Dict[str, Any]]:
        """
        Generate complete test set from documents.

        Args:
            documents: List of documents with 'text' and 'metadata'
            output_path: Optional path to save test set

        Returns:
            List of test questions with expected answers
        """
        logger.info(f"Generating {self.synthetic_config.num_questions} questions...")

        # Calculate questions per difficulty
        distribution = self.synthetic_config.difficulty_distribution
        num_easy = int(self.synthetic_config.num_questions * distribution.get("easy", 0.3))
        num_medium = int(self.synthetic_config.num_questions * distribution.get("medium", 0.5))
        num_hard = self.synthetic_config.num_questions - num_easy - num_medium

        test_set = []

        # Generate questions
        test_set.extend(self._generate_questions(documents, num_easy, "easy"))
        test_set.extend(self._generate_questions(documents, num_medium, "medium"))
        test_set.extend(self._generate_questions(documents, num_hard, "hard"))

        # Shuffle to mix difficulties
        random.shuffle(test_set)

        # Add IDs
        for idx, item in enumerate(test_set):
            item["id"] = f"q_{idx+1:03d}"

        logger.info(f"Generated {len(test_set)} questions")

        # Save if path provided
        if output_path:
            self._save_test_set(test_set, output_path)

        return test_set

    def _generate_questions(
        self,
        documents: List[Dict[str, Any]],
        num_questions: int,
        difficulty: str,
    ) -> List[Dict[str, Any]]:
        """
        Generate questions of specific difficulty.

        Args:
            documents: Source documents
            num_questions: Number of questions to generate
            difficulty: Difficulty level (easy, medium, hard)

        Returns:
            List of question-answer pairs
        """
        questions = []
        question_types = self.synthetic_config.question_types

        # Sample documents
        sampled_docs = random.choices(documents, k=min(num_questions * 2, len(documents)))

        for doc in sampled_docs:
            if len(questions) >= num_questions:
                break

            # Random question type
            q_type = random.choice(question_types)

            try:
                qa_pair = self._generate_single_question(
                    document=doc,
                    difficulty=difficulty,
                    question_type=q_type,
                )

                if qa_pair:
                    qa_pair["source_doc_id"] = doc.get("id", "unknown")
                    qa_pair["difficulty"] = difficulty
                    qa_pair["question_type"] = q_type
                    questions.append(qa_pair)

                    logger.debug(f"Generated {difficulty} {q_type} question: {qa_pair['question'][:50]}...")

            except Exception as e:
                logger.error(f"Error generating question from doc: {e}")
                continue

        return questions

    def _generate_single_question(
        self,
        document: Dict[str, Any],
        difficulty: str,
        question_type: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Generate single question from document.

        Args:
            document: Source document
            difficulty: Difficulty level
            question_type: Type of question

        Returns:
            Question-answer pair dict
        """
        text = document.get("text", "")
        if not text or len(text) < 50:
            return None

        # Build prompt based on difficulty and type
        prompt = self._build_generation_prompt(text, difficulty, question_type)

        try:
            response = self.client.generate_json(
                prompt=prompt,
                model=self.model,
                temperature=self.synthetic_config.temperature,
            )

            # Parse response
            question = response.get("question", "").strip()
            answer = response.get("answer", "").strip()
            relevant_contexts = response.get("relevant_context", text[:500])

            if not question or not answer:
                logger.warning("Empty question or answer generated")
                return None

            return {
                "question": question,
                "expected_answer": answer,
                "relevant_context": relevant_contexts,
                "source_text": text[:1000],  # First 1000 chars
            }

        except Exception as e:
            logger.error(f"Error in single question generation: {e}")
            return None

    def _build_generation_prompt(
        self,
        text: str,
        difficulty: str,
        question_type: str,
    ) -> str:
        """
        Build prompt for question generation.

        Args:
            text: Source text
            difficulty: Difficulty level
            question_type: Type of question

        Returns:
            Prompt string
        """
        # Truncate text if too long
        text = text[:2000]

        # Difficulty instructions
        difficulty_instructions = {
            "easy": "Generate a simple, straightforward question that can be answered directly from the text.",
            "medium": "Generate a moderately complex question that requires understanding and some inference.",
            "hard": "Generate a challenging question that requires deep understanding and synthesis of information.",
        }

        # Question type instructions
        type_instructions = {
            "factual": "Focus on specific facts, numbers, names, or definitions.",
            "reasoning": "Require reasoning, cause-effect analysis, or logical inference.",
            "comparison": "Compare concepts, procedures, or specifications.",
        }

        prompt = f"""Generate a {difficulty} difficulty {question_type} question from the following text.

Text:
{text}

Instructions:
- {difficulty_instructions.get(difficulty, '')}
- {type_instructions.get(question_type, '')}
- The question must be answerable from the text
- Provide both the question and the expected answer

Respond in JSON format:
{{
  "question": "Your generated question here",
  "answer": "The expected answer from the text",
  "relevant_context": "The specific part of text that answers this question"
}}"""

        return prompt

    def _save_test_set(self, test_set: List[Dict[str, Any]], output_path: Path) -> None:
        """
        Save test set to JSONL file.

        Args:
            test_set: Test set to save
            output_path: Output file path
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            for item in test_set:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')

        logger.info(f"Test set saved to: {output_path}")

    def load_corpus(self, corpus_path: Path) -> List[Dict[str, Any]]:
        """
        Load corpus from JSONL file.

        Args:
            corpus_path: Path to corpus file

        Returns:
            List of documents
        """
        documents = []

        with open(corpus_path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                try:
                    doc = json.loads(line.strip())
                    if 'text' in doc:
                        documents.append(doc)
                except json.JSONDecodeError as e:
                    logger.warning(f"Line {line_num}: Invalid JSON: {e}")

        logger.info(f"Loaded {len(documents)} documents from {corpus_path}")
        return documents

    def generate_from_corpus(
        self,
        corpus_path: Path,
        output_path: Path,
    ) -> List[Dict[str, Any]]:
        """
        Generate test set from corpus file.

        Args:
            corpus_path: Path to corpus JSONL
            output_path: Path to save test set

        Returns:
            Generated test set
        """
        documents = self.load_corpus(corpus_path)

        if not documents:
            raise ValueError(f"No documents loaded from {corpus_path}")

        return self.generate_test_set(documents, output_path)

    def augment_test_set(
        self,
        existing_test_set: List[Dict[str, Any]],
        num_additional: int,
        documents: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Augment existing test set with additional questions.

        Args:
            existing_test_set: Existing test set
            num_additional: Number of questions to add
            documents: Source documents

        Returns:
            Augmented test set
        """
        logger.info(f"Augmenting test set with {num_additional} questions...")

        # Temporarily adjust config
        original_num = self.synthetic_config.num_questions
        self.synthetic_config.num_questions = num_additional

        # Generate new questions
        new_questions = self.generate_test_set(documents)

        # Restore config
        self.synthetic_config.num_questions = original_num

        # Combine and update IDs
        augmented = existing_test_set + new_questions
        for idx, item in enumerate(augmented):
            item["id"] = f"q_{idx+1:03d}"

        logger.info(f"Test set augmented: {len(existing_test_set)} -> {len(augmented)} questions")

        return augmented

    def validate_test_set(self, test_set: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validate test set quality.

        Args:
            test_set: Test set to validate

        Returns:
            Validation report
        """
        report = {
            "num_questions": len(test_set),
            "has_ids": all("id" in item for item in test_set),
            "has_questions": all("question" in item for item in test_set),
            "has_answers": all("expected_answer" in item for item in test_set),
            "difficulty_distribution": {},
            "type_distribution": {},
            "avg_question_length": 0,
            "avg_answer_length": 0,
            "issues": [],
        }

        # Distribution analysis
        for item in test_set:
            difficulty = item.get("difficulty", "unknown")
            q_type = item.get("question_type", "unknown")

            report["difficulty_distribution"][difficulty] = \
                report["difficulty_distribution"].get(difficulty, 0) + 1
            report["type_distribution"][q_type] = \
                report["type_distribution"].get(q_type, 0) + 1

        # Length analysis
        if test_set:
            total_q_len = sum(len(item.get("question", "")) for item in test_set)
            total_a_len = sum(len(item.get("expected_answer", "")) for item in test_set)
            report["avg_question_length"] = total_q_len / len(test_set)
            report["avg_answer_length"] = total_a_len / len(test_set)

        # Check for issues
        for item in test_set:
            if len(item.get("question", "")) < 10:
                report["issues"].append(f"Question too short: {item.get('id', 'unknown')}")
            if len(item.get("expected_answer", "")) < 5:
                report["issues"].append(f"Answer too short: {item.get('id', 'unknown')}")

        report["valid"] = not report["issues"]

        return report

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
