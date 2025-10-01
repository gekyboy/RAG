"""
Contextual Compression for reranking and snippet extraction.

Reranks retrieved documents by relevance and extracts relevant snippets
to compress contexts while preserving important information and citations.
"""

from typing import List, Dict, Any, Optional
import re

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.ollama_client import OllamaClient
from ..core.exceptions import RetrievalError

logger = get_logger(__name__)


class ContextualCompressor:
    """
    Compresses and reranks retrieval results.

    Performs:
    1. Reranking by relevance to query
    2. Snippet extraction from documents
    3. Redundancy removal
    4. Citation preservation

    Example:
        >>> from rag.retrieval import ContextualCompressor
        >>> compressor = ContextualCompressor(compression_ratio=0.5)
        >>> compressed = compressor.compress(results, query)
    """

    def __init__(
        self,
        ollama_client: Optional[OllamaClient] = None,
        ollama_config: Optional[OllamaConfig] = None,
        compression_ratio: float = 0.6,
        preserve_citations: bool = True,
        rerank_top_k: Optional[int] = None,
        min_snippet_length: int = 100,
        max_snippet_length: int = 500,
    ):
        """
        Initialize ContextualCompressor.

        Args:
            ollama_client: Ollama client for LLM-based reranking
            ollama_config: Ollama configuration
            compression_ratio: Target compression ratio (0-1, lower = more compression)
            preserve_citations: Keep metadata for citations
            rerank_top_k: Number of top results to keep after reranking (None = all)
            min_snippet_length: Minimum snippet length in chars
            max_snippet_length: Maximum snippet length in chars

        Example:
            >>> compressor = ContextualCompressor(compression_ratio=0.5)
        """
        self.ollama = ollama_client or OllamaClient(ollama_config)
        self.compression_ratio = max(0.1, min(1.0, compression_ratio))
        self.preserve_citations = preserve_citations
        self.rerank_top_k = rerank_top_k
        self.min_snippet_length = min_snippet_length
        self.max_snippet_length = max_snippet_length

    def compress(
        self,
        results: List[Dict[str, Any]],
        query: str,
        use_llm_rerank: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Compress and rerank retrieval results.

        Args:
            results: List of retrieval results
            query: Original query
            use_llm_rerank: Use LLM for reranking (slower but better)

        Returns:
            Compressed and reranked results

        Example:
            >>> compressor = ContextualCompressor()
            >>> compressed = compressor.compress(results, "What is Python?")
        """
        if not results:
            return []

        logger.info(f"Compressing {len(results)} results with ratio {self.compression_ratio}")

        # Step 1: Rerank by relevance
        if use_llm_rerank:
            reranked = self._rerank_llm(results, query)
        else:
            reranked = self._rerank_simple(results, query)

        # Step 2: Apply top_k filter if specified
        if self.rerank_top_k:
            reranked = reranked[:self.rerank_top_k]

        # Step 3: Extract relevant snippets
        compressed = []
        for result in reranked:
            snippet = self._extract_snippet(result, query)

            compressed_result = {
                "text": snippet,
                "score": result.get("score", 0.0),
                "retriever": result.get("retriever", "unknown"),
                "compressed": True,
            }

            # Preserve citations if enabled
            if self.preserve_citations and "metadata" in result:
                compressed_result["metadata"] = result["metadata"]

            compressed.append(compressed_result)

        # Step 4: Remove redundant results
        deduplicated = self._remove_redundancy(compressed)

        logger.info(f"Compressed to {len(deduplicated)} results")
        return deduplicated

    def _rerank_llm(
        self,
        results: List[Dict[str, Any]],
        query: str
    ) -> List[Dict[str, Any]]:
        """
        Rerank using LLM to assess relevance.

        Args:
            results: Results to rerank
            query: Query for relevance assessment

        Returns:
            Reranked results
        """
        reranked = []

        for idx, result in enumerate(results):
            try:
                # Get relevance score from LLM
                relevance = self._assess_relevance(result["text"], query)
                result_copy = result.copy()
                result_copy["rerank_score"] = relevance
                result_copy["original_rank"] = idx
                reranked.append(result_copy)

            except Exception as e:
                logger.warning(f"LLM reranking failed for result {idx}: {e}")
                # Keep original score
                result_copy = result.copy()
                result_copy["rerank_score"] = result.get("score", 0.0)
                result_copy["original_rank"] = idx
                reranked.append(result_copy)

        # Sort by rerank score
        reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
        return reranked

    def _assess_relevance(self, text: str, query: str) -> float:
        """
        Assess relevance of text to query using LLM.

        Args:
            text: Document text
            query: Query

        Returns:
            Relevance score (0-1)
        """
        # Truncate text if too long
        max_text_len = 1000
        if len(text) > max_text_len:
            text = text[:max_text_len] + "..."

        prompt = f"""Rate the relevance of the following text to the query on a scale from 0 to 10.
Respond with ONLY a single number (0-10), no explanation.

Query: {query}

Text: {text}

Relevance Score (0-10):"""

        try:
            response = self.ollama.generate(
                prompt=prompt,
                temperature=0.0,
                max_tokens=10,
            )

            # Extract numeric score
            score_str = response.strip()
            score = float(re.findall(r'\d+', score_str)[0]) if re.findall(r'\d+', score_str) else 5.0
            # Normalize to 0-1
            return min(10.0, max(0.0, score)) / 10.0

        except Exception as e:
            logger.warning(f"Relevance assessment failed: {e}")
            return 0.5  # Default mid-range score

    def _rerank_simple(
        self,
        results: List[Dict[str, Any]],
        query: str
    ) -> List[Dict[str, Any]]:
        """
        Simple keyword-based reranking.

        Args:
            results: Results to rerank
            query: Query

        Returns:
            Reranked results
        """
        query_terms = set(query.lower().split())

        reranked = []
        for idx, result in enumerate(results):
            text = result.get("text", "").lower()
            # Count query term matches
            matches = sum(1 for term in query_terms if term in text)
            overlap_score = matches / len(query_terms) if query_terms else 0.0

            result_copy = result.copy()
            # Combine original score with overlap
            original_score = result.get("score", 0.0)
            result_copy["rerank_score"] = 0.7 * original_score + 0.3 * overlap_score
            result_copy["original_rank"] = idx
            reranked.append(result_copy)

        reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
        return reranked

    def _extract_snippet(self, result: Dict[str, Any], query: str) -> str:
        """
        Extract most relevant snippet from document.

        Args:
            result: Result with text
            query: Query for relevance

        Returns:
            Extracted snippet
        """
        text = result.get("text", "")

        if len(text) <= self.max_snippet_length:
            return text

        # Split into sentences
        sentences = re.split(r'[.!?]+', text)
        query_terms = set(query.lower().split())

        # Score sentences by query term overlap
        scored_sentences = []
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 20:  # Skip very short sentences
                continue

            sentence_lower = sentence.lower()
            matches = sum(1 for term in query_terms if term in sentence_lower)
            score = matches / len(query_terms) if query_terms else 0.0

            scored_sentences.append((score, sentence))

        # Sort by score
        scored_sentences.sort(key=lambda x: x[0], reverse=True)

        # Build snippet from top sentences
        snippet_parts = []
        current_length = 0

        for score, sentence in scored_sentences:
            if current_length + len(sentence) > self.max_snippet_length:
                break

            snippet_parts.append(sentence)
            current_length += len(sentence)

            if current_length >= self.min_snippet_length:
                break

        # Join and return
        snippet = '. '.join(snippet_parts)
        if snippet and not snippet.endswith('.'):
            snippet += '.'

        return snippet if snippet else text[:self.max_snippet_length]

    def _remove_redundancy(
        self,
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Remove redundant/duplicate results.

        Args:
            results: Results to deduplicate

        Returns:
            Deduplicated results
        """
        seen_texts = set()
        deduplicated = []

        for result in results:
            text = result.get("text", "")
            text_normalized = re.sub(r'\s+', ' ', text.lower().strip())

            # Check for exact duplicates
            if text_normalized in seen_texts:
                continue

            # Check for high similarity (simple heuristic)
            is_redundant = False
            for seen in seen_texts:
                # If one text is substring of another, consider redundant
                if text_normalized in seen or seen in text_normalized:
                    is_redundant = True
                    break

            if not is_redundant:
                seen_texts.add(text_normalized)
                deduplicated.append(result)

        return deduplicated

    def compress_to_token_limit(
        self,
        results: List[Dict[str, Any]],
        query: str,
        max_tokens: int = 2000,
        tokens_per_char: float = 0.25,  # Rough estimate
    ) -> List[Dict[str, Any]]:
        """
        Compress results to fit within token limit.

        Args:
            results: Results to compress
            query: Query
            max_tokens: Maximum token budget
            tokens_per_char: Tokens per character estimate

        Returns:
            Compressed results within token limit

        Example:
            >>> compressor = ContextualCompressor()
            >>> compressed = compressor.compress_to_token_limit(results, query, max_tokens=1000)
        """
        max_chars = int(max_tokens / tokens_per_char)
        compressed = self.compress(results, query, use_llm_rerank=False)

        # Truncate to fit budget
        total_chars = 0
        final_results = []

        for result in compressed:
            text = result.get("text", "")
            if total_chars + len(text) > max_chars:
                # Include partial result if space allows
                remaining = max_chars - total_chars
                if remaining > self.min_snippet_length:
                    result_copy = result.copy()
                    result_copy["text"] = text[:remaining] + "..."
                    final_results.append(result_copy)
                break

            final_results.append(result)
            total_chars += len(text)

        logger.info(f"Compressed to {len(final_results)} results within {max_tokens} tokens")
        return final_results
