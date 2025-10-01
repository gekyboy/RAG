"""
HyDE (Hypothetical Document Embeddings) Retriever.

Generates a hypothetical answer to the query using LLM, then embeds
and retrieves documents similar to the hypothetical answer instead of
the original query. Often improves retrieval for complex queries.
"""

from typing import List, Dict, Any, Optional

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.ollama_client import OllamaClient
from ..core.exceptions import RetrievalError, OllamaError
from .base import BaseRetriever

logger = get_logger(__name__)


class HyDERetriever(BaseRetriever):
    """
    HyDE (Hypothetical Document Embeddings) retriever.

    Uses LLM to generate a hypothetical answer, then retrieves
    documents similar to that answer rather than the original query.

    This approach works well when:
    - Query is complex or indirect
    - Documents are written in different style than queries
    - Semantic gap between questions and answers is large

    Example:
        >>> from rag.retrieval import HyDERetriever, EmbeddingRetriever
        >>> base_retriever = EmbeddingRetriever()
        >>> hyde = HyDERetriever(base_retriever=base_retriever)
        >>> results = hyde.search("How does photosynthesis work?", top_k=5)
    """

    def __init__(
        self,
        base_retriever: BaseRetriever,
        ollama_client: Optional[OllamaClient] = None,
        ollama_config: Optional[OllamaConfig] = None,
        temperature: float = 0.7,
        max_tokens: int = 200,
        enable_hyde: bool = True,
    ):
        """
        Initialize HyDERetriever.

        Args:
            base_retriever: Underlying retriever (typically embedding-based)
            ollama_client: Ollama client for hypothesis generation
            ollama_config: Ollama config (creates client if client is None)
            temperature: Temperature for hypothesis generation
            max_tokens: Max tokens for hypothetical answer
            enable_hyde: If False, falls back to direct retrieval

        Example:
            >>> base = EmbeddingRetriever()
            >>> hyde = HyDERetriever(base, temperature=0.7)
        """
        self.base_retriever = base_retriever
        self.ollama = ollama_client or OllamaClient(ollama_config)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.enable_hyde = enable_hyde

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Add documents to base retriever.

        Args:
            documents: List of documents with 'text' and 'metadata'
        """
        self.base_retriever.add_documents(documents)
        logger.info(f"HyDERetriever indexed {len(documents)} documents")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search using HyDE approach.

        Generates hypothetical answer, then retrieves documents
        similar to the hypothesis instead of the original query.

        Args:
            query: Original search query
            top_k: Number of results to return
            filters: Metadata filters (passed to base retriever)

        Returns:
            Retrieved documents with scores

        Example:
            >>> hyde = HyDERetriever(base_retriever)
            >>> results = hyde.search("What causes rain?", top_k=5)
        """
        # If HyDE is disabled, use direct retrieval
        if not self.enable_hyde:
            logger.debug("HyDE disabled, using direct retrieval")
            return self.base_retriever.search(query, top_k, filters)

        # Generate hypothetical answer
        try:
            hypothesis = self._generate_hypothesis(query)
            logger.info(f"Generated hypothesis: {hypothesis[:100]}...")

            # Retrieve using hypothesis as query
            results = self.base_retriever.search(hypothesis, top_k, filters)

            # Mark results as HyDE-retrieved
            for result in results:
                result["retriever"] = "hyde"
                result["hypothesis"] = hypothesis

            return results

        except Exception as e:
            logger.warning(f"HyDE hypothesis generation failed: {e}. Falling back to direct retrieval.")
            # Fallback to direct retrieval
            return self.base_retriever.search(query, top_k, filters)

    def _generate_hypothesis(self, query: str) -> str:
        """
        Generate hypothetical answer to the query.

        Args:
            query: Original query

        Returns:
            Hypothetical answer text

        Raises:
            OllamaError: If generation fails
        """
        prompt = self._build_hypothesis_prompt(query)

        response = self.ollama.generate(
            prompt=prompt,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        # Clean and validate response
        hypothesis = response.strip()

        if not hypothesis:
            raise OllamaError("Generated empty hypothesis")

        return hypothesis

    def _build_hypothesis_prompt(self, query: str) -> str:
        """
        Build prompt for hypothetical answer generation.

        Args:
            query: Original query

        Returns:
            Hypothesis generation prompt
        """
        prompt = f"""Please write a hypothetical answer to the following question. The answer should be informative, detailed, and written as if it were extracted from a technical document or manual.

Question: {query}

Hypothetical Answer:"""
        return prompt

    def search_with_comparison(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Search and compare HyDE vs direct retrieval.

        Useful for evaluating HyDE effectiveness on specific queries.

        Args:
            query: Search query
            top_k: Number of results
            filters: Metadata filters

        Returns:
            Dictionary with both HyDE and direct results

        Example:
            >>> hyde = HyDERetriever(base_retriever)
            >>> comparison = hyde.search_with_comparison("query", top_k=5)
            >>> hyde_results = comparison["hyde_results"]
            >>> direct_results = comparison["direct_results"]
        """
        # Get HyDE results
        hyde_enabled_backup = self.enable_hyde
        self.enable_hyde = True
        hyde_results = self.search(query, top_k, filters)

        # Get direct results
        self.enable_hyde = False
        direct_results = self.search(query, top_k, filters)

        # Restore setting
        self.enable_hyde = hyde_enabled_backup

        return {
            "query": query,
            "hyde_results": hyde_results,
            "direct_results": direct_results,
            "hypothesis": hyde_results[0].get("hypothesis") if hyde_results else None,
        }

    @property
    def num_documents(self) -> int:
        """Get number of documents in base retriever."""
        return self.base_retriever.num_documents

    def clear(self) -> None:
        """Clear base retriever index."""
        self.base_retriever.clear()
        logger.info("HyDERetriever cleared")
