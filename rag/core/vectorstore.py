#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Interfacce e classi base per i vector store.
Definisce un'API comune per tutti i backend di vector store supportati.
"""

import os
import time
import json
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Union, Tuple, Callable

import numpy as np

from rag.core.logger import get_component_logger
from rag.core.embedder import EmbeddingResult

logger = get_component_logger("vectorstore")

class VectorStore(ABC):
    """Interfaccia base per tutti i vector store."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Nome del vector store."""
        pass
    
    @abstractmethod
    def initialize(self, dimension: int, **kwargs) -> bool:
        """
        Inizializza il vector store.
        
        Args:
            dimension: Dimensione dei vettori
            **kwargs: Parametri aggiuntivi
            
        Returns:
            bool: True se l'inizializzazione è riuscita, False altrimenti
        """
        pass
    
    @abstractmethod
    def add(
        self, 
        embeddings: List[List[float]], 
        texts: List[str], 
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        Aggiunge vettori al vector store.
        
        Args:
            embeddings: Lista di vettori embedding
            texts: Lista di testi corrispondenti
            metadatas: Lista di metadati (opzionale)
            ids: Lista di ID (opzionale)
            
        Returns:
            List[str]: Lista di ID dei vettori aggiunti
        """
        pass
    
    @abstractmethod
    def search(
        self, 
        query_embedding: List[float], 
        k: int = 5, 
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Cerca i vettori più simili.
        
        Args:
            query_embedding: Vettore di query
            k: Numero di risultati da restituire
            filter: Filtro sui metadati
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        pass
    
    @abstractmethod
    def delete(self, ids: List[str]) -> bool:
        """
        Elimina vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da eliminare
            
        Returns:
            bool: True se l'eliminazione è riuscita, False altrimenti
        """
        pass
    
    @abstractmethod
    def get(self, ids: List[str]) -> List[Dict[str, Any]]:
        """
        Ottiene vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da ottenere
            
        Returns:
            List[Dict[str, Any]]: Lista di vettori
        """
        pass
    
    @abstractmethod
    def count(self) -> int:
        """
        Conta il numero di vettori nel vector store.
        
        Returns:
            int: Numero di vettori
        """
        pass
    
    @abstractmethod
    def get_size_mb(self) -> float:
        """
        Ottiene la dimensione del vector store in MB.
        
        Returns:
            float: Dimensione in MB
        """
        pass
    
    @abstractmethod
    def persist(self) -> bool:
        """
        Persiste il vector store su disco.
        
        Returns:
            bool: True se il salvataggio è riuscito, False altrimenti
        """
        pass
    
    @abstractmethod
    def load(self) -> bool:
        """
        Carica il vector store da disco.
        
        Returns:
            bool: True se il caricamento è riuscito, False altrimenti
        """
        pass
    
    @abstractmethod
    def clear(self) -> bool:
        """
        Cancella tutti i vettori dal vector store.
        
        Returns:
            bool: True se la cancellazione è riuscita, False altrimenti
        """
        pass
    
    def add_embedding_results(
        self, 
        results: List[EmbeddingResult], 
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        Aggiunge risultati di embedding al vector store.
        
        Args:
            results: Lista di risultati di embedding
            ids: Lista di ID (opzionale)
            
        Returns:
            List[str]: Lista di ID dei vettori aggiunti
        """
        embeddings = [result.embedding for result in results]
        texts = [result.text for result in results]
        metadatas = [result.metadata for result in results]
        
        return self.add(embeddings, texts, metadatas, ids)
    
    def search_by_text(
        self, 
        query_text: str, 
        embedder: Any, 
        k: int = 5, 
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Cerca i vettori più simili a un testo.
        
        Args:
            query_text: Testo di query
            embedder: Oggetto embedder per calcolare l'embedding del testo
            k: Numero di risultati da restituire
            filter: Filtro sui metadati
            
        Returns:
            List[Dict[str, Any]]: Lista di risultati
        """
        # Calcola l'embedding del testo
        result = embedder.embed_text(query_text)
        query_embedding = result.embedding
        
        # Esegue la ricerca
        return self.search(query_embedding, k, filter)


class VectorStoreFactory:
    """Factory per creare istanze di vector store."""
    
    @staticmethod
    def create(
        store_type: str, 
        config: Dict[str, Any]
    ) -> Optional[VectorStore]:
        """
        Crea un'istanza di vector store.
        
        Args:
            store_type: Tipo di vector store
            config: Configurazione
            
        Returns:
            Optional[VectorStore]: Istanza di vector store o None se il tipo non è supportato
        """
        if store_type.lower() == "chroma":
            from rag.vectorstores.chroma_store import ChromaVectorStore
            return ChromaVectorStore(config)
        elif store_type.lower() == "faiss":
            from rag.vectorstores.faiss_store import FaissVectorStore
            return FaissVectorStore(config)
        elif store_type.lower() == "qdrant":
            from rag.vectorstores.qdrant_store import QdrantVectorStore
            return QdrantVectorStore(config)
        else:
            logger.error(f"Tipo di vector store non supportato: {store_type}")
            return None


def flatten_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Appiattisce un dizionario di metadati.
    Utile per vector store che non supportano dizionari annidati.
    
    Args:
        metadata: Dizionario di metadati
        
    Returns:
        Dict[str, Any]: Dizionario appiattito
    """
    result = {}
    
    def _flatten(d, prefix=""):
        for key, value in d.items():
            new_key = f"{prefix}{key}" if prefix else key
            
            if isinstance(value, dict):
                _flatten(value, f"{new_key}_")
            elif value is None:
                # Salta i valori None
                pass
            elif isinstance(value, (str, int, float, bool)):
                result[new_key] = value
            else:
                # Converti altri tipi in stringhe
                try:
                    result[new_key] = str(value)
                except:
                    # Se la conversione fallisce, salta il valore
                    pass
    
    if metadata:
        _flatten(metadata)
    
    return result


def normalize_vector(vector: List[float]) -> List[float]:
    """
    Normalizza un vettore (norma L2).
    
    Args:
        vector: Vettore da normalizzare
        
    Returns:
        List[float]: Vettore normalizzato
    """
    norm = np.linalg.norm(vector)
    if norm > 0:
        return (np.array(vector) / norm).tolist()
    return vector


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """
    Calcola la similarità del coseno tra due vettori.
    
    Args:
        a: Primo vettore
        b: Secondo vettore
        
    Returns:
        float: Similarità del coseno
    """
    if len(a) != len(b):
        raise ValueError(f"I vettori devono avere la stessa dimensione: {len(a)} != {len(b)}")
    
    dot_product = np.dot(a, b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    
    if norm_a == 0 or norm_b == 0:
        return 0.0
    
    return dot_product / (norm_a * norm_b)


def euclidean_distance(a: List[float], b: List[float]) -> float:
    """
    Calcola la distanza euclidea tra due vettori.
    
    Args:
        a: Primo vettore
        b: Secondo vettore
        
    Returns:
        float: Distanza euclidea
    """
    if len(a) != len(b):
        raise ValueError(f"I vettori devono avere la stessa dimensione: {len(a)} != {len(b)}")
    
    return np.linalg.norm(np.array(a) - np.array(b))


def dot_product(a: List[float], b: List[float]) -> float:
    """
    Calcola il prodotto scalare tra due vettori.
    
    Args:
        a: Primo vettore
        b: Secondo vettore
        
    Returns:
        float: Prodotto scalare
    """
    if len(a) != len(b):
        raise ValueError(f"I vettori devono avere la stessa dimensione: {len(a)} != {len(b)}")
    
    return np.dot(a, b)
