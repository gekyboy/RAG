"""
BM25 Retriever per recupero documenti con algoritmo BM25.
"""

import re
import math
from collections import Counter
from typing import List, Dict, Any, Optional

from ..core.logger import get_logger
from ..core.exceptions import RetrievalError
from .base import BaseRetriever

logger = get_logger(__name__)


class BM25Retriever(BaseRetriever):
    """
    Retriever basato su BM25 (Best Match 25).

    Algoritmo probabilistico per ranking documenti, più robusto di TF-IDF
    per gestire lunghezze variabili dei documenti.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        """
        Inizializza BM25 retriever.

        Args:
            k1: Parametro saturazione term frequency (default 1.5)
            b: Parametro normalizzazione lunghezza (default 0.75)
        """
        self.k1 = k1
        self.b = b
        self.documents = []
        self.doc_freqs = Counter()
        self.term_freqs = []
        self.doc_lens = []
        self.avgdl = 0
        self.idf = {}
        self._index_built = False

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Tokenizza testo."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        return [token.strip() for token in text.split() if token.strip()]

    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """Costruisce indice BM25."""
        self.documents = documents
        self.term_freqs = []
        self.doc_lens = []

        # Calcola term frequencies e lunghezze
        for doc in documents:
            text = doc.get('text', '')
            tokens = self._tokenize(text)
            term_freq = Counter(tokens)
            self.term_freqs.append(term_freq)
            self.doc_lens.append(len(tokens))
            self.doc_freqs.update(term_freq.keys())

        # Calcola lunghezza media
        self.avgdl = sum(self.doc_lens) / len(documents) if documents else 0

        # Calcola IDF
        num_docs = len(documents)
        self.idf = {
            term: math.log((num_docs - freq + 0.5) / (freq + 0.5) + 1)
            for term, freq in self.doc_freqs.items()
        }

        self._index_built = True
        logger.info(f"BM25 index: {num_docs} docs, avgdl={self.avgdl:.1f}")

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Cerca documenti usando BM25 scoring."""
        if not self._index_built:
            raise RetrievalError("Index not built")

        query_tokens = self._tokenize(query)
        query_freq = Counter(query_tokens)

        # Calcola BM25 scores
        scores = []
        for idx, term_freq in enumerate(self.term_freqs):
            score = 0.0
            doc_len = self.doc_lens[idx]

            for term, q_freq in query_freq.items():
                if term not in term_freq:
                    continue

                tf = term_freq[term]
                idf = self.idf.get(term, 0)

                # BM25 formula
                numerator = tf * (self.k1 + 1)
                denominator = tf + self.k1 * (
                    1 - self.b + self.b * (doc_len / self.avgdl)
                )
                score += idf * (numerator / denominator)

            scores.append((idx, score))

        # Ordina e ritorna top-k
        scores.sort(key=lambda x: x[1], reverse=True)

        results = []
        for idx, score in scores[:top_k]:
            if score > 0:
                result = self.documents[idx].copy()
                result['score'] = float(score)
                result['retriever'] = 'bm25'
                results.append(result)

        return results

    @property
    def num_documents(self) -> int:
        return len(self.documents)

    def clear(self) -> None:
        self.documents = []
        self.doc_freqs = Counter()
        self.term_freqs = []
        self.doc_lens = []
        self.avgdl = 0
        self.idf = {}
        self._index_built = False
