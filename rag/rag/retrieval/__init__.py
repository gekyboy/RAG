"""
Retrieval module - Strategie di recupero documenti.

Fornisce retrievers per TF-IDF, BM25, embedding semantici e fusion ibrida.
"""

from .base import BaseRetriever
from .tfidf_retriever import TFIDFRetriever
from .bm25_retriever import BM25Retriever
from .embedding_retriever import EmbeddingRetriever
from .hybrid_retriever import HybridRetriever

__all__ = [
    "BaseRetriever",
    "TFIDFRetriever",
    "BM25Retriever",
    "EmbeddingRetriever",
    "HybridRetriever",
]
