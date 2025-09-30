#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Implementazione del vector store ChromaDB.
Ottimizzato per qualità con parametri HNSW personalizzati.
"""

import os
import time
import uuid
import logging
from typing import List, Dict, Any, Optional, Union, Tuple

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

from rag.core.vectorstore import VectorStore, flatten_metadata
from rag.core.logger import get_component_logger

logger = get_component_logger("vectorstore.chroma")

class ChromaVectorStore(VectorStore):
    """Implementazione del vector store ChromaDB."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inizializza il vector store ChromaDB.
        
        Args:
            config: Configurazione del vector store
        """
        self.collection_name = config.get("collection_name", "docs_default")
        self.persist_directory = config.get("persist_directory", "data/indices/chroma")
        
        # Parametri HNSW
        self.hnsw_m = config.get("hnsw_m", 32)
        self.hnsw_ef_construction = config.get("hnsw_ef_construction", 200)
        self.hnsw_ef_search = config.get("hnsw_ef_search", 64)
        
        # Parametri specifici ChromaDB
        store_specific = config.get("store_specific", {})
        self.anonymized_telemetry = store_specific.get("anonymized_telemetry", False)
        self.allow_reset = store_specific.get("allow_reset", True)
        
        # Inizializza client e collection
        self.client = None
        self.collection = None
        self.dimension = None
        
        logger.info(f"ChromaVectorStore inizializzato: collection={self.collection_name}, hnsw_m={self.hnsw_m}, hnsw_ef_construction={self.hnsw_ef_construction}, hnsw_ef_search={self.hnsw_ef_search}")
    
    @property
    def name(self) -> str:
        """Nome del vector store."""
        return "chroma"
    
    def initialize(self, dimension: int, **kwargs) -> bool:
        """
        Inizializza il vector store.
        
        Args:
            dimension: Dimensione dei vettori
            **kwargs: Parametri aggiuntivi
            
        Returns:
            bool: True se l'inizializzazione è riuscita, False altrimenti
        """
        try:
            # Crea la directory di persistenza se non esiste
            os.makedirs(self.persist_directory, exist_ok=True)
            
            # Inizializza il client ChromaDB
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(
                    anonymized_telemetry=self.anonymized_telemetry,
                    allow_reset=self.allow_reset,
                    chroma_db_impl="duckdb+parquet",
                    persist_directory=self.persist_directory
                )
            )
            
            # Memorizza la dimensione dei vettori
            self.dimension = dimension
            
            # Controlla se la collection esiste già
            try:
                self.collection = self.client.get_collection(
                    name=self.collection_name,
                    embedding_function=None
                )
                logger.info(f"Collection esistente: {self.collection_name}")
            except Exception:
                # Crea la collection se non esiste
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    embedding_function=None,
                    metadata={"dimension": dimension, "hnsw_m": self.hnsw_m, "hnsw_ef_construction": self.hnsw_ef_construction}
                )
                logger.info(f"Collection creata: {self.collection_name}")
            
            # Imposta i parametri HNSW
            # Nota: ChromaDB non supporta la modifica dei parametri HNSW dopo la creazione
            # I parametri vengono impostati solo durante la creazione
            
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'inizializzazione di ChromaDB: {e}")
            return False
    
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
        if not self.collection:
            logger.error("Collection non inizializzata")
            return []
        
        if not embeddings or len(embeddings) == 0:
            logger.warning("Nessun embedding da aggiungere")
            return []
        
        try:
            # Verifica che tutti gli array abbiano la stessa lunghezza
            if len(embeddings) != len(texts):
                raise ValueError(f"Il numero di embedding ({len(embeddings)}) deve essere uguale al numero di testi ({len(texts)})")
            
            if metadatas and len(metadatas) != len(embeddings):
                raise ValueError(f"Il numero di metadati ({len(metadatas)}) deve essere uguale al numero di embedding ({len(embeddings)})")
            
            # Genera ID se non forniti
            if not ids:
                ids = [str(uuid.uuid4()) for _ in range(len(embeddings))]
            elif len(ids) != len(embeddings):
                raise ValueError(f"Il numero di ID ({len(ids)}) deve essere uguale al numero di embedding ({len(embeddings)})")
            
            # Prepara i metadati
            processed_metadatas = None
            if metadatas:
                # ChromaDB non supporta dizionari annidati nei metadati
                # Appiattisci i metadati e converti i valori in tipi supportati
                processed_metadatas = []
                for metadata in metadatas:
                    if metadata:
                        processed_metadatas.append(flatten_metadata(metadata))
                    else:
                        processed_metadatas.append({})
            
            # Aggiungi i vettori alla collection
            self.collection.add(
                embeddings=embeddings,
                documents=texts,
                metadatas=processed_metadatas,
                ids=ids
            )
            
            logger.info(f"Aggiunti {len(embeddings)} vettori a ChromaDB")
            return ids
        
        except Exception as e:
            logger.error(f"Errore nell'aggiunta di vettori a ChromaDB: {e}")
            return []
    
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
        if not self.collection:
            logger.error("Collection non inizializzata")
            return []
        
        try:
            # Esegui la ricerca
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=filter,
                include=["documents", "metadatas", "distances", "embeddings"]
            )
            
            # Formatta i risultati
            formatted_results = []
            
            # ChromaDB restituisce un dizionario con liste di risultati
            if results and "ids" in results and results["ids"]:
                ids = results["ids"][0]
                documents = results["documents"][0]
                metadatas = results["metadatas"][0] if "metadatas" in results else [{}] * len(ids)
                distances = results["distances"][0] if "distances" in results else [0.0] * len(ids)
                
                for i in range(len(ids)):
                    # Calcola il punteggio (1 - distanza normalizzata)
                    # ChromaDB usa la distanza del coseno, quindi 0 è la massima similarità
                    score = 1.0 - min(1.0, max(0.0, distances[i]))
                    
                    formatted_results.append({
                        "id": ids[i],
                        "text": documents[i],
                        "metadata": metadatas[i] if i < len(metadatas) else {},
                        "score": score,
                        "distance": distances[i]
                    })
            
            logger.info(f"Trovati {len(formatted_results)} risultati in ChromaDB")
            return formatted_results
        
        except Exception as e:
            logger.error(f"Errore nella ricerca in ChromaDB: {e}")
            return []
    
    def delete(self, ids: List[str]) -> bool:
        """
        Elimina vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da eliminare
            
        Returns:
            bool: True se l'eliminazione è riuscita, False altrimenti
        """
        if not self.collection:
            logger.error("Collection non inizializzata")
            return False
        
        try:
            self.collection.delete(ids=ids)
            logger.info(f"Eliminati {len(ids)} vettori da ChromaDB")
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'eliminazione di vettori da ChromaDB: {e}")
            return False
    
    def get(self, ids: List[str]) -> List[Dict[str, Any]]:
        """
        Ottiene vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da ottenere
            
        Returns:
            List[Dict[str, Any]]: Lista di vettori
        """
        if not self.collection:
            logger.error("Collection non inizializzata")
            return []
        
        try:
            results = self.collection.get(
                ids=ids,
                include=["documents", "metadatas", "embeddings"]
            )
            
            # Formatta i risultati
            formatted_results = []
            
            if results and "ids" in results:
                for i, id in enumerate(results["ids"]):
                    formatted_results.append({
                        "id": id,
                        "text": results["documents"][i] if "documents" in results else "",
                        "metadata": results["metadatas"][i] if "metadatas" in results and i < len(results["metadatas"]) else {},
                        "embedding": results["embeddings"][i] if "embeddings" in results and i < len(results["embeddings"]) else []
                    })
            
            logger.info(f"Ottenuti {len(formatted_results)} vettori da ChromaDB")
            return formatted_results
        
        except Exception as e:
            logger.error(f"Errore nell'ottenimento di vettori da ChromaDB: {e}")
            return []
    
    def count(self) -> int:
        """
        Conta il numero di vettori nel vector store.
        
        Returns:
            int: Numero di vettori
        """
        if not self.collection:
            logger.error("Collection non inizializzata")
            return 0
        
        try:
            count = self.collection.count()
            logger.info(f"ChromaDB contiene {count} vettori")
            return count
        
        except Exception as e:
            logger.error(f"Errore nel conteggio dei vettori in ChromaDB: {e}")
            return 0
    
    def get_size_mb(self) -> float:
        """
        Ottiene la dimensione del vector store in MB.
        
        Returns:
            float: Dimensione in MB
        """
        if not self.persist_directory or not os.path.exists(self.persist_directory):
            logger.error("Directory di persistenza non trovata")
            return 0.0
        
        try:
            # Calcola la dimensione della directory
            total_size = 0
            for dirpath, dirnames, filenames in os.walk(self.persist_directory):
                for filename in filenames:
                    file_path = os.path.join(dirpath, filename)
                    total_size += os.path.getsize(file_path)
            
            # Converti in MB
            size_mb = total_size / (1024 * 1024)
            logger.info(f"Dimensione ChromaDB: {size_mb:.2f} MB")
            return size_mb
        
        except Exception as e:
            logger.error(f"Errore nel calcolo della dimensione di ChromaDB: {e}")
            return 0.0
    
    def persist(self) -> bool:
        """
        Persiste il vector store su disco.
        
        Returns:
            bool: True se il salvataggio è riuscito, False altrimenti
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return False
        
        try:
            self.client.persist()
            logger.info("ChromaDB persistito su disco")
            return True
        
        except Exception as e:
            logger.error(f"Errore nella persistenza di ChromaDB: {e}")
            return False
    
    def load(self) -> bool:
        """
        Carica il vector store da disco.
        
        Returns:
            bool: True se il caricamento è riuscito, False altrimenti
        """
        # ChromaDB carica automaticamente i dati all'inizializzazione
        # Questo metodo è incluso solo per compatibilità con l'interfaccia
        return self.initialize(self.dimension or 1024)
    
    def clear(self) -> bool:
        """
        Cancella tutti i vettori dal vector store.
        
        Returns:
            bool: True se la cancellazione è riuscita, False altrimenti
        """
        if not self.collection:
            logger.error("Collection non inizializzata")
            return False
        
        try:
            # In ChromaDB, non c'è un metodo diretto per cancellare tutti i vettori
            # Dobbiamo eliminare la collection e ricrearla
            if not self.client:
                logger.error("Client non inizializzato")
                return False
            
            # Elimina la collection
            self.client.delete_collection(self.collection_name)
            logger.info(f"Collection eliminata: {self.collection_name}")
            
            # Ricrea la collection
            self.collection = self.client.create_collection(
                name=self.collection_name,
                embedding_function=None,
                metadata={"dimension": self.dimension, "hnsw_m": self.hnsw_m, "hnsw_ef_construction": self.hnsw_ef_construction}
            )
            logger.info(f"Collection ricreata: {self.collection_name}")
            
            return True
        
        except Exception as e:
            logger.error(f"Errore nella cancellazione di ChromaDB: {e}")
            return False
