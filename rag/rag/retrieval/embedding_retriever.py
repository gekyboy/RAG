"""
Embedding Retriever per recupero semantico basato su vettori.
"""

import numpy as np
from typing import List, Dict, Any, Optional

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig
from ..core.exceptions import RetrievalError
from .base import BaseRetriever

logger = get_logger(__name__)


class EmbeddingRetriever(BaseRetriever):
    """
    Retriever basato su embedding semantici.

    Usa Ollama per calcolare embedding e cosine similarity
    per recupero semantico.
    """

    def __init__(self, ollama_config: Optional[OllamaConfig] = None):
        """
        Inizializza embedding retriever.

        Args:
            ollama_config: Configurazione Ollama
        """
        self.client = OllamaClient(ollama_config)
        self.documents = []
        self.embeddings = []
        self._index_built = False

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Calcola e memorizza embedding per tutti i documenti."""
        self.documents = documents

        # Estrai testi
        texts = [doc.get('text', '') for doc in documents]

        # Calcola embedding
        logger.info(f"Calcolo embedding per {len(texts)} documenti...")
        self.embeddings = self.client.embed(texts, show_progress=True)

        # Converti in numpy array e normalizza
        self.embeddings = np.array(self.embeddings, dtype=np.float32)
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        self.embeddings = self.embeddings / np.where(norms == 0, 1, norms)

        self._index_built = True
        logger.info(f"Embedding index: {len(documents)} docs, dim={self.embeddings.shape[1]}")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Cerca documenti usando cosine similarity su embedding."""
        if not self._index_built:
            raise RetrievalError("Index not built")

        # Calcola embedding query
        query_embedding = self.client.embed([query])[0]
        query_embedding = np.array(query_embedding, dtype=np.float32)

        # Normalizza
        norm = np.linalg.norm(query_embedding)
        if norm > 0:
            query_embedding = query_embedding / norm

        # Calcola cosine similarity
        similarities = np.dot(self.embeddings, query_embedding)

        # Ottieni top-k indices
        top_indices = np.argsort(similarities)[::-1][:top_k]

        # Prepara risultati
        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score > 0:
                result = self.documents[idx].copy()
                result['score'] = score
                result['retriever'] = 'embedding'
                results.append(result)

        return results

    @property
    def num_documents(self) -> int:
        return len(self.documents)

    def clear(self) -> None:
        self.documents = []
        self.embeddings = []
        self._index_built = False
        logger.info("Embedding index cleared")
