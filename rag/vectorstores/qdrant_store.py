#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Implementazione del vector store Qdrant.
Bilanciato tra qualità e performance.
"""

import os
import time
import uuid
import numpy as np
from typing import List, Dict, Any, Optional, Union, Tuple

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.http.exceptions import UnexpectedResponse

from rag.core.vectorstore import VectorStore
from rag.core.logger import get_component_logger

logger = get_component_logger("vectorstore.qdrant")

class QdrantVectorStore(VectorStore):
    """Implementazione del vector store Qdrant."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inizializza il vector store Qdrant.
        
        Args:
            config: Configurazione del vector store
        """
        self.collection_name = config.get("collection_name", "docs_default")
        self.persist_directory = config.get("persist_directory", "data/indices/qdrant")
        
        # Parametri HNSW
        self.hnsw_m = config.get("hnsw_m", 16)
        self.hnsw_ef_construction = config.get("hnsw_ef_construction", 100)
        self.hnsw_ef_search = config.get("hnsw_ef_search", 40)
        
        # Parametri specifici Qdrant
        store_specific = config.get("store_specific", {})
        self.host = store_specific.get("host", "localhost")
        self.port = store_specific.get("port", 6333)
        self.prefer_grpc = store_specific.get("prefer_grpc", False)
        self.timeout = store_specific.get("timeout", 30)
        
        # Inizializza client e collection
        self.client = None
        self.dimension = None
        
        logger.info(f"QdrantVectorStore inizializzato: collection={self.collection_name}, hnsw_m={self.hnsw_m}, hnsw_ef_construction={self.hnsw_ef_construction}, hnsw_ef_search={self.hnsw_ef_search}")
    
    @property
    def name(self) -> str:
        """Nome del vector store."""
        return "qdrant"
    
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
            # Inizializza il client Qdrant
            self.client = QdrantClient(
                host=self.host,
                port=self.port,
                prefer_grpc=self.prefer_grpc,
                timeout=self.timeout
            )
            
            # Memorizza la dimensione dei vettori
            self.dimension = dimension
            
            # Controlla se la collection esiste già
            try:
                collection_info = self.client.get_collection(self.collection_name)
                logger.info(f"Collection esistente: {self.collection_name}")
            except (UnexpectedResponse, ValueError):
                # Crea la collection se non esiste
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=rest.VectorParams(
                        size=dimension,
                        distance=rest.Distance.COSINE
                    ),
                    hnsw_config=rest.HnswConfigDiff(
                        m=self.hnsw_m,
                        ef_construct=self.hnsw_ef_construction
                    )
                )
                logger.info(f"Collection creata: {self.collection_name}")
            
            # Aggiorna i parametri HNSW
            try:
                self.client.update_collection(
                    collection_name=self.collection_name,
                    optimizer_config=rest.OptimizersConfigDiff(
                        indexing_threshold=0  # Forza l'indicizzazione immediata
                    ),
                    hnsw_config=rest.HnswConfigDiff(
                        m=self.hnsw_m,
                        ef_construct=self.hnsw_ef_construction
                    )
                )
                logger.info(f"Parametri HNSW aggiornati: m={self.hnsw_m}, ef_construct={self.hnsw_ef_construction}")
            except Exception as e:
                logger.warning(f"Impossibile aggiornare i parametri HNSW: {e}")
            
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'inizializzazione di Qdrant: {e}")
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
        if not self.client:
            logger.error("Client non inizializzato")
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
            
            # Prepara i punti da inserire
            points = []
            for i in range(len(embeddings)):
                # Aggiungi il testo ai metadati
                payload = metadatas[i].copy()
                payload["text"] = texts[i]
                
                points.append(rest.PointStruct(
                    id=ids[i],
                    vector=embeddings[i],
                    payload=payload
                ))
            
            # Aggiungi i punti alla collection
            self.client.upsert(
                collection_name=self.collection_name,
                points=points
            )
            
            logger.info(f"Aggiunti {len(embeddings)} vettori a Qdrant")
            return ids
        
        except Exception as e:
            logger.error(f"Errore nell'aggiunta di vettori a Qdrant: {e}")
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
        if not self.client:
            logger.error("Client non inizializzato")
            return []
        
        try:
            # Converti il filtro nel formato Qdrant
            qdrant_filter = None
            if filter:
                qdrant_filter = self._convert_filter(filter)
            
            # Esegui la ricerca
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=k,
                query_filter=qdrant_filter,
                with_payload=True,
                with_vectors=False,
                search_params=rest.SearchParams(
                    hnsw_ef=self.hnsw_ef_search
                )
            )
            
            # Formatta i risultati
            formatted_results = []
            
            for result in results:
                # Estrai il testo dai metadati
                payload = result.payload or {}
                text = payload.pop("text", "")
                
                formatted_results.append({
                    "id": result.id,
                    "text": text,
                    "metadata": payload,
                    "score": result.score,
                    "distance": 1.0 - result.score  # Converti similarità in distanza
                })
            
            logger.info(f"Trovati {len(formatted_results)} risultati in Qdrant")
            return formatted_results
        
        except Exception as e:
            logger.error(f"Errore nella ricerca in Qdrant: {e}")
            return []
    
    def _convert_filter(self, filter: Dict[str, Any]) -> rest.Filter:
        """
        Converte un filtro nel formato Qdrant.
        
        Args:
            filter: Filtro sui metadati
            
        Returns:
            rest.Filter: Filtro nel formato Qdrant
        """
        conditions = []
        
        for key, value in filter.items():
            if isinstance(value, dict):
                # Filtro annidato (non supportato direttamente, lo gestiamo come AND di condizioni)
                nested_conditions = []
                for nested_key, nested_value in value.items():
                    nested_conditions.append(
                        rest.FieldCondition(
                            key=f"{key}.{nested_key}",
                            match=rest.MatchValue(value=nested_value)
                        )
                    )
                if nested_conditions:
                    conditions.append(rest.Filter(must=nested_conditions))
            else:
                # Filtro semplice
                conditions.append(
                    rest.FieldCondition(
                        key=key,
                        match=rest.MatchValue(value=value)
                    )
                )
        
        if len(conditions) == 1:
            return rest.Filter(must=[conditions[0]])
        elif len(conditions) > 1:
            return rest.Filter(must=conditions)
        else:
            return None
    
    def delete(self, ids: List[str]) -> bool:
        """
        Elimina vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da eliminare
            
        Returns:
            bool: True se l'eliminazione è riuscita, False altrimenti
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return False
        
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=rest.PointIdsList(
                    points=ids
                )
            )
            
            logger.info(f"Eliminati {len(ids)} vettori da Qdrant")
            return True
        
        except Exception as e:
            logger.error(f"Errore nell'eliminazione di vettori da Qdrant: {e}")
            return False
    
    def get(self, ids: List[str]) -> List[Dict[str, Any]]:
        """
        Ottiene vettori dal vector store.
        
        Args:
            ids: Lista di ID dei vettori da ottenere
            
        Returns:
            List[Dict[str, Any]]: Lista di vettori
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return []
        
        try:
            results = self.client.retrieve(
                collection_name=self.collection_name,
                ids=ids,
                with_payload=True,
                with_vectors=True
            )
            
            # Formatta i risultati
            formatted_results = []
            
            for result in results:
                # Estrai il testo dai metadati
                payload = result.payload or {}
                text = payload.pop("text", "")
                
                formatted_results.append({
                    "id": result.id,
                    "text": text,
                    "metadata": payload,
                    "embedding": result.vector
                })
            
            logger.info(f"Ottenuti {len(formatted_results)} vettori da Qdrant")
            return formatted_results
        
        except Exception as e:
            logger.error(f"Errore nell'ottenimento di vettori da Qdrant: {e}")
            return []
    
    def count(self) -> int:
        """
        Conta il numero di vettori nel vector store.
        
        Returns:
            int: Numero di vettori
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return 0
        
        try:
            collection_info = self.client.get_collection(self.collection_name)
            count = collection_info.vectors_count or 0
            logger.info(f"Qdrant contiene {count} vettori")
            return count
        
        except Exception as e:
            logger.error(f"Errore nel conteggio dei vettori in Qdrant: {e}")
            return 0
    
    def get_size_mb(self) -> float:
        """
        Ottiene la dimensione del vector store in MB.
        
        Returns:
            float: Dimensione in MB
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return 0.0
        
        try:
            collection_info = self.client.get_collection(self.collection_name)
            
            # Stima la dimensione
            vectors_count = collection_info.vectors_count or 0
            if vectors_count == 0:
                return 0.0
            
            # Stima la dimensione di ogni vettore (dimensione * 4 byte per float32)
            vector_size_bytes = self.dimension * 4
            
            # Stima la dimensione dei metadati (approssimazione)
            metadata_size_bytes = 100  # Approssimazione media
            
            # Dimensione totale stimata
            total_size_bytes = vectors_count * (vector_size_bytes + metadata_size_bytes)
            
            # Converti in MB
            size_mb = total_size_bytes / (1024 * 1024)
            logger.info(f"Dimensione stimata Qdrant: {size_mb:.2f} MB")
            return size_mb
        
        except Exception as e:
            logger.error(f"Errore nel calcolo della dimensione di Qdrant: {e}")
            return 0.0
    
    def persist(self) -> bool:
        """
        Persiste il vector store su disco.
        
        Returns:
            bool: True se il salvataggio è riuscito, False altrimenti
        """
        # Qdrant persiste automaticamente i dati
        # Questo metodo è incluso solo per compatibilità con l'interfaccia
        return True
    
    def load(self) -> bool:
        """
        Carica il vector store da disco.
        
        Returns:
            bool: True se il caricamento è riuscito, False altrimenti
        """
        # Qdrant carica automaticamente i dati all'inizializzazione
        # Questo metodo è incluso solo per compatibilità con l'interfaccia
        return self.initialize(self.dimension or 1024)
    
    def clear(self) -> bool:
        """
        Cancella tutti i vettori dal vector store.
        
        Returns:
            bool: True se la cancellazione è riuscita, False altrimenti
        """
        if not self.client:
            logger.error("Client non inizializzato")
            return False
        
        try:
            # Elimina la collection
            self.client.delete_collection(self.collection_name)
            logger.info(f"Collection eliminata: {self.collection_name}")
            
            # Ricrea la collection
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=rest.VectorParams(
                    size=self.dimension,
                    distance=rest.Distance.COSINE
                ),
                hnsw_config=rest.HnswConfigDiff(
                    m=self.hnsw_m,
                    ef_construct=self.hnsw_ef_construction
                )
            )
            logger.info(f"Collection ricreata: {self.collection_name}")
            
            return True
        
        except Exception as e:
            logger.error(f"Errore nella cancellazione di Qdrant: {e}")
            return False
