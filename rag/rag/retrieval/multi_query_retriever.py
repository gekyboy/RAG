"""
Multi-Query Retriever for enhanced recall through query diversification.

Generates multiple query variants, retrieves for each, and merges results
with deduplication to improve coverage and recall.
"""

from typing import List, Dict, Any, Optional
from collections import defaultdict

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.exceptions import RetrievalError
from .base import BaseRetriever
from .query_expander import QueryExpander

logger = get_logger(__name__)


class MultiQueryRetriever(BaseRetriever):
    """
    Retriever that generates and searches multiple query variants.

    Uses query expansion to create semantically similar queries,
    retrieves for each variant, and merges results with deduplication.

    Example:
        >>> from rag.retrieval import MultiQueryRetriever, TFIDFRetriever
        >>> base_retriever = TFIDFRetriever()
        >>> multi_query = MultiQueryRetriever(
        ...     base_retriever=base_retriever,
        ...     num_query_variants=3
        ... )
        >>> results = multi_query.search("What is Python?", top_k=5)
    """

    def __init__(
        self,
        base_retriever: BaseRetriever,
        ollama_config: Optional[OllamaConfig] = None,
        num_query_variants: int = 3,
        merge_strategy: str = "rrf",
        expansion_temperature: float = 0.7,
    ):
        """
        Initialize MultiQueryRetriever.

        Args:
            base_retriever: Underlying retriever to use for each query
            ollama_config: Ollama configuration for query expansion
            num_query_variants: Number of query variants to generate (including original)
            merge_strategy: Strategy for merging results ('rrf' or 'max_score')
            expansion_temperature: Temperature for query expansion LLM

        Raises:
            ValueError: If num_query_variants < 1 or merge_strategy invalid
        """
        if num_query_variants < 1:
            raise ValueError("num_query_variants must be >= 1")

        if merge_strategy not in ["rrf", "max_score"]:
            raise ValueError("merge_strategy must be 'rrf' or 'max_score'")

        self.base_retriever = base_retriever
        self.num_query_variants = num_query_variants
        self.merge_strategy = merge_strategy

        # Initialize query expander (num_expansions = total - 1 for original)
        self.expander = QueryExpander(
            ollama_config=ollama_config,
            num_expansions=num_query_variants - 1,
            temperature=expansion_temperature,
        )

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Add documents to base retriever.

        Args:
            documents: List of documents with 'text' and 'metadata'
        """
        self.base_retriever.add_documents(documents)
        logger.info(f"MultiQueryRetriever indexed {len(documents)} documents")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search using multiple query variants and merge results.

        Args:
            query: Original search query
            top_k: Number of final results to return
            filters: Metadata filters (passed to base retriever)

        Returns:
            Merged and deduplicated results sorted by score

        Example:
            >>> retriever = MultiQueryRetriever(base_retriever)
            >>> results = retriever.search("Python installation", top_k=5)
        """
        # Generate query variants
        query_variants = self.expander.expand(query)
        logger.info(f"Generated {len(query_variants)} query variants")

        # Retrieve for each variant (use higher top_k for merging)
        retrieval_top_k = top_k * 2
        all_results = {}

        for idx, variant in enumerate(query_variants):
            try:
                results = self.base_retriever.search(
                    variant,
                    top_k=retrieval_top_k,
                    filters=filters
                )

                # Store results with variant index
                for result in results:
                    doc_id = self._get_doc_id(result)
                    if doc_id not in all_results:
                        all_results[doc_id] = {
                            "result": result,
                            "variant_ranks": {},
                            "variant_scores": {},
                        }

                    all_results[doc_id]["variant_ranks"][idx] = len(all_results[doc_id]["variant_ranks"])
                    all_results[doc_id]["variant_scores"][idx] = result.get("score", 0.0)

            except Exception as e:
                logger.warning(f"Retrieval failed for variant '{variant}': {e}")
                continue

        # Merge results
        if self.merge_strategy == "rrf":
            merged = self._merge_rrf(all_results, len(query_variants))
        else:  # max_score
            merged = self._merge_max_score(all_results)

        # Sort by final score and return top_k
        merged.sort(key=lambda x: x["score"], reverse=True)
        return merged[:top_k]

    def _get_doc_id(self, result: Dict[str, Any]) -> str:
        """
        Get unique document ID from result.

        Args:
            result: Result dictionary

        Returns:
            Document ID (uses text hash if no metadata.id)
        """
        metadata = result.get("metadata", {})
        if "id" in metadata:
            return str(metadata["id"])

        # Fallback: use text hash
        text = result.get("text", "")
        return str(hash(text))

    def _merge_rrf(
        self,
        all_results: Dict[str, Dict[str, Any]],
        num_variants: int,
        k: int = 60
    ) -> List[Dict[str, Any]]:
        """
        Merge results using Reciprocal Rank Fusion.

        Args:
            all_results: Dictionary of all results with variant ranks
            num_variants: Total number of query variants
            k: RRF constant (default 60)

        Returns:
            List of merged results with RRF scores
        """
        merged = []

        for doc_id, info in all_results.items():
            rrf_score = 0.0

            # Compute RRF score across all variants
            for variant_idx in range(num_variants):
                if variant_idx in info["variant_ranks"]:
                    rank = info["variant_ranks"][variant_idx] + 1  # 1-indexed
                    rrf_score += 1.0 / (k + rank)

            # Create merged result
            result = info["result"].copy()
            result["score"] = rrf_score
            result["retriever"] = "multi_query_rrf"
            result["num_variants_found"] = len(info["variant_ranks"])

            merged.append(result)

        return merged

    def _merge_max_score(
        self,
        all_results: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Merge results by taking maximum score across variants.

        Args:
            all_results: Dictionary of all results with variant scores

        Returns:
            List of merged results with max scores
        """
        merged = []

        for doc_id, info in all_results.items():
            # Get max score across all variants
            max_score = max(info["variant_scores"].values())

            # Create merged result
            result = info["result"].copy()
            result["score"] = max_score
            result["retriever"] = "multi_query_max"
            result["num_variants_found"] = len(info["variant_scores"])

            merged.append(result)

        return merged

    @property
    def num_documents(self) -> int:
        """Get number of documents in base retriever."""
        return self.base_retriever.num_documents

    def clear(self) -> None:
        """Clear base retriever index."""
        self.base_retriever.clear()
        logger.info("MultiQueryRetriever cleared")
