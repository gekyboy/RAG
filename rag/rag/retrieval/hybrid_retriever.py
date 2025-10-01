"""
Hybrid Retriever che combina TF-IDF, BM25 ed Embedding.

Enhanced version with optional advanced features:
- Query expansion
- HyDE (Hypothetical Document Embeddings)
- Contextual compression
- Adaptive top_k
"""

from typing import List, Dict, Any, Optional
from collections import defaultdict

from ..core.logger import get_logger
from ..core.config import RetrievalConfig, OllamaConfig
from ..core.exceptions import RetrievalError
from .base import BaseRetriever
from .tfidf_retriever import TFIDFRetriever
from .bm25_retriever import BM25Retriever
from .embedding_retriever import EmbeddingRetriever

logger = get_logger(__name__)


class HybridRetriever(BaseRetriever):
    """
    Retriever ibrido con fusion di multiple strategie.

    Combina TF-IDF, BM25 ed embedding con pesi configurabili
    usando Reciprocal Rank Fusion (RRF).

    Enhanced features (optional):
    - Query expansion for broader retrieval
    - HyDE for semantic gap bridging
    - Contextual compression for snippet extraction
    - Adaptive top_k based on query complexity
    """

    def __init__(
        self,
        config: Optional[RetrievalConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
        enable_query_expansion: bool = False,
        enable_hyde: bool = False,
        enable_compression: bool = False,
        enable_adaptive: bool = False,
    ):
        """
        Inizializza hybrid retriever.

        Args:
            config: Configurazione retrieval con pesi
            ollama_config: Configurazione Ollama per embedding
            enable_query_expansion: Enable query expansion (slower)
            enable_hyde: Enable HyDE retrieval (slower)
            enable_compression: Enable contextual compression
            enable_adaptive: Enable adaptive top_k adjustment

        Example:
            >>> # Basic hybrid retrieval
            >>> hybrid = HybridRetriever()
            >>> # Advanced hybrid with all features
            >>> hybrid = HybridRetriever(
            ...     enable_query_expansion=True,
            ...     enable_compression=True
            ... )
        """
        self.config = config or RetrievalConfig()
        self.ollama_config = ollama_config

        # Inizializza retrievers
        self.tfidf = TFIDFRetriever()
        self.bm25 = BM25Retriever()
        self.embedding = EmbeddingRetriever(ollama_config)

        self.documents = []

        # Advanced features flags
        self.enable_query_expansion = enable_query_expansion
        self.enable_hyde = enable_hyde
        self.enable_compression = enable_compression
        self.enable_adaptive = enable_adaptive

        # Lazy initialization of advanced components
        self._query_expander = None
        self._compressor = None

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Aggiunge documenti a tutti i retrievers."""
        self.documents = documents

        logger.info("Costruzione indici TF-IDF, BM25 ed Embedding...")

        self.tfidf.add_documents(documents)
        self.bm25.add_documents(documents)
        self.embedding.add_documents(documents)

        logger.info(f"Hybrid retriever pronto con {len(documents)} documenti")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Cerca con fusion di multiple strategie.

        Usa Reciprocal Rank Fusion (RRF) per combinare risultati.
        Supports optional advanced features when enabled.

        Args:
            query: Search query
            top_k: Number of results to return
            filters: Metadata filters

        Returns:
            Retrieved and ranked results
        """
        # Step 1: Query preprocessing
        queries_to_search = self._preprocess_query(query)

        # Step 2: Adaptive top_k adjustment
        retrieval_top_k = self._compute_retrieval_top_k(query, top_k)

        # Step 3: Retrieve from all strategies
        all_results = []
        for search_query in queries_to_search:
            # HyDE transformation if enabled
            if self.enable_hyde:
                search_query = self._apply_hyde(search_query)

            # Retrieve from each retriever
            tfidf_results = self.tfidf.search(search_query, retrieval_top_k * 2)
            bm25_results = self.bm25.search(search_query, retrieval_top_k * 2)
            embedding_results = self.embedding.search(search_query, retrieval_top_k * 2)

            all_results.append({
                "query": search_query,
                "tfidf": tfidf_results,
                "bm25": bm25_results,
                "embedding": embedding_results,
            })

        # Step 4: RRF fusion across all query variants
        fused_results = self._rrf_fusion(all_results)

        # Step 5: Apply compression if enabled
        if self.enable_compression:
            fused_results = self._apply_compression(fused_results, query)

        # Step 6: Return top_k results
        return fused_results[:top_k]

    def _preprocess_query(self, query: str) -> List[str]:
        """
        Preprocess query with optional expansion.

        Args:
            query: Original query

        Returns:
            List of queries to search (includes original if expansion enabled)
        """
        if not self.enable_query_expansion:
            return [query]

        # Lazy load query expander
        if self._query_expander is None:
            from .query_expander import QueryExpander
            self._query_expander = QueryExpander(
                ollama_config=self.ollama_config,
                num_expansions=2,  # Original + 2 variants
            )

        try:
            expanded = self._query_expander.expand(query)
            logger.info(f"Query expanded to {len(expanded)} variants")
            return expanded
        except Exception as e:
            logger.warning(f"Query expansion failed: {e}. Using original query.")
            return [query]

    def _compute_retrieval_top_k(self, query: str, requested_top_k: int) -> int:
        """
        Compute retrieval top_k with optional adaptive adjustment.

        Args:
            query: Search query
            requested_top_k: User-requested top_k

        Returns:
            Adjusted top_k for retrieval
        """
        if not self.enable_adaptive:
            return requested_top_k

        # Simple heuristic: adjust based on query length
        word_count = len(query.split())

        if word_count <= 3:
            # Simple query: reduce top_k
            return max(requested_top_k, 5)
        elif word_count > 10:
            # Complex query: increase top_k
            return max(requested_top_k, 15)
        else:
            # Medium: use requested
            return requested_top_k

    def _apply_hyde(self, query: str) -> str:
        """
        Apply HyDE transformation to query.

        Args:
            query: Original query

        Returns:
            Hypothetical answer (or original if HyDE fails)
        """
        try:
            from ..core.ollama_client import OllamaClient

            ollama = OllamaClient(self.ollama_config)
            prompt = f"""Please write a brief hypothetical answer to the following question as if it were from a technical document.

Question: {query}

Hypothetical Answer:"""

            hypothesis = ollama.generate(
                prompt=prompt,
                temperature=0.7,
                max_tokens=150,
            )

            logger.info(f"HyDE hypothesis generated: {hypothesis[:80]}...")
            return hypothesis.strip()

        except Exception as e:
            logger.warning(f"HyDE generation failed: {e}. Using original query.")
            return query

    def _rrf_fusion(
        self,
        all_results: List[Dict[str, Any]],
        k: int = 60
    ) -> List[Dict[str, Any]]:
        """
        RRF fusion across multiple query variants and retrievers.

        Args:
            all_results: List of result sets from different queries
            k: RRF constant

        Returns:
            Fused and ranked results
        """
        # RRF scoring
        rrf_scores = defaultdict(float)

        for result_set in all_results:
            # Processa risultati TF-IDF
            for rank, result in enumerate(result_set["tfidf"], 1):
                doc_id = id(result.get('text'))
                rrf_scores[doc_id] += self.config.weights.tfidf / (k + rank)

            # Processa risultati BM25
            for rank, result in enumerate(result_set["bm25"], 1):
                doc_id = id(result.get('text'))
                rrf_scores[doc_id] += self.config.weights.bm25 / (k + rank)

            # Processa risultati Embedding
            for rank, result in enumerate(result_set["embedding"], 1):
                doc_id = id(result.get('text'))
                rrf_scores[doc_id] += self.config.weights.embedding / (k + rank)

        # Combina e ordina
        all_docs = {}
        for result_set in all_results:
            for results in [result_set["tfidf"], result_set["bm25"], result_set["embedding"]]:
                for result in results:
                    doc_id = id(result.get('text'))
                    if doc_id not in all_docs:
                        all_docs[doc_id] = result

        # Aggiungi RRF score e ordina
        scored_results = []
        for doc_id, result in all_docs.items():
            result_copy = result.copy()
            result_copy['score'] = rrf_scores[doc_id]
            result_copy['retriever'] = 'hybrid_rrf'
            scored_results.append(result_copy)

        scored_results.sort(key=lambda x: x['score'], reverse=True)

        return scored_results

    def _apply_compression(
        self,
        results: List[Dict[str, Any]],
        query: str
    ) -> List[Dict[str, Any]]:
        """
        Apply contextual compression to results.

        Args:
            results: Results to compress
            query: Original query

        Returns:
            Compressed results
        """
        if self._compressor is None:
            from .compressor import ContextualCompressor
            self._compressor = ContextualCompressor(
                ollama_config=self.ollama_config,
                compression_ratio=0.7,
                preserve_citations=True,
            )

        try:
            compressed = self._compressor.compress(
                results,
                query,
                use_llm_rerank=False,  # Use simple reranking for speed
            )
            logger.info(f"Compressed {len(results)} to {len(compressed)} results")
            return compressed
        except Exception as e:
            logger.warning(f"Compression failed: {e}. Returning original results.")
            return results

    @property
    def num_documents(self) -> int:
        return len(self.documents)

    def clear(self) -> None:
        """Svuota tutti gli indici."""
        self.tfidf.clear()
        self.bm25.clear()
        self.embedding.clear()
        self.documents = []
        logger.info("All retriever indices cleared")
