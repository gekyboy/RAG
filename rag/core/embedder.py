#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il calcolo degli embedding utilizzando diversi modelli.
Supporta caching e batch processing per ottimizzare le performance.
"""

import os
import json
import hashlib
import numpy as np
import requests
import time
import logging
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass
import concurrent.futures
from tqdm import tqdm

from rag.core.logger import get_component_logger

logger = get_component_logger("embedder")

@dataclass
class EmbeddingResult:
    """Risultato del calcolo di embedding."""
    embedding: List[float]
    text: str
    model: str
    metadata: Optional[Dict[str, Any]] = None


class Embedder:
    """
    Classe per il calcolo degli embedding utilizzando diversi modelli.
    Supporta caching e batch processing per ottimizzare le performance.
    """
    
    def __init__(self, embedding_cfg: Dict[str, Any], ollama_cfg: Dict[str, Any]):
        """
        Inizializza l'embedder.
        
        Args:
            embedding_cfg: Configurazione per l'embedding
            ollama_cfg: Configurazione per Ollama
        """
        self.model = embedding_cfg.get("model", "bge-m3:latest")
        self.dimension = embedding_cfg.get("dimension", 1024)
        self.normalize = embedding_cfg.get("normalize", True)
        self.batch_size = embedding_cfg.get("batch_size", 32)
        
        # Configurazione cache
        self.cache_dir = embedding_cfg.get("cache_dir", "data/embeddings")
        self.cache_enabled = embedding_cfg.get("cache_enabled", True)
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Configurazione Ollama
        self.ollama_host = ollama_cfg.get("host", "http://localhost")
        self.ollama_port = ollama_cfg.get("port", 11434)
        self.ollama_timeout = ollama_cfg.get("timeout", 60)
        self.ollama_retry_count = ollama_cfg.get("retry_count", 3)
        self.ollama_retry_delay = ollama_cfg.get("retry_delay", 2)
        
        # Costruisci l'URL dell'API Ollama
        self.api_url = f"{self.ollama_host}:{self.ollama_port}/api/embeddings"
        
        logger.info(f"Embedder inizializzato con modello {self.model} (dimensione: {self.dimension})")
    
    def _get_cache_path(self, text_hash: str) -> str:
        """
        Ottiene il percorso della cache per un hash specifico.
        
        Args:
            text_hash: Hash del testo
            
        Returns:
            str: Percorso del file di cache
        """
        model_dir = os.path.join(self.cache_dir, self.model.replace(":", "_"))
        os.makedirs(model_dir, exist_ok=True)
        return os.path.join(model_dir, f"{text_hash}.json")
    
    def _compute_text_hash(self, text: str) -> str:
        """
        Calcola l'hash di un testo.
        
        Args:
            text: Testo da hashare
            
        Returns:
            str: Hash del testo
        """
        return hashlib.md5(text.encode("utf-8")).hexdigest()
    
    def _normalize_vector(self, vector: List[float]) -> List[float]:
        """
        Normalizza un vettore (norma L2).
        
        Args:
            vector: Vettore da normalizzare
            
        Returns:
            List[float]: Vettore normalizzato
        """
        if not self.normalize:
            return vector
        
        norm = np.linalg.norm(vector)
        if norm > 0:
            return (np.array(vector) / norm).tolist()
        return vector
    
    def _load_from_cache(self, text_hash: str) -> Optional[EmbeddingResult]:
        """
        Carica un embedding dalla cache.
        
        Args:
            text_hash: Hash del testo
            
        Returns:
            Optional[EmbeddingResult]: Risultato dell'embedding o None se non trovato
        """
        if not self.cache_enabled:
            return None
        
        cache_path = self._get_cache_path(text_hash)
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                # Verifica che il modello sia lo stesso
                if data.get("model") == self.model:
                    return EmbeddingResult(
                        embedding=data["embedding"],
                        text=data["text"],
                        model=data["model"],
                        metadata=data.get("metadata")
                    )
            except Exception as e:
                logger.warning(f"Errore nel caricamento della cache: {e}")
        
        return None
    
    def _save_to_cache(self, text_hash: str, result: EmbeddingResult) -> None:
        """
        Salva un embedding nella cache.
        
        Args:
            text_hash: Hash del testo
            result: Risultato dell'embedding
        """
        if not self.cache_enabled:
            return
        
        cache_path = self._get_cache_path(text_hash)
        try:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump({
                    "embedding": result.embedding,
                    "text": result.text,
                    "model": result.model,
                    "metadata": result.metadata
                }, f)
        except Exception as e:
            logger.warning(f"Errore nel salvataggio della cache: {e}")
    
    def _compute_embedding(self, text: str, retry_count: int = 0) -> List[float]:
        """
        Calcola l'embedding di un testo utilizzando Ollama.
        
        Args:
            text: Testo da elaborare
            retry_count: Contatore dei tentativi
            
        Returns:
            List[float]: Vettore embedding
            
        Raises:
            Exception: Se il calcolo dell'embedding fallisce dopo tutti i tentativi
        """
        try:
            response = requests.post(
                self.api_url,
                json={"model": self.model, "prompt": text},
                timeout=self.ollama_timeout
            )
            response.raise_for_status()
            
            result = response.json()
            embedding = result.get("embedding", [])
            
            if not embedding or len(embedding) != self.dimension:
                raise ValueError(f"Embedding non valido: dimensione attesa {self.dimension}, ottenuta {len(embedding)}")
            
            return self._normalize_vector(embedding)
        
        except requests.exceptions.RequestException as e:
            if retry_count < self.ollama_retry_count:
                logger.warning(f"Errore nella chiamata Ollama: {e}. Nuovo tentativo {retry_count + 1}/{self.ollama_retry_count}...")
                time.sleep(self.ollama_retry_delay)
                return self._compute_embedding(text, retry_count + 1)
            else:
                logger.error(f"Errore nella chiamata Ollama dopo {self.ollama_retry_count} tentativi: {e}")
                raise
    
    def embed_text(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> EmbeddingResult:
        """
        Calcola l'embedding di un testo.
        
        Args:
            text: Testo da elaborare
            metadata: Metadati aggiuntivi
            
        Returns:
            EmbeddingResult: Risultato dell'embedding
        """
        # Calcola l'hash del testo
        text_hash = self._compute_text_hash(text)
        
        # Prova a caricare dalla cache
        cached_result = self._load_from_cache(text_hash)
        if cached_result:
            logger.debug(f"Embedding caricato dalla cache per hash {text_hash[:8]}...")
            
            # Aggiorna i metadati se necessario
            if metadata and not cached_result.metadata:
                cached_result.metadata = metadata
                self._save_to_cache(text_hash, cached_result)
            
            return cached_result
        
        # Calcola l'embedding
        logger.debug(f"Calcolo embedding per hash {text_hash[:8]}...")
        embedding = self._compute_embedding(text)
        
        # Crea il risultato
        result = EmbeddingResult(
            embedding=embedding,
            text=text,
            model=self.model,
            metadata=metadata
        )
        
        # Salva nella cache
        self._save_to_cache(text_hash, result)
        
        return result
    
    def embed_batch(
        self, 
        texts: List[str], 
        metadatas: Optional[List[Dict[str, Any]]] = None,
        show_progress: bool = True
    ) -> List[EmbeddingResult]:
        """
        Calcola gli embedding per un batch di testi.
        
        Args:
            texts: Lista di testi da elaborare
            metadatas: Lista di metadati (opzionale)
            show_progress: Se True, mostra una barra di progresso
            
        Returns:
            List[EmbeddingResult]: Lista di risultati
        """
        if not texts:
            return []
        
        if metadatas and len(metadatas) != len(texts):
            raise ValueError(f"La lunghezza di metadatas ({len(metadatas)}) deve essere uguale a quella di texts ({len(texts)})")
        
        # Prepara i metadati
        if not metadatas:
            metadatas = [None] * len(texts)
        
        # Calcola gli hash
        text_hashes = [self._compute_text_hash(text) for text in texts]
        
        # Prepara i risultati
        results = [None] * len(texts)
        texts_to_compute = []
        indices_to_compute = []
        
        # Controlla la cache
        for i, (text, text_hash, metadata) in enumerate(zip(texts, text_hashes, metadatas)):
            cached_result = self._load_from_cache(text_hash)
            if cached_result:
                # Aggiorna i metadati se necessario
                if metadata and not cached_result.metadata:
                    cached_result.metadata = metadata
                    self._save_to_cache(text_hash, cached_result)
                
                results[i] = cached_result
            else:
                texts_to_compute.append(text)
                indices_to_compute.append(i)
        
        # Se tutti gli embedding sono in cache, restituisci i risultati
        if not texts_to_compute:
            logger.info(f"Tutti gli embedding ({len(texts)}) caricati dalla cache")
            return results
        
        # Calcola gli embedding mancanti
        logger.info(f"Calcolo di {len(texts_to_compute)}/{len(texts)} embedding mancanti")
        
        # Utilizza ThreadPoolExecutor per il calcolo parallelo
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Prepara gli argomenti per le chiamate
            futures = []
            for text in texts_to_compute:
                futures.append(executor.submit(self._compute_embedding, text))
            
            # Attendi il completamento con barra di progresso
            if show_progress:
                for i, future in enumerate(tqdm(
                    concurrent.futures.as_completed(futures),
                    total=len(futures),
                    desc="Calcolo embedding"
                )):
                    try:
                        embedding = future.result()
                        idx = indices_to_compute[i]
                        text = texts[idx]
                        metadata = metadatas[idx]
                        text_hash = text_hashes[idx]
                        
                        result = EmbeddingResult(
                            embedding=embedding,
                            text=text,
                            model=self.model,
                            metadata=metadata
                        )
                        
                        # Salva nella cache
                        self._save_to_cache(text_hash, result)
                        
                        # Aggiorna i risultati
                        results[idx] = result
                    except Exception as e:
                        logger.error(f"Errore nel calcolo dell'embedding: {e}")
            else:
                # Senza barra di progresso
                for i, future in enumerate(concurrent.futures.as_completed(futures)):
                    try:
                        embedding = future.result()
                        idx = indices_to_compute[i]
                        text = texts[idx]
                        metadata = metadatas[idx]
                        text_hash = text_hashes[idx]
                        
                        result = EmbeddingResult(
                            embedding=embedding,
                            text=text,
                            model=self.model,
                            metadata=metadata
                        )
                        
                        # Salva nella cache
                        self._save_to_cache(text_hash, result)
                        
                        # Aggiorna i risultati
                        results[idx] = result
                    except Exception as e:
                        logger.error(f"Errore nel calcolo dell'embedding: {e}")
        
        # Verifica che tutti gli embedding siano stati calcolati
        for i, result in enumerate(results):
            if result is None:
                logger.warning(f"Embedding non calcolato per il testo {i}")
        
        return [r for r in results if r is not None]
    
    def embed_documents(
        self, 
        documents: List[Dict[str, Any]],
        text_key: str = "text",
        metadata_keys: Optional[List[str]] = None,
        batch_size: Optional[int] = None,
        show_progress: bool = True
    ) -> List[EmbeddingResult]:
        """
        Calcola gli embedding per una lista di documenti.
        
        Args:
            documents: Lista di documenti
            text_key: Chiave per il testo nei documenti
            metadata_keys: Lista di chiavi per i metadati
            batch_size: Dimensione del batch (se None, usa self.batch_size)
            show_progress: Se True, mostra una barra di progresso
            
        Returns:
            List[EmbeddingResult]: Lista di risultati
        """
        if not documents:
            return []
        
        # Estrai i testi e i metadati
        texts = []
        metadatas = []
        
        for doc in documents:
            text = doc.get(text_key, "")
            if not text:
                logger.warning(f"Testo vuoto in documento: {doc}")
                continue
            
            texts.append(text)
            
            # Estrai i metadati
            metadata = {}
            if metadata_keys:
                for key in metadata_keys:
                    if key in doc and key != text_key:
                        metadata[key] = doc[key]
            else:
                # Se non sono specificate chiavi, includi tutti i campi tranne text_key
                for key, value in doc.items():
                    if key != text_key:
                        metadata[key] = value
            
            metadatas.append(metadata)
        
        # Usa il batch_size specificato o quello predefinito
        batch_size = batch_size or self.batch_size
        
        # Calcola gli embedding in batch
        results = []
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            batch_metadatas = metadatas[i:i + batch_size]
            
            batch_results = self.embed_batch(
                batch_texts,
                batch_metadatas,
                show_progress=show_progress and i == 0  # Mostra la barra solo per il primo batch
            )
            
            results.extend(batch_results)
        
        return results


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Configurazione
    embedding_cfg = {
        "model": "bge-m3:latest",
        "dimension": 1024,
        "normalize": True,
        "batch_size": 8,
        "cache_dir": "data/embeddings",
        "cache_enabled": True
    }
    
    ollama_cfg = {
        "host": "http://localhost",
        "port": 11434,
        "timeout": 30,
        "retry_count": 3,
        "retry_delay": 2
    }
    
    # Crea l'embedder
    embedder = Embedder(embedding_cfg, ollama_cfg)
    
    # Calcola l'embedding di un singolo testo
    result = embedder.embed_text(
        "Questo è un esempio di testo per il calcolo dell'embedding.",
        metadata={"source": "example", "id": 1}
    )
    
    print(f"Dimensione embedding: {len(result.embedding)}")
    print(f"Primi 5 valori: {result.embedding[:5]}")
    
    # Calcola gli embedding per un batch di testi
    texts = [
        "Primo esempio di testo.",
        "Secondo esempio di testo.",
        "Terzo esempio di testo."
    ]
    
    metadatas = [
        {"source": "example", "id": 1},
        {"source": "example", "id": 2},
        {"source": "example", "id": 3}
    ]
    
    results = embedder.embed_batch(texts, metadatas)
    
    for i, result in enumerate(results):
        print(f"Testo {i+1}: {result.text}")
        print(f"Dimensione embedding: {len(result.embedding)}")
        print(f"Primi 5 valori: {result.embedding[:5]}")
        print(f"Metadati: {result.metadata}")
        print()
