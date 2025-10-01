"""
TF-IDF Retriever per recupero documenti basato su term frequency.
"""

import re
import math
import numpy as np
from collections import Counter
from typing import List, Dict, Any, Optional

from ..core.logger import get_logger
from ..core.exceptions import RetrievalError
from .base import BaseRetriever

logger = get_logger(__name__)


class TFIDFRetriever(BaseRetriever):
    """
    Retriever basato su TF-IDF (Term Frequency-Inverse Document Frequency).

    Calcola similarità coseno tra query e documenti usando vettori TF-IDF.
    """

    def __init__(self):
        """Inizializza TF-IDF retriever."""
        self.documents = []
        self.doc_freqs = Counter()
        self.term_freqs = []
        self.idf = {}
        self.doc_norms = []
        self._index_built = False

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Tokenizza testo in parole."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        return [token.strip() for token in text.split() if token.strip()]

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Aggiunge documenti e costruisce indice TF-IDF."""
        self.documents = documents
        self.term_freqs = []

        # Calcola term frequencies
        for doc in documents:
            text = doc.get('text', '')
            tokens = self._tokenize(text)
            term_freq = Counter(tokens)
            self.term_freqs.append(term_freq)
            self.doc_freqs.update(term_freq.keys())

        # Calcola IDF
        num_docs = len(documents)
        self.idf = {
            term: math.log((num_docs + 1) / (freq + 1)) + 1
            for term, freq in self.doc_freqs.items()
        }

        # Calcola norme documenti
        self.doc_norms = []
        for term_freq in self.term_freqs:
            norm = math.sqrt(sum(
                (freq * self.idf.get(term, 0)) ** 2
                for term, freq in term_freq.items()
            ))
            self.doc_norms.append(norm if norm > 0 else 1.0)

        self._index_built = True
        logger.info(f"TF-IDF index: {num_docs} docs, {len(self.idf)} terms")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Cerca documenti usando TF-IDF cosine similarity."""
        if not self._index_built:
            raise RetrievalError("Index not built. Call add_documents first.")

        # Tokenizza query
        query_tokens = self._tokenize(query)
        query_freq = Counter(query_tokens)

        # Calcola TF-IDF query
        query_tfidf = {}
        for term, freq in query_freq.items():
            if term in self.idf:
                query_tfidf[term] = freq * self.idf[term]

        # Calcola norma query
        query_norm = math.sqrt(sum(v ** 2 for v in query_tfidf.values()))
        if query_norm == 0:
            return []

        # Calcola scores
        scores = []
        for idx, term_freq in enumerate(self.term_freqs):
            # Cosine similarity
            dot_product = sum(
                query_tfidf.get(term, 0) * freq * self.idf.get(term, 0)
                for term, freq in term_freq.items()
            )
            score = dot_product / (query_norm * self.doc_norms[idx])
            scores.append((idx, score))

        # Ordina per score
        scores.sort(key=lambda x: x[1], reverse=True)

        # Prepara risultati
        results = []
        for idx, score in scores[:top_k]:
            if score > 0:
                result = self.documents[idx].copy()
                result['score'] = float(score)
                result['retriever'] = 'tfidf'
                results.append(result)

        return results

    @property
    def num_documents(self) -> int:
        """Numero documenti nell'indice."""
        return len(self.documents)

    def clear(self) -> None:
        """Svuota indice."""
        self.documents = []
        self.doc_freqs = Counter()
        self.term_freqs = []
        self.idf = {}
        self.doc_norms = []
        self._index_built = False
