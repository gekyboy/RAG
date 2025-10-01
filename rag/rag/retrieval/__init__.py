"""
Retrieval module - Strategie di recupero documenti.

Fornisce retrievers per TF-IDF, BM25, embedding semantici e fusion ibrida,
oltre a funzionalità avanzate come query expansion, HyDE, compression e adaptive retrieval.

Basic Retrievers:
- TFIDFRetriever: TF-IDF con cosine similarity
- BM25Retriever: BM25 Okapi ranking
- EmbeddingRetriever: Embedding semantici via Ollama
- HybridRetriever: Fusion RRF di TF-IDF + BM25 + Embedding

Advanced Components:
- QueryExpander: LLM-based query expansion
- MultiQueryRetriever: Multi-query retrieval con fusion
- HyDERetriever: Hypothetical Document Embeddings
- ContextualCompressor: Reranking e snippet extraction
- AdaptiveRetriever: Dynamic parameter adjustment

Example:
    >>> # Basic hybrid retrieval
    >>> from rag.retrieval import HybridRetriever
    >>> retriever = HybridRetriever()
    >>> results = retriever.search("query", top_k=5)

    >>> # Advanced hybrid with all features
    >>> retriever = HybridRetriever(
    ...     enable_query_expansion=True,
    ...     enable_hyde=True,
    ...     enable_compression=True,
    ...     enable_adaptive=True
    ... )
"""

from .base import BaseRetriever
from .tfidf_retriever import TFIDFRetriever
from .bm25_retriever import BM25Retriever
from .embedding_retriever import EmbeddingRetriever
from .hybrid_retriever import HybridRetriever

# Advanced retrieval components
from .query_expander import QueryExpander
from .multi_query_retriever import MultiQueryRetriever
from .hyde_retriever import HyDERetriever
from .compressor import ContextualCompressor
from .adaptive_retriever import AdaptiveRetriever

__all__ = [
    # Base
    "BaseRetriever",
    # Basic retrievers
    "TFIDFRetriever",
    "BM25Retriever",
    "EmbeddingRetriever",
    "HybridRetriever",
    # Advanced components
    "QueryExpander",
    "MultiQueryRetriever",
    "HyDERetriever",
    "ContextualCompressor",
    "AdaptiveRetriever",
]
