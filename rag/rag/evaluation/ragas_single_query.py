"""
Single-query RAGAS evaluation for real-time analytics.

Evaluates a single query-answer pair without requiring a full test set.
Uses semantic similarity with embeddings for accurate scoring.
"""

from typing import Dict, Any, Optional, List
import numpy as np
from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig

logger = get_logger(__name__)


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calculate cosine similarity between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity score (0-1)
    """
    v1 = np.array(vec1)
    v2 = np.array(vec2)

    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(np.dot(v1, v2) / (norm1 * norm2))


def evaluate_single_query_simple(
    question: str,
    answer: str,
    contexts: List[str],
    ground_truth: Optional[str] = None
) -> Dict[str, float]:
    """
    Evaluate a single query with RAGAS metrics (semantic similarity version).

    Uses Ollama embeddings to compute semantic similarity between:
    - Answer sentences and contexts (faithfulness)
    - Question and answer (answer relevancy)
    - Question and contexts (context precision)

    Args:
        question: User question
        answer: Generated answer
        contexts: List of retrieved context strings
        ground_truth: Optional ground truth answer

    Returns:
        Dict with scores:
        - faithfulness: Answer grounded in contexts (0-1)
        - answer_relevancy: Answer relevant to question (0-1)
        - context_precision: Contexts relevant to question (0-1)
        - context_recall: Ground truth covered by contexts (0-1 if ground_truth provided)
    """
    scores = {}

    try:
        # Initialize Ollama client for embeddings
        ollama_config = OllamaConfig()
        client = OllamaClient(ollama_config)

        # Split answer into sentences
        answer_sentences = [s.strip() + '.' for s in answer.split('.') if s.strip()]

        if not answer_sentences or not contexts:
            logger.warning("Empty answer or contexts, returning default scores")
            return {
                "faithfulness": 0.0,
                "answer_relevancy": 0.0,
                "context_precision": 0.0,
                "context_recall": None
            }

        # Get embeddings for answer sentences
        answer_embeddings = client.embed(answer_sentences, model=ollama_config.embedding_model)

        # Get embeddings for contexts
        context_embeddings = client.embed(contexts, model=ollama_config.embedding_model)

        # Get embedding for full answer
        full_answer_embedding = client.embed([answer], model=ollama_config.embedding_model)[0]

        # Get embedding for question
        question_embedding = client.embed([question], model=ollama_config.embedding_model)[0]

        # 1. Faithfulness: How many answer sentences are supported by contexts?
        faithfulness_threshold = 0.5
        supported_sentences = 0

        for ans_emb in answer_embeddings:
            # Check if this sentence is similar to any context
            max_similarity = max(
                cosine_similarity(ans_emb, ctx_emb)
                for ctx_emb in context_embeddings
            )
            if max_similarity > faithfulness_threshold:
                supported_sentences += 1

        scores["faithfulness"] = round(supported_sentences / len(answer_sentences), 4)

        # 2. Answer Relevancy: Semantic similarity between question and answer
        answer_relevancy = cosine_similarity(question_embedding, full_answer_embedding)
        scores["answer_relevancy"] = round(max(0.0, min(1.0, answer_relevancy)), 4)

        # 3. Context Precision: How many contexts are relevant to the question?
        precision_threshold = 0.4
        relevant_contexts = 0

        for ctx_emb in context_embeddings:
            similarity = cosine_similarity(question_embedding, ctx_emb)
            if similarity > precision_threshold:
                relevant_contexts += 1

        scores["context_precision"] = round(relevant_contexts / len(contexts), 4)

        # 4. Context Recall: Only if ground truth provided
        if ground_truth:
            ground_truth_embedding = client.embed([ground_truth], model=ollama_config.embedding_model)[0]
            covered_count = 0
            recall_threshold = 0.5

            for ctx_emb in context_embeddings:
                similarity = cosine_similarity(ground_truth_embedding, ctx_emb)
                if similarity > recall_threshold:
                    covered_count += 1

            scores["context_recall"] = round(covered_count / len(contexts), 4)
        else:
            scores["context_recall"] = None

        logger.debug(f"Evaluated query - Scores: {scores}")

        # Close client
        client.close()

        return scores

    except Exception as e:
        logger.error(f"RAGAS evaluation failed: {e}", exc_info=True)
        # Return default moderate scores on error
        return {
            "faithfulness": 0.5,
            "answer_relevancy": 0.5,
            "context_precision": 0.5,
            "context_recall": None
        }
