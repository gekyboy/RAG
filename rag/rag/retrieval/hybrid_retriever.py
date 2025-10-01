"""
Hybrid Retriever che combina TF-IDF, BM25 ed Embedding.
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
    """

    def __init__(
        self,
        config: Optional[RetrievalConfig] = None,
        ollama_config: Optional[OllamaConfig] = None,
    ):
        """
        Inizializza hybrid retriever.

        Args:
            config: Configurazione retrieval con pesi
            ollama_config: Configurazione Ollama per embedding
        """
        self.config = config or RetrievalConfig()

        # Inizializza retrievers
        self.tfidf = TFIDFRetriever()
        self.bm25 = BM25Retriever()
        self.embedding = EmbeddingRetriever(ollama_config)

        self.documents = []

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
        """
        # Recupera risultati da ciascun retriever
        tfidf_results = self.tfidf.search(query, top_k * 2)
        bm25_results = self.bm25.search(query, top_k * 2)
        embedding_results = self.embedding.search(query, top_k * 2)

        # RRF scoring
        rrf_scores = defaultdict(float)
        k = 60  # Costante RRF standard

        # Processa risultati TF-IDF
        for rank, result in enumerate(tfidf_results, 1):
            doc_id = id(result.get('text'))  # Use text as unique id
            rrf_scores[doc_id] += self.config.weights.tfidf / (k + rank)

        # Processa risultati BM25
        for rank, result in enumerate(bm25_results, 1):
            doc_id = id(result.get('text'))
            rrf_scores[doc_id] += self.config.weights.bm25 / (k + rank)

        # Processa risultati Embedding
        for rank, result in enumerate(embedding_results, 1):
            doc_id = id(result.get('text'))
            rrf_scores[doc_id] += self.config.weights.embedding / (k + rank)

        # Combina e ordina
        all_results = {}
        for results in [tfidf_results, bm25_results, embedding_results]:
            for result in results:
                doc_id = id(result.get('text'))
                if doc_id not in all_results:
                    all_results[doc_id] = result

        # Aggiungi RRF score e ordina
        scored_results = []
        for doc_id, result in all_results.items():
            result_copy = result.copy()
            result_copy['score'] = rrf_scores[doc_id]
            result_copy['retriever'] = 'hybrid_rrf'
            scored_results.append(result_copy)

        scored_results.sort(key=lambda x: x['score'], reverse=True)

        return scored_results[:top_k]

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
