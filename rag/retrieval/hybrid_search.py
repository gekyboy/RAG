#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la ricerca ibrida che combina ricerca densa (embedding) e sparse (BM25/TF-IDF).
"""

import os
import re
import json
import numpy as np
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Set, Callable
from dataclasses import dataclass, field
from collections import Counter

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from rag.core.logger import get_component_logger
from rag.core.embedder import Embedder

logger = get_component_logger("retrieval.hybrid_search")

@dataclass
class SearchResult:
    """Rappresentazione di un risultato di ricerca."""
    id: str
    text: str
    metadata: Dict[str, Any]
    score: float
    source: str  # 'dense', 'sparse', 'hybrid'
    dense_score: Optional[float] = None
    sparse_score: Optional[float] = None


class SparseSearcher:
    """
    Classe base per la ricerca sparse.
    """
    
    def __init__(self):
        """Inizializza il searcher sparse."""
        pass
    
    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents: Lista di documenti
        """
        raise NotImplementedError("Metodo non implementato")
    
    def search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca documenti rilevanti.
        
        Args:
            query: Query di ricerca
            k: Numero di risultati da restituire
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        raise NotImplementedError("Metodo non implementato")


class BM25Searcher(SparseSearcher):
    """
    Searcher sparse basato su BM25.
    """
    
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        """
        Inizializza il searcher BM25.
        
        Args:
            k1: Parametro k1 di BM25
            b: Parametro b di BM25
        """
        super().__init__()
        
        self.k1 = k1
        self.b = b
        
        self.documents = []
        self.corpus = []
        self.tokenized_corpus = []
        self.bm25 = None
        
        logger.info(f"BM25Searcher inizializzato: k1={k1}, b={b}")
    
    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents: Lista di documenti
        """
        self.documents = documents
        self.corpus = [doc.get("text", "") for doc in documents]
        
        # Tokenizza il corpus
        self.tokenized_corpus = [self._tokenize(text) for text in self.corpus]
        
        # Crea l'indice BM25
        self.bm25 = BM25Okapi(self.tokenized_corpus, k1=self.k1, b=self.b)
        
        logger.info(f"Aggiunti {len(documents)} documenti all'indice BM25")
    
    def search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca documenti rilevanti.
        
        Args:
            query: Query di ricerca
            k: Numero di risultati da restituire
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        if not self.bm25:
            logger.warning("Indice BM25 non inizializzato")
            return []
        
        # Tokenizza la query
        tokenized_query = self._tokenize(query)
        
        # Calcola i punteggi
        scores = self.bm25.get_scores(tokenized_query)
        
        # Ordina i risultati
        top_n = np.argsort(scores)[::-1][:k]
        
        # Crea i risultati
        results = []
        
        for i in top_n:
            if scores[i] > 0:
                results.append({
                    "id": self.documents[i].get("id", str(i)),
                    "text": self.documents[i].get("text", ""),
                    "metadata": self.documents[i].get("metadata", {}),
                    "score": float(scores[i]),
                    "source": "sparse"
                })
        
        logger.info(f"Trovati {len(results)} risultati con BM25")
        return results
    
    def _tokenize(self, text: str) -> List[str]:
        """
        Tokenizza un testo.
        
        Args:
            text: Testo da tokenizzare
            
        Returns:
            List[str]: Lista di token
        """
        # Converti in minuscolo
        text = text.lower()
        
        # Rimuovi la punteggiatura
        text = re.sub(r'[^\w\s]', ' ', text)
        
        # Dividi in token
        tokens = text.split()
        
        # Rimuovi le stop words italiane
        stop_words = [
            "a", "al", "alla", "allo", "ai", "agli", "alle", "con", "col", "coi", "da", "dal", "dallo", "dalla",
            "dai", "dagli", "dalle", "di", "del", "dello", "della", "dei", "degli", "delle", "in", "nel", "nello",
            "nella", "nei", "negli", "nelle", "su", "sul", "sullo", "sulla", "sui", "sugli", "sulle", "per", "tra",
            "fra", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "che", "chi", "cui", "non", "come", "dove",
            "quando", "perché", "quanto", "quale", "quali", "se", "ed", "e", "ma", "né", "o", "oppure", "anche", "è"
        ]
        
        tokens = [token for token in tokens if token not in stop_words]
        
        return tokens


class TfidfSearcher(SparseSearcher):
    """
    Searcher sparse basato su TF-IDF.
    """
    
    def __init__(self, ngram_range: Tuple[int, int] = (1, 2)):
        """
        Inizializza il searcher TF-IDF.
        
        Args:
            ngram_range: Range di n-grammi
        """
        super().__init__()
        
        self.ngram_range = ngram_range
        
        self.documents = []
        self.corpus = []
        self.vectorizer = None
        self.tfidf_matrix = None
        
        logger.info(f"TfidfSearcher inizializzato: ngram_range={ngram_range}")
    
    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents: Lista di documenti
        """
        self.documents = documents
        self.corpus = [doc.get("text", "") for doc in documents]
        
        # Lista di stop words italiane
        stop_words = [
            "a", "al", "alla", "allo", "ai", "agli", "alle", "con", "col", "coi", "da", "dal", "dallo", "dalla",
            "dai", "dagli", "dalle", "di", "del", "dello", "della", "dei", "degli", "delle", "in", "nel", "nello",
            "nella", "nei", "negli", "nelle", "su", "sul", "sullo", "sulla", "sui", "sugli", "sulle", "per", "tra",
            "fra", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "che", "chi", "cui", "non", "come", "dove",
            "quando", "perché", "quanto", "quale", "quali", "se", "ed", "e", "ma", "né", "o", "oppure", "anche", "è"
        ]
        
        # Crea il vettorizzatore TF-IDF
        self.vectorizer = TfidfVectorizer(
            ngram_range=self.ngram_range,
            stop_words=stop_words
        )
        
        # Calcola la matrice TF-IDF
        self.tfidf_matrix = self.vectorizer.fit_transform(self.corpus)
        
        logger.info(f"Aggiunti {len(documents)} documenti all'indice TF-IDF")
    
    def search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Cerca documenti rilevanti.
        
        Args:
            query: Query di ricerca
            k: Numero di risultati da restituire
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        if not self.vectorizer or not self.tfidf_matrix:
            logger.warning("Indice TF-IDF non inizializzato")
            return []
        
        # Vettorizza la query
        query_vector = self.vectorizer.transform([query])
        
        # Calcola la similarità
        similarity = (self.tfidf_matrix @ query_vector.T).toarray().flatten()
        
        # Ordina i risultati
        top_n = np.argsort(similarity)[::-1][:k]
        
        # Crea i risultati
        results = []
        
        for i in top_n:
            if similarity[i] > 0:
                results.append({
                    "id": self.documents[i].get("id", str(i)),
                    "text": self.documents[i].get("text", ""),
                    "metadata": self.documents[i].get("metadata", {}),
                    "score": float(similarity[i]),
                    "source": "sparse"
                })
        
        logger.info(f"Trovati {len(results)} risultati con TF-IDF")
        return results


class HybridSearcher:
    """
    Searcher ibrido che combina ricerca densa e sparse.
    """
    
    def __init__(
        self, 
        embedder: Embedder,
        vector_store: Any,
        sparse_searcher: Optional[SparseSearcher] = None,
        sparse_algorithm: str = "bm25",
        alpha: float = 0.7,
        sparse_enabled: bool = True
    ):
        """
        Inizializza il searcher ibrido.
        
        Args:
            embedder: Embedder per la ricerca densa
            vector_store: Vector store per la ricerca densa
            sparse_searcher: Searcher sparse
            sparse_algorithm: Algoritmo sparse ('bm25' o 'tfidf')
            alpha: Peso della ricerca densa (1 - alpha = peso della ricerca sparse)
            sparse_enabled: Se True, abilita la ricerca sparse
        """
        self.embedder = embedder
        self.vector_store = vector_store
        self.sparse_searcher = sparse_searcher
        self.sparse_algorithm = sparse_algorithm
        self.alpha = alpha
        self.sparse_enabled = sparse_enabled
        
        # Se non è fornito un searcher sparse, creane uno
        if self.sparse_enabled and not self.sparse_searcher:
            if self.sparse_algorithm == "bm25":
                self.sparse_searcher = BM25Searcher()
            elif self.sparse_algorithm == "tfidf":
                self.sparse_searcher = TfidfSearcher()
            else:
                logger.warning(f"Algoritmo sparse non riconosciuto: {sparse_algorithm}. Utilizzo BM25.")
                self.sparse_searcher = BM25Searcher()
        
        logger.info(f"HybridSearcher inizializzato: alpha={alpha}, sparse_enabled={sparse_enabled}, sparse_algorithm={sparse_algorithm}")
    
    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiunge documenti all'indice.
        
        Args:
            documents: Lista di documenti
        """
        # Aggiungi i documenti al searcher sparse
        if self.sparse_enabled and self.sparse_searcher:
            self.sparse_searcher.add_documents(documents)
    
    def search(
        self, 
        query: str, 
        k_dense: int = 10, 
        k_sparse: int = 5, 
        k_hybrid: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        Cerca documenti rilevanti.
        
        Args:
            query: Query di ricerca
            k_dense: Numero di risultati dalla ricerca densa
            k_sparse: Numero di risultati dalla ricerca sparse
            k_hybrid: Numero di risultati finali
            filter: Filtro sui metadati
            
        Returns:
            List[SearchResult]: Lista di risultati
        """
        # Risultati dalla ricerca densa
        dense_results = self._dense_search(query, k_dense, filter)
        
        # Se la ricerca sparse non è abilitata, restituisci i risultati densi
        if not self.sparse_enabled or not self.sparse_searcher:
            return [
                SearchResult(
                    id=result["id"],
                    text=result["text"],
                    metadata=result["metadata"],
                    score=result["score"],
                    source="dense",
                    dense_score=result["score"]
                )
                for result in dense_results[:k_hybrid]
            ]
        
        # Risultati dalla ricerca sparse
        sparse_results = self._sparse_search(query, k_sparse)
        
        # Combina i risultati
        hybrid_results = self._combine_results(dense_results, sparse_results, k_hybrid)
        
        logger.info(f"Trovati {len(hybrid_results)} risultati ibridi")
        return hybrid_results
    
    def _dense_search(
        self, 
        query: str, 
        k: int = 10, 
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Esegue la ricerca densa.
        
        Args:
            query: Query di ricerca
            k: Numero di risultati da restituire
            filter: Filtro sui metadati
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        try:
            # Calcola l'embedding della query
            query_result = self.embedder.embed_text(query)
            query_embedding = query_result.embedding
            
            # Esegui la ricerca nel vector store
            results = self.vector_store.search(query_embedding, k, filter)
            
            logger.info(f"Trovati {len(results)} risultati con ricerca densa")
            return results
        
        except Exception as e:
            logger.error(f"Errore nella ricerca densa: {e}")
            return []
    
    def _sparse_search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Esegue la ricerca sparse.
        
        Args:
            query: Query di ricerca
            k: Numero di risultati da restituire
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        try:
            if not self.sparse_searcher:
                return []
            
            # Esegui la ricerca sparse
            results = self.sparse_searcher.search(query, k)
            
            logger.info(f"Trovati {len(results)} risultati con ricerca sparse")
            return results
        
        except Exception as e:
            logger.error(f"Errore nella ricerca sparse: {e}")
            return []
    
    def _combine_results(
        self, 
        dense_results: List[Dict[str, Any]], 
        sparse_results: List[Dict[str, Any]], 
        k: int = 5
    ) -> List[SearchResult]:
        """
        Combina i risultati delle ricerche densa e sparse.
        
        Args:
            dense_results: Risultati della ricerca densa
            sparse_results: Risultati della ricerca sparse
            k: Numero di risultati da restituire
            
        Returns:
            List[SearchResult]: Lista di risultati combinati
        """
        # Crea un dizionario per tenere traccia dei punteggi
        scores = {}
        
        # Aggiungi i punteggi densi
        for result in dense_results:
            doc_id = result["id"]
            
            if doc_id not in scores:
                scores[doc_id] = {
                    "text": result["text"],
                    "metadata": result["metadata"],
                    "dense_score": result["score"],
                    "sparse_score": 0.0,
                    "hybrid_score": self.alpha * result["score"]
                }
        
        # Aggiungi i punteggi sparse
        for result in sparse_results:
            doc_id = result["id"]
            
            if doc_id in scores:
                # Documento già presente, aggiorna il punteggio
                scores[doc_id]["sparse_score"] = result["score"]
                scores[doc_id]["hybrid_score"] += (1 - self.alpha) * result["score"]
            else:
                # Nuovo documento
                scores[doc_id] = {
                    "text": result["text"],
                    "metadata": result["metadata"],
                    "dense_score": 0.0,
                    "sparse_score": result["score"],
                    "hybrid_score": (1 - self.alpha) * result["score"]
                }
        
        # Ordina i risultati per punteggio ibrido
        sorted_results = sorted(
            [(doc_id, data) for doc_id, data in scores.items()],
            key=lambda x: x[1]["hybrid_score"],
            reverse=True
        )
        
        # Crea i risultati
        results = []
        
        for doc_id, data in sorted_results[:k]:
            results.append(
                SearchResult(
                    id=doc_id,
                    text=data["text"],
                    metadata=data["metadata"],
                    score=data["hybrid_score"],
                    source="hybrid",
                    dense_score=data["dense_score"],
                    sparse_score=data["sparse_score"]
                )
            )
        
        return results


def create_hybrid_searcher(
    embedder: Embedder,
    vector_store: Any,
    documents: List[Dict[str, Any]],
    sparse_algorithm: str = "bm25",
    alpha: float = 0.7,
    sparse_enabled: bool = True
) -> HybridSearcher:
    """
    Crea un searcher ibrido.
    
    Args:
        embedder: Embedder per la ricerca densa
        vector_store: Vector store per la ricerca densa
        documents: Lista di documenti per la ricerca sparse
        sparse_algorithm: Algoritmo sparse ('bm25' o 'tfidf')
        alpha: Peso della ricerca densa (1 - alpha = peso della ricerca sparse)
        sparse_enabled: Se True, abilita la ricerca sparse
        
    Returns:
        HybridSearcher: Searcher ibrido
    """
    # Crea il searcher sparse
    if sparse_algorithm == "bm25":
        sparse_searcher = BM25Searcher()
    elif sparse_algorithm == "tfidf":
        sparse_searcher = TfidfSearcher()
    else:
        logger.warning(f"Algoritmo sparse non riconosciuto: {sparse_algorithm}. Utilizzo BM25.")
        sparse_searcher = BM25Searcher()
    
    # Crea il searcher ibrido
    searcher = HybridSearcher(
        embedder=embedder,
        vector_store=vector_store,
        sparse_searcher=sparse_searcher,
        sparse_algorithm=sparse_algorithm,
        alpha=alpha,
        sparse_enabled=sparse_enabled
    )
    
    # Aggiungi i documenti
    if sparse_enabled:
        searcher.add_documents(documents)
    
    return searcher


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    from rag.core.embedder import Embedder
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Esempio di documenti
    documents = [
        {
            "id": "1",
            "text": "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx.",
            "metadata": {"source": "IL-08_21", "page": 1}
        },
        {
            "id": "2",
            "text": "La temperatura ambiente deve essere compresa tra 10°C e 40°C per il controllo con liquidi penetranti.",
            "metadata": {"source": "IL-08_22", "page": 1}
        },
        {
            "id": "3",
            "text": "I provini di saldatura devono essere conservati nel laboratorio di analisi per almeno 1 mese.",
            "metadata": {"source": "IL-08_12", "page": 1}
        },
        {
            "id": "4",
            "text": "Il codice parlante dei particolari a disegno è composto da SS, Ns, Np e AA.",
            "metadata": {"source": "IL-08_01", "page": 1}
        },
        {
            "id": "5",
            "text": "I prodotti non conformi rilevati in processo devono essere trasferiti nel magazzino WIP.",
            "metadata": {"source": "IL-08_10", "page": 1}
        }
    ]
    
    # Crea un embedder fittizio per l'esempio
    class MockEmbedder:
        def embed_text(self, text):
            # Simula il calcolo dell'embedding
            class EmbeddingResult:
                def __init__(self, text):
                    self.text = text
                    self.embedding = [0.1] * 4  # Embedding di dimensione 4
            
            return EmbeddingResult(text)
    
    # Crea un vector store fittizio per l'esempio
    class MockVectorStore:
        def search(self, query_embedding, k=5, filter=None):
            # Simula la ricerca
            results = [
                {
                    "id": "1",
                    "text": "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx.",
                    "metadata": {"source": "IL-08_21", "page": 1},
                    "score": 0.9
                },
                {
                    "id": "3",
                    "text": "I provini di saldatura devono essere conservati nel laboratorio di analisi per almeno 1 mese.",
                    "metadata": {"source": "IL-08_12", "page": 1},
                    "score": 0.7
                }
            ]
            
            return results
    
    # Crea il searcher ibrido
    searcher = create_hybrid_searcher(
        embedder=MockEmbedder(),
        vector_store=MockVectorStore(),
        documents=documents,
        sparse_algorithm="bm25",
        alpha=0.7,
        sparse_enabled=True
    )
    
    # Esegui una ricerca
    results = searcher.search(
        query="Qual è il limite di luminosità per il controllo visivo?",
        k_dense=5,
        k_sparse=3,
        k_hybrid=5
    )
    
    # Stampa i risultati
    print("Risultati della ricerca ibrida:")
    for i, result in enumerate(results):
        print(f"{i+1}. {result.text}")
        print(f"   Score: {result.score:.4f} (dense: {result.dense_score:.4f}, sparse: {result.sparse_score:.4f})")
        print(f"   Fonte: {result.metadata.get('source')}, Pagina: {result.metadata.get('page')}")
        print()
