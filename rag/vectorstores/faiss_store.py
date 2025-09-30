#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Implementazione del vector store FAISS-HNSW.
Ottimizzato per performance con IndexHNSWFlat.
"""

import os
import time
import uuid
import json
import pickle
import numpy as np
import faiss
from typing import List, Dict, Any, Optional, Union, Tuple

from rag.core.vectorstore import VectorStore, normalize_vector
from rag.core.logger import get_component_logger

logger = get_component_logger("vectorstore.faiss")

class FaissVectorStore(VectorStore):
    """Implementazione del vector store FAISS-HNSW."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inizializza il vector store FAISS-HNSW.
        
        Args:
            config: Configurazione del vector store
        """
        self.collection_name = config.get("collection_name", "docs_default")
        self.persist_directory = config.get("persist_directory", "data/indices/faiss")
        
        # Parametri HNSW
        self.hnsw_m = config.get("hnsw_m", 16)
        self.hnsw_ef_construction = config.get("hnsw_ef_construction", 100)
        self.hnsw_ef_search = config.get("hnsw_ef_search", 50)
        
        # Parametri specifici FAISS
        store_specific = config.get("store_specific", {})
        self.metric_type = store_specific.get("metric_type", "inner_product")  # inner_product o L2
        self.nprobe = store_specific.get("nprobe", 8)
        
        # Inizializza l'indice e i metadati
        self.index = None
        self.dimension = None
        self.texts = []
        self.metadatas = []
        self.ids = []
        self.id_to_index = {}  # Mappa da ID a indice
        
        logger.info(f"FaissVectorStore inizializzato: collection={self.collection_name}, hnsw_m={self.hnsw_m}, hnsw_ef_construction={self.hnsw_ef_construction}, hnsw_ef_search={self.hnsw_ef_search}")
    
    @property
    def name(self) -> str:
        """Nome del vector store."""
        return "faiss"
    
    def _get_index_path(self) -> str:
        """
        Ottiene il percorso del file dell'indice.
        
        Returns:
            str: Percorso del file dell'indice
        """
        return os.path.join(self.persist_directory, f"{self.collection_name}.index")
    
    def _get_metadata_path(self) -> str:
        """
        Ottiene il percorso del file dei metadati.
        
        Returns:
            str: Percorso del file dei metadati
        """
        return os.path.join(self.persist_directory, f"{self.collection_name}.metadata.json")
    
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
            
            # Memorizza la dimensione dei vettori
            self.dimension = dimension
            
            # Controlla se l'indice esiste già
            index_path = self._get_index_path()
            metadata_path = self._get_metadata_path()
            
            if os.path.exists(index_path) and os.path.exists(metadata_path):
                # Carica l'indice e i metadati esistenti
                self.load()
                logger.info(f"Indice esistente caricato: {index_path}")
            else:
                # Crea un nuovo indice HNSW
                metric = faiss.METRIC_INNER_PRODUCT if self.metric_type == "inner_product" else faiss.METRIC_L2
                
                # Crea l'indice HNSW
                self.index = faiss.IndexHNSWFlat(dimension, self.hnsw_m, metric)
                self.index.hnsw.efConstruction = self.hnsw_ef_construction
                self.index.hnsw.efSearch = self.hnsw_ef_search
                
                # Inizializza le liste di metadati
                self.texts = []
                self.metadatas = []
                self.ids = []
                self.id_to_index = {}
                
                logger.info(f"Nuovo indice creato: dimensione={dimension}, metric={self.metric_type}")
            
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'inizializzazione di FAISS: {e}")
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
        if not self.index:
            logger.error("Indice non inizializzato")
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
            if not metadatas:
                metadatas = [{} for _ in range(len(embeddings))]
            
            # Converti gli embedding in un array numpy
            embeddings_array = np.array(embeddings, dtype=np.float32)
            
            # Normalizza i vettori se il metric_type è inner_product
            if self.metric_type == "inner_product":
                faiss.normalize_L2(embeddings_array)
            
            # Aggiungi i vettori all'indice
            start_idx = len(self.ids)
            self.index.add(embeddings_array)
            
            # Aggiungi i metadati
            self.texts.extend(texts)
            self.metadatas.extend(metadatas)
            
            # Aggiorna la mappa ID -> indice
            for i, id in enumerate(ids):
                idx = start_idx + i
                self.ids.append(id)
                self.id_to_index[id] = idx
            
            logger.info(f"Aggiunti {len(embeddings)} vettori a FAISS")
            
            # Persisti l'indice e i metadati
            self.persist()
            
            return ids
        
        except Exception as e:
            logger.error(f"Errore nell'aggiunta di vettori a FAISS: {e}")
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
        if not self.index:
            logger.error("Indice non inizializzato")
            return []
        
        try:
            # Converti l'embedding in un array numpy
            query_array = np.array([query_embedding], dtype=np.float32)
            
            # Normalizza il vettore se il metric_type è inner_product
            if self.metric_type == "inner_product":
                faiss.normalize_L2(query_array)
            
            # Imposta il numero di probe per la ricerca
            if hasattr(self.index, 'nprobe'):
                self.index.nprobe = self.nprobe
            
            # Esegui la ricerca
            distances, indices = self.index.search(query_array, k)
            
            # Formatta i risultati
            formatted_results = []
            
            for i, idx in enumerate(indices[0]):
                if idx < 0 or idx >= len(self.ids):
                    continue  # Indice non valido
                
                distance = distances[0][i]
                
                # Calcola il punteggio
                if self.metric_type == "inner_product":
                    # Per inner_product, la distanza è già il coseno (più alto è meglio)
                    score = max(0.0, min(1.0, (distance + 1) / 2))
                else:
                    # Per L2, la distanza è più bassa è meglio (converti in punteggio)
                    score = max(0.0, 1.0 - min(1.0, distance))
                
                formatted_results.append({
                    "id": self.ids[idx],
                    "text": self.texts[idx],
                    "metadata": self.metadatas[idx],
                    "score": score,
                    "distance": distance
                })
            
            # Applica il filtro se specificato
            if filter:
                filtered_results = []
                for result in formatted_results:
                    if self._match_filter(result["metadata"], filter):
                        filtered_results.append(result)
                formatted_results = filtered_results
            
            logger.info(f"Trovati {len(formatted_results)} risultati in FAISS")
            return formatted_results
        
        except Exception as e:
            logger.error(f"Errore nella ricerca in FAISS: {e}")
            return []
    
    def _match_filter(self, metadata: Dict[str, Any], filter: Dict[str, Any]) -> bool:
        """
        Verifica se i metadati corrispondono al filtro.
        
        Args:
            metadata: Metadati da verificare
            filter: Filtro da applicare
            
        Returns:
            bool: True se i metadati corrispondono al filtro, False altrimenti
        """
        for key, value in filter.items():
            if key not in metadata:
                return False
            
            if isinstance(value, dict):
                # Filtro annidato
                if not self._match_filter(metadata.get(key, {}), value):
                    return False
            elif metadata[key] != value:
                return False
        
        return True
    
    def delete(self, ids: List[str]) -> bool:
        """
        Elimina vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da eliminare
            
        Returns:
            bool: True se l'eliminazione è riuscita, False altrimenti
        """
        if not self.index:
            logger.error("Indice non inizializzato")
            return False
        
        try:
            # FAISS non supporta l'eliminazione diretta
            # Dobbiamo ricostruire l'indice senza i vettori da eliminare
            
            # Identifica gli indici da mantenere
            indices_to_keep = []
            for i, id in enumerate(self.ids):
                if id not in ids:
                    indices_to_keep.append(i)
            
            if len(indices_to_keep) == len(self.ids):
                logger.warning("Nessun vettore da eliminare")
                return True
            
            # Estrai i vettori da mantenere
            embeddings = []
            texts = []
            metadatas = []
            kept_ids = []
            
            for i in indices_to_keep:
                # Ottieni l'embedding dal vettore
                vector = np.zeros((1, self.dimension), dtype=np.float32)
                self.index.reconstruct(i, vector[0])
                embeddings.append(vector[0].tolist())
                
                texts.append(self.texts[i])
                metadatas.append(self.metadatas[i])
                kept_ids.append(self.ids[i])
            
            # Ricrea l'indice
            self.clear()
            
            # Aggiungi i vettori da mantenere
            self.add(embeddings, texts, metadatas, kept_ids)
            
            logger.info(f"Eliminati {len(ids)} vettori da FAISS")
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'eliminazione di vettori da FAISS: {e}")
            return False
    
    def get(self, ids: List[str]) -> List[Dict[str, Any]]:
        """
        Ottiene vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da ottenere
            
        Returns:
            List[Dict[str, Any]]: Lista di vettori
        """
        if not self.index:
            logger.error("Indice non inizializzato")
            return []
        
        try:
            results = []
            
            for id in ids:
                if id in self.id_to_index:
                    idx = self.id_to_index[id]
                    
                    # Ottieni l'embedding dal vettore
                    vector = np.zeros((1, self.dimension), dtype=np.float32)
                    self.index.reconstruct(idx, vector[0])
                    
                    results.append({
                        "id": id,
                        "text": self.texts[idx],
                        "metadata": self.metadatas[idx],
                        "embedding": vector[0].tolist()
                    })
            
            logger.info(f"Ottenuti {len(results)} vettori da FAISS")
            return results
        
        except Exception as e:
            logger.error(f"Errore nell'ottenimento di vettori da FAISS: {e}")
            return []
    
    def count(self) -> int:
        """
        Conta il numero di vettori nel vector store.
        
        Returns:
            int: Numero di vettori
        """
        if not self.index:
            logger.error("Indice non inizializzato")
            return 0
        
        try:
            count = self.index.ntotal
            logger.info(f"FAISS contiene {count} vettori")
            return count
        
        except Exception as e:
            logger.error(f"Errore nel conteggio dei vettori in FAISS: {e}")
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
            # Calcola la dimensione dei file
            index_path = self._get_index_path()
            metadata_path = self._get_metadata_path()
            
            total_size = 0
            if os.path.exists(index_path):
                total_size += os.path.getsize(index_path)
            
            if os.path.exists(metadata_path):
                total_size += os.path.getsize(metadata_path)
            
            # Converti in MB
            size_mb = total_size / (1024 * 1024)
            logger.info(f"Dimensione FAISS: {size_mb:.2f} MB")
            return size_mb
        
        except Exception as e:
            logger.error(f"Errore nel calcolo della dimensione di FAISS: {e}")
            return 0.0
    
    def persist(self) -> bool:
        """
        Persiste il vector store su disco.
        
        Returns:
            bool: True se il salvataggio è riuscito, False altrimenti
        """
        if not self.index:
            logger.error("Indice non inizializzato")
            return False
        
        try:
            # Crea la directory di persistenza se non esiste
            os.makedirs(self.persist_directory, exist_ok=True)
            
            # Salva l'indice
            index_path = self._get_index_path()
            faiss.write_index(self.index, index_path)
            
            # Salva i metadati
            metadata_path = self._get_metadata_path()
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump({
                    "dimension": self.dimension,
                    "metric_type": self.metric_type,
                    "hnsw_m": self.hnsw_m,
                    "hnsw_ef_construction": self.hnsw_ef_construction,
                    "hnsw_ef_search": self.hnsw_ef_search,
                    "texts": self.texts,
                    "metadatas": self.metadatas,
                    "ids": self.ids,
                    "id_to_index": {k: v for k, v in self.id_to_index.items()}
                }, f, ensure_ascii=False)
            
            logger.info(f"FAISS persistito su disco: {index_path}")
            return True
        
        except Exception as e:
            logger.error(f"Errore nella persistenza di FAISS: {e}")
            return False
    
    def load(self) -> bool:
        """
        Carica il vector store da disco.
        
        Returns:
            bool: True se il caricamento è riuscito, False altrimenti
        """
        try:
            # Verifica che i file esistano
            index_path = self._get_index_path()
            metadata_path = self._get_metadata_path()
            
            if not os.path.exists(index_path) or not os.path.exists(metadata_path):
                logger.error(f"File non trovati: {index_path} o {metadata_path}")
                return False
            
            # Carica l'indice
            self.index = faiss.read_index(index_path)
            
            # Carica i metadati
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            
            self.dimension = metadata.get("dimension", self.dimension)
            self.metric_type = metadata.get("metric_type", self.metric_type)
            self.hnsw_m = metadata.get("hnsw_m", self.hnsw_m)
            self.hnsw_ef_construction = metadata.get("hnsw_ef_construction", self.hnsw_ef_construction)
            self.hnsw_ef_search = metadata.get("hnsw_ef_search", self.hnsw_ef_search)
            
            self.texts = metadata.get("texts", [])
            self.metadatas = metadata.get("metadatas", [])
            self.ids = metadata.get("ids", [])
            self.id_to_index = {k: int(v) for k, v in metadata.get("id_to_index", {}).items()}
            
            # Imposta i parametri HNSW
            if hasattr(self.index, 'hnsw'):
                self.index.hnsw.efSearch = self.hnsw_ef_search
            
            logger.info(f"FAISS caricato da disco: {index_path}")
            return True
        
        except Exception as e:
            logger.error(f"Errore nel caricamento di FAISS: {e}")
            return False
    
    def clear(self) -> bool:
        """
        Cancella tutti i vettori dal vector store.
        
        Returns:
            bool: True se la cancellazione è riuscita, False altrimenti
        """
        try:
            # Ricrea l'indice
            metric = faiss.METRIC_INNER_PRODUCT if self.metric_type == "inner_product" else faiss.METRIC_L2
            
            self.index = faiss.IndexHNSWFlat(self.dimension, self.hnsw_m, metric)
            self.index.hnsw.efConstruction = self.hnsw_ef_construction
            self.index.hnsw.efSearch = self.hnsw_ef_search
            
            # Resetta i metadati
            self.texts = []
            self.metadatas = []
            self.ids = []
            self.id_to_index = {}
            
            # Persisti l'indice vuoto
            self.persist()
            
            logger.info("FAISS cancellato")
            return True
        
        except Exception as e:
            logger.error(f"Errore nella cancellazione di FAISS: {e}")
            return False
