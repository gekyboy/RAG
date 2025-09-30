#!/usr/bin/env python3
"""
Classi per i backend vettoriali ottimizzati.
"""

import os
import sys
import json
import time
import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional

# Configurazione logging
logger = logging.getLogger(__name__)

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import SearchParams
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    logger.warning("Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB non disponibile. Installa: `pip install chromadb`.")

class VectorStore:
    """Classe base per tutti i backend vettoriali."""
    def __init__(self, name: str):
        self.name = name
        self._is_initialized = False
    
    def initialize(self) -> None:
        """Inizializza la connessione al database."""
        raise NotImplementedError
    
    def close(self) -> None:
        """Chiude la connessione al database."""
        pass
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue una ricerca vettoriale.
        
        Args:
            query_vector: Vettore di query
            top_k: Numero di risultati da restituire
        
        Returns:
            Tuple con tempo di esecuzione in secondi e lista di risultati
        """
        raise NotImplementedError

class ChromaStore(VectorStore):
    """Wrapper per ChromaDB."""
    def __init__(self, persist_dir: str, collection_name: str):
        super().__init__("chroma")
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.client = None
        self.collection = None
    
    def initialize(self) -> None:
        logger.info(f"Inizializzazione ChromaDB in {self.persist_dir}")
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        try:
            self.collection = self.client.get_collection(name=self.collection_name)
            logger.info(f"Collection ChromaDB '{self.collection_name}' caricata.")
        except Exception as e:
            logger.error(f"Errore nel caricamento della collection ChromaDB '{self.collection_name}': {e}")
            raise
    
    def close(self) -> None:
        logger.info("Chiusura connessione ChromaDB")
        self.client = None
        self.collection = None
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        if not self._is_initialized:
            self.initialize()
            self._is_initialized = True
        
        start_time = time.perf_counter()
        results = self.collection.query(
            query_embeddings=query_vector.tolist(),
            n_results=top_k,
            include=['documents', 'metadatas', 'distances']
        )
        end_time = time.perf_counter()
        elapsed_time = end_time - start_time
        
        hits = []
        if results and results['documents']:
            for i in range(len(results['documents'][0])):
                hit = {
                    "text": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "score": results['distances'][0][i]
                }
                hits.append(hit)
        
        return elapsed_time, hits

class FaissStore(VectorStore):
    """Wrapper per FAISS."""
    def __init__(self, index_path: str, metadata_path: str, index_type: str = "hnsw"):
        super().__init__(f"faiss_{index_type}")
        self.index_path = index_path
        self.metadata_path = metadata_path
        self.index = None
        self.doc_map = []
    
    def initialize(self) -> None:
        logger.info(f"Caricamento indice FAISS da {self.index_path}")
        try:
            self.index = faiss.read_index(self.index_path)
            
            # Carica metadati
            with open(self.metadata_path, 'r', encoding='utf-8') as f:
                metadata_store = json.load(f)
            
            # Gestisci entrambi i formati di metadati
            if isinstance(metadata_store, list):
                # Formato lista di documenti
                self.doc_map = metadata_store
            elif isinstance(metadata_store, dict):
                # Formato dizionario con chiavi separate
                self.doc_map = []
                for i, doc_id in enumerate(metadata_store.get("ids", [])):
                    self.doc_map.append({
                        "id": doc_id,
                        "text": metadata_store.get("texts", [])[i] if i < len(metadata_store.get("texts", [])) else "",
                        "metadata": metadata_store.get("metadatas", [])[i] if i < len(metadata_store.get("metadatas", [])) else {}
                    })
            
            logger.info(f"Indice FAISS caricato con {len(self.doc_map)} documenti.")
        except Exception as e:
            logger.error(f"Errore nel caricamento dell'indice FAISS: {e}")
            raise
    
    def close(self) -> None:
        logger.info("Chiusura indice FAISS")
        self.index = None
        self.doc_map = []
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        if not self._is_initialized:
            self.initialize()
            self._is_initialized = True
        
        # Ensure query vector is float32 and 2D
        query_vector = query_vector.astype(np.float32).reshape(1, -1)
        
        start_time = time.perf_counter()
        distances, indices = self.index.search(query_vector, top_k)
        end_time = time.perf_counter()
        elapsed_time = end_time - start_time
        
        hits = []
        for i, idx in enumerate(indices[0]):
            if idx == -1:  # Invalid index
                continue
            doc = self.doc_map[idx]
            hit = {
                "text": doc["text"],
                "metadata": doc["metadata"],
                "score": float(distances[0][i])
            }
            hits.append(hit)
        
        return elapsed_time, hits

class QdrantStore(VectorStore):
    """Wrapper per Qdrant."""
    def __init__(self, host: str, port: int, collection_name: str):
        super().__init__("qdrant")
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self.client = None
    
    def initialize(self) -> None:
        logger.info(f"Inizializzazione connessione Qdrant a {self.host}:{self.port}")
        try:
            self.client = QdrantClient(host=self.host, port=self.port)
            
            # Verifica esistenza collection
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            if self.collection_name not in collection_names:
                raise ValueError(f"Collection Qdrant '{self.collection_name}' non trovata.")
            
            logger.info(f"Collection Qdrant '{self.collection_name}' caricata.")
        except Exception as e:
            logger.error(f"Errore nell'inizializzazione di Qdrant: {e}")
            raise
    
    def close(self) -> None:
        logger.info("Chiusura connessione Qdrant")
        self.client = None
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        if not self._is_initialized:
            self.initialize()
            self._is_initialized = True
        
        # Ensure query vector is float32
        query_vector = query_vector.astype(np.float32).tolist()
        
        start_time = time.perf_counter()
        search_results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=top_k,
            search_params=SearchParams(hnsw_ef=64)  # Parametro efSearch ottimizzato
        )
        end_time = time.perf_counter()
        elapsed_time = end_time - start_time
        
        hits = []
        for hit in search_results:
            payload = hit.payload
            if payload:
                hits.append({
                    "text": payload.get("text"),
                    "metadata": {
                        "doc_id": payload.get("doc_id"),
                        "source": payload.get("source"),
                        "title": payload.get("title"),
                        "page": payload.get("page"),
                        "section": payload.get("section"),
                        "pdf_file": payload.get("pdf_file", payload.get("source"))
                    },
                    "score": hit.score
                })
        
        return elapsed_time, hits
