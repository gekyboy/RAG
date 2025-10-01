"""
Adaptive Retriever with dynamic parameter adjustment.

Analyzes query complexity and dynamically adjusts retrieval parameters
(top_k, weights, strategies) for optimal performance.
"""

from typing import List, Dict, Any, Optional
import re

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..core.ollama_client import OllamaClient
from .base import BaseRetriever

logger = get_logger(__name__)


class AdaptiveRetriever(BaseRetriever):
    """
    Retriever with adaptive parameter tuning based on query analysis.

    Dynamically adjusts:
    - top_k: Based on query complexity (3-20)
    - Retrieval weights: Based on query type (keyword vs semantic)
    - Strategies: Enable/disable advanced features adaptively

    Example:
        >>> from rag.retrieval import AdaptiveRetriever, HybridRetriever
        >>> base = HybridRetriever()
        >>> adaptive = AdaptiveRetriever(base_retriever=base)
        >>> results = adaptive.search("complex query here", top_k=10)
    """

    def __init__(
        self,
        base_retriever: BaseRetriever,
        ollama_client: Optional[OllamaClient] = None,
        ollama_config: Optional[OllamaConfig] = None,
        min_top_k: int = 3,
        max_top_k: int = 20,
        complexity_threshold: float = 0.6,
        enable_adaptive: bool = True,
    ):
        """
        Initialize AdaptiveRetriever.

        Args:
            base_retriever: Underlying retriever
            ollama_client: Ollama client for query analysis
            ollama_config: Ollama configuration
            min_top_k: Minimum top_k for simple queries
            max_top_k: Maximum top_k for complex queries
            complexity_threshold: Threshold for considering query complex (0-1)
            enable_adaptive: Enable adaptive behavior (False = passthrough)

        Example:
            >>> adaptive = AdaptiveRetriever(
            ...     base_retriever=hybrid,
            ...     min_top_k=3,
            ...     max_top_k=15
            ... )
        """
        self.base_retriever = base_retriever
        self.ollama = ollama_client or OllamaClient(ollama_config)
        self.min_top_k = min_top_k
        self.max_top_k = max_top_k
        self.complexity_threshold = complexity_threshold
        self.enable_adaptive = enable_adaptive

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Add documents to base retriever.

        Args:
            documents: List of documents
        """
        self.base_retriever.add_documents(documents)
        logger.info(f"AdaptiveRetriever indexed {len(documents)} documents")

    def search(
        self,
        query: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Adaptive search with dynamic parameter adjustment.

        Analyzes query complexity and adjusts retrieval parameters
        for optimal results.

        Args:
            query: Search query
            top_k: Default top_k (will be adjusted if adaptive enabled)
            filters: Metadata filters

        Returns:
            Retrieved documents

        Example:
            >>> adaptive = AdaptiveRetriever(base_retriever)
            >>> results = adaptive.search("What is Python?", top_k=10)
        """
        if not self.enable_adaptive:
            # Passthrough to base retriever
            return self.base_retriever.search(query, top_k, filters)

        # Analyze query
        analysis = self._analyze_query(query)

        # Adjust top_k based on complexity
        adjusted_top_k = self._compute_adaptive_top_k(
            analysis["complexity"],
            requested_top_k=top_k
        )

        logger.info(
            f"Query analysis: complexity={analysis['complexity']:.2f}, "
            f"type={analysis['type']}, adjusted_top_k={adjusted_top_k}"
        )

        # Retrieve with adjusted parameters
        results = self.base_retriever.search(query, adjusted_top_k, filters)

        # Add analysis metadata
        for result in results:
            result["query_complexity"] = analysis["complexity"]
            result["query_type"] = analysis["type"]
            result["adaptive_top_k"] = adjusted_top_k

        # Return requested top_k (may be less than retrieved)
        return results[:top_k]

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """
        Analyze query to determine complexity and type.

        Args:
            query: Query to analyze

        Returns:
            Analysis results with complexity score and type
        """
        # Basic heuristics
        complexity_score = self._compute_complexity_heuristic(query)

        # Determine query type
        query_type = self._classify_query_type(query)

        return {
            "complexity": complexity_score,
            "type": query_type,
            "length": len(query),
            "word_count": len(query.split()),
        }

    def _compute_complexity_heuristic(self, query: str) -> float:
        """
        Compute query complexity using heuristics.

        Args:
            query: Query string

        Returns:
            Complexity score (0-1)
        """
        score = 0.0

        # Length-based factors
        word_count = len(query.split())
        if word_count > 15:
            score += 0.3
        elif word_count > 10:
            score += 0.2
        elif word_count > 5:
            score += 0.1

        # Question words (who, what, where, when, why, how)
        question_words = ['who', 'what', 'where', 'when', 'why', 'how', 'which']
        if any(word in query.lower() for word in question_words):
            score += 0.1

        # Complex patterns
        complex_patterns = [
            r'compare.*with',
            r'difference between',
            r'how.*work',
            r'explain.*process',
            r'what.*relationship',
            r'analyze',
            r'evaluate',
            r'multiple',
            r'various',
            r'several',
        ]

        for pattern in complex_patterns:
            if re.search(pattern, query.lower()):
                score += 0.15
                break

        # Compound sentences (contains 'and', 'or', 'but')
        connectors = [' and ', ' or ', ' but ', ' however ', ' moreover ']
        if any(conn in query.lower() for conn in connectors):
            score += 0.15

        # Normalize to 0-1
        return min(1.0, score)

    def _classify_query_type(self, query: str) -> str:
        """
        Classify query type.

        Args:
            query: Query string

        Returns:
            Query type: 'keyword', 'semantic', 'hybrid'
        """
        query_lower = query.lower()

        # Keyword query indicators
        keyword_indicators = [
            len(query.split()) <= 3,  # Very short
            not any(q in query_lower for q in ['what', 'how', 'why', 'when', 'where']),
            not any(p in query_lower for p in ['is', 'are', 'does', 'do', 'can']),
        ]

        if sum(keyword_indicators) >= 2:
            return "keyword"

        # Semantic query indicators
        semantic_indicators = [
            any(q in query_lower for q in ['explain', 'describe', 'compare']),
            len(query.split()) > 10,
            '?' in query,
        ]

        if sum(semantic_indicators) >= 2:
            return "semantic"

        return "hybrid"

    def _compute_adaptive_top_k(
        self,
        complexity: float,
        requested_top_k: int
    ) -> int:
        """
        Compute adaptive top_k based on complexity.

        Args:
            complexity: Query complexity (0-1)
            requested_top_k: User-requested top_k

        Returns:
            Adjusted top_k value
        """
        # Simple queries: use min_top_k
        # Complex queries: use higher top_k
        if complexity < 0.3:
            adaptive_k = self.min_top_k
        elif complexity < self.complexity_threshold:
            # Linear interpolation
            range_k = self.max_top_k - self.min_top_k
            adaptive_k = self.min_top_k + int(range_k * complexity)
        else:
            # Very complex: use max_top_k
            adaptive_k = self.max_top_k

        # Respect user's requested top_k as upper bound
        # (don't retrieve less than requested, but can retrieve more)
        return max(requested_top_k, adaptive_k)

    def analyze_query_detailed(self, query: str) -> Dict[str, Any]:
        """
        Perform detailed query analysis for debugging/monitoring.

        Args:
            query: Query to analyze

        Returns:
            Detailed analysis results

        Example:
            >>> adaptive = AdaptiveRetriever(base_retriever)
            >>> analysis = adaptive.analyze_query_detailed("complex query")
            >>> print(f"Complexity: {analysis['complexity']}")
        """
        analysis = self._analyze_query(query)

        # Add recommendations
        if analysis["complexity"] > self.complexity_threshold:
            recommendations = [
                "Consider using query expansion",
                "Enable HyDE for better semantic matching",
                "Increase top_k for broader context",
            ]
        elif analysis["complexity"] < 0.3:
            recommendations = [
                "Simple query: keyword search sufficient",
                "Lower top_k to reduce noise",
            ]
        else:
            recommendations = [
                "Medium complexity: hybrid approach recommended",
            ]

        analysis["recommendations"] = recommendations
        analysis["adjusted_top_k"] = self._compute_adaptive_top_k(
            analysis["complexity"],
            requested_top_k=10  # Default for analysis
        )

        return analysis

    @property
    def num_documents(self) -> int:
        """Get number of documents in base retriever."""
        return self.base_retriever.num_documents

    def clear(self) -> None:
        """Clear base retriever."""
        self.base_retriever.clear()
        logger.info("AdaptiveRetriever cleared")
