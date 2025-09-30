#!/usr/bin/env python3
"""
Implementazione ottimizzata dei backend vettoriali per benchmark RAG.

Implementa:
- Chroma con HNSW ottimizzato (M=32, construction_ef=200, search_ef=64)
- FAISS con HNSW ottimizzato (M=32, efConstruction=200, efSearch=64)
- Qdrant con HNSW ottimizzato (m=32, ef_construct=200, ef=64)

Normalizza i vettori per garantire che cosine = inner product.
"""

import os
import json
import time
import uuid
import logging
import numpy as np
from typing import Dict, List, Tuple, Optional, Any, Union
import chromadb
import faiss
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff, SearchParams

# Import configurazione
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.bench_config import BACKEND_CONFIG, EMBEDDING_CONFIG

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Costanti
BATCH_SIZE = 200

class ChromaBenchStore:
    """Wrapper Chroma ottimizzato con HNSW."""
    
    def __init__(self, persist_dir: str = None, collection_name: str = None, recreate: bool = True):
        """
        Inizializza client Chroma persistente con parametri HNSW ottimizzati.
        
        Args:
            persist_dir: Directory per la persistenza
            collection_name: Nome della collection
            recreate: Se True, ricrea la collection se esiste
        """
        self.name = "chroma"
        self.persist_dir = persist_dir or BACKEND_CONFIG["chroma"]["persist_dir"]
        self.collection_name = collection_name or BACKEND_CONFIG["chroma"]["collection_name"]
        
        # Crea directory se non esiste
        os.makedirs(self.persist_dir, exist_ok=True)
        
        # Inizializza client persistente
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        
        # Parametri HNSW ottimizzati
        hnsw_params = {
            "hnsw:space": BACKEND_CONFIG["chroma"]["hnsw_space"],
            "hnsw:M": BACKEND_CONFIG["chroma"]["hnsw_M"],
            "hnsw:construction_ef": BACKEND_CONFIG["chroma"]["hnsw_construction_ef"],
            "hnsw:search_ef": BACKEND_CONFIG["chroma"]["hnsw_search_ef"]
        }
        
        # Ricrea o recupera collection
        if recreate:
            try:
                self.client.delete_collection(name=self.collection_name)
                logger.info(f"Collection {self.collection_name} eliminata")
            except Exception:
                pass
                
        # Crea collection con parametri HNSW ottimizzati
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata=hnsw_params
        )
        logger.info(f"Collection {self.collection_name} creata con parametri HNSW: {hnsw_params}")
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti a Chroma in batch.
        
        Args:
            ids: Lista di ID documenti
            texts: Lista di testi documenti
            metadatas: Lista di metadati documenti
            embeddings: Matrice di embeddings (normalizzati)
            
        Returns:
            Tempo di inserimento in secondi
        """
        start_time = time.time()
        
        # Flatten metadata per Chroma (no nested dict)
        flat_metadatas = []
        for meta in metadatas:
            flat_meta = {}
            for k, v in meta.items():
                if isinstance(v, dict):
                    for sub_k, sub_v in v.items():
                        flat_meta[f"{k}_{sub_k}"] = sub_v
                else:
                    flat_meta[k] = v
            flat_metadatas.append(flat_meta)
        
        # Inserimento in batch
        for i in range(0, len(ids), BATCH_SIZE):
            batch_ids = ids[i:i+BATCH_SIZE]
            batch_texts = texts[i:i+BATCH_SIZE]
            batch_metadatas = flat_metadatas[i:i+BATCH_SIZE]
            batch_embeddings = embeddings[i:i+BATCH_SIZE].tolist()
            
            self.collection.add(
                ids=batch_ids,
                documents=batch_texts,
                metadatas=batch_metadatas,
                embeddings=batch_embeddings
            )
            
        # Flush alla fine
        self.client.persist()
        
        elapsed = time.time() - start_time
        logger.info(f"Chroma: inseriti {len(ids)} documenti in {elapsed:.2f}s ({len(ids)/elapsed:.1f} doc/s)")
        return elapsed
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue ricerca vettoriale.
        
        Args:
            query_vector: Vettore query (normalizzato)
            top_k: Numero di risultati
            
        Returns:
            Tuple di (tempo_ricerca, risultati)
        """
        start_time = time.time()
        
        results = self.collection.query(
            query_embeddings=query_vector.tolist(),
            n_results=top_k,
            include=["documents", "metadatas", "distances"]
        )
        
        elapsed = time.time() - start_time
        
        # Formatta risultati
        hits = []
        for i in range(len(results["ids"][0])):
            hits.append({
                "id": results["ids"][0][i],
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "score": 1.0 - results["distances"][0][i]  # Converti distanza in similarità
            })
            
        return elapsed, hits


class FaissBenchStore:
    """Wrapper FAISS ottimizzato con HNSW."""
    
    def __init__(self, persist_dir: str = None, collection_name: str = None, recreate: bool = True):
        """
        Inizializza FAISS con HNSW ottimizzato.
        
        Args:
            persist_dir: Directory per la persistenza
            collection_name: Nome della collection/indice
            recreate: Se True, ricrea l'indice se esiste
        """
        self.name = "faiss_hnsw"
        self.persist_dir = persist_dir or BACKEND_CONFIG["faiss"]["persist_dir"]
        self.collection_name = collection_name or BACKEND_CONFIG["faiss"]["collection_name"]
        self.index = None
        self.docstore = {}  # Mapping da indice a documento
        
        # Crea directory se non esiste
        os.makedirs(self.persist_dir, exist_ok=True)
        
        # Paths per indice e docstore
        self.index_path = os.path.join(self.persist_dir, f"{self.collection_name}.index")
        self.docstore_path = os.path.join(self.persist_dir, f"{self.collection_name}_docmap.json")
        
        # Se recreate=False e indice esiste, caricalo
        if not recreate and os.path.exists(self.index_path) and os.path.exists(self.docstore_path):
            self._load()
    
    def _create_index(self, dim: int):
        """
        Crea indice HNSW ottimizzato.
        
        Args:
            dim: Dimensionalità dei vettori
        """
        # Parametri HNSW ottimizzati
        M = BACKEND_CONFIG["faiss"]["M"]
        ef_construction = BACKEND_CONFIG["faiss"]["efConstruction"]
        ef_search = BACKEND_CONFIG["faiss"]["efSearch"]
        
        # Crea indice HNSW con inner product (su vettori normalizzati = cosine)
        index = faiss.IndexHNSWFlat(dim, M, faiss.METRIC_INNER_PRODUCT)
        index.hnsw.efConstruction = ef_construction
        index.hnsw.efSearch = ef_search
        
        logger.info(f"Creato indice FAISS HNSW: M={M}, efConstruction={ef_construction}, efSearch={ef_search}, dim={dim}")
        return index
    
    def _load(self):
        """Carica indice e docstore da disco."""
        self.index = faiss.read_index(self.index_path)
        with open(self.docstore_path, 'r') as f:
            self.docstore = json.load(f)
        logger.info(f"Caricato indice FAISS da {self.index_path} con {self.index.ntotal} vettori")
    
    def _save(self):
        """Salva indice e docstore su disco."""
        if self.index is not None:
            faiss.write_index(self.index, self.index_path)
            with open(self.docstore_path, 'w') as f:
                json.dump(self.docstore, f)
            logger.info(f"Salvato indice FAISS in {self.index_path} con {self.index.ntotal} vettori")
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti a FAISS.
        
        Args:
            ids: Lista di ID documenti
            texts: Lista di testi documenti
            metadatas: Lista di metadati documenti
            embeddings: Matrice di embeddings (normalizzati)
            
        Returns:
            Tempo di inserimento in secondi
        """
        start_time = time.time()
        
        # Crea indice se non esiste
        if self.index is None:
            self.index = self._create_index(embeddings.shape[1])
        
        # Assicura che embeddings siano float32 (richiesto da FAISS)
        embeddings = embeddings.astype(np.float32)
        
        # Aggiungi all'indice
        self.index.add(embeddings)
        
        # Aggiorna docstore
        base_idx = len(self.docstore)
        for i, (doc_id, text, metadata) in enumerate(zip(ids, texts, metadatas)):
            idx = base_idx + i
            self.docstore[str(idx)] = {
                "id": doc_id,
                "text": text,
                "metadata": metadata
            }
        
        # Salva su disco
        self._save()
        
        elapsed = time.time() - start_time
        logger.info(f"FAISS: inseriti {len(ids)} documenti in {elapsed:.2f}s ({len(ids)/elapsed:.1f} doc/s)")
        return elapsed
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue ricerca vettoriale.
        
        Args:
            query_vector: Vettore query (normalizzato)
            top_k: Numero di risultati
            
        Returns:
            Tuple di (tempo_ricerca, risultati)
        """
        if self.index is None:
            logger.error("Indice FAISS non inizializzato")
            return 0.0, []
        
        start_time = time.time()
        
        # Assicura che query_vector sia float32 e shape corretta
        query_vector = query_vector.astype(np.float32).reshape(1, -1)
        
        # Esegui ricerca
        distances, indices = self.index.search(query_vector, top_k)
        
        elapsed = time.time() - start_time
        
        # Formatta risultati
        hits = []
        for i, idx in enumerate(indices[0]):
            if idx < 0 or str(idx) not in self.docstore:
                continue
                
            doc = self.docstore[str(idx)]
            hits.append({
                "id": doc["id"],
                "text": doc["text"],
                "metadata": doc["metadata"],
                "score": float(distances[0][i])  # Inner product è già similarità
            })
            
        return elapsed, hits


class QdrantBenchStore:
    """Wrapper Qdrant ottimizzato con HNSW."""
    
    def __init__(self, host: str = None, port: int = None, 
                 collection_name: str = None, recreate: bool = True):
        """
        Inizializza client Qdrant con parametri HNSW ottimizzati.
        
        Args:
            host: Host Qdrant
            port: Porta Qdrant
            collection_name: Nome della collection
            recreate: Se True, ricrea la collection se esiste
        """
        self.name = "qdrant"
        self.host = host or BACKEND_CONFIG["qdrant"]["host"]
        self.port = port or BACKEND_CONFIG["qdrant"]["port"]
        self.collection_name = collection_name or BACKEND_CONFIG["qdrant"]["collection_name"]
        
        # Inizializza client
        self.client = QdrantClient(host=self.host, port=self.port)
        
        # Ricrea collection se richiesto
        if recreate:
            try:
                self.client.delete_collection(collection_name=self.collection_name)
                logger.info(f"Collection {self.collection_name} eliminata")
            except Exception:
                pass
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti a Qdrant in batch.
        
        Args:
            ids: Lista di ID documenti
            texts: Lista di testi documenti
            metadatas: Lista di metadati documenti
            embeddings: Matrice di embeddings (normalizzati)
            
        Returns:
            Tempo di inserimento in secondi
        """
        start_time = time.time()
        
        # Crea collection se non esiste
        vector_size = embeddings.shape[1]
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name not in collection_names:
            # Parametri HNSW ottimizzati
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                ),
                hnsw_config=HnswConfigDiff(
                    m=BACKEND_CONFIG["qdrant"]["m"],
                    ef_construct=BACKEND_CONFIG["qdrant"]["ef_construct"]
                )
            )
            logger.info(f"Collection {self.collection_name} creata con parametri HNSW ottimizzati")
        
        # Prepara punti per upsert
        points = []
        for i, (doc_id, text, metadata, embedding) in enumerate(zip(ids, texts, metadatas, embeddings)):
            # Usa UUID per ID Qdrant (evita problemi con stringhe arbitrarie)
            point_id = str(uuid.uuid4())
            
            # Aggiungi source_file ai metadati se non presente
            if "source_file" not in metadata and "pdf_file" in metadata:
                metadata["source_file"] = metadata["pdf_file"]
                
            # Payload con testo e metadati
            payload = {
                "text": text,
                "id": doc_id,
                **metadata
            }
            
            points.append(rest.PointStruct(
                id=point_id,
                vector=embedding.tolist(),
                payload=payload
            ))
            
            # Upsert in batch
            if len(points) >= BATCH_SIZE or i == len(ids) - 1:
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points
                )
                points = []
        
        elapsed = time.time() - start_time
        logger.info(f"Qdrant: inseriti {len(ids)} documenti in {elapsed:.2f}s ({len(ids)/elapsed:.1f} doc/s)")
        return elapsed
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue ricerca vettoriale.
        
        Args:
            query_vector: Vettore query (normalizzato)
            top_k: Numero di risultati
            
        Returns:
            Tuple di (tempo_ricerca, risultati)
        """
        start_time = time.time()
        
        try:
            # Parametri di ricerca ottimizzati
            search_params = SearchParams(
                hnsw_ef=BACKEND_CONFIG["qdrant"]["ef_search"]
            )
            
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector.tolist(),
                limit=top_k,
                search_params=search_params
            )
            
            # Formatta risultati
            hits = []
            for res in results:
                metadata = {k: v for k, v in res.payload.items() if k != "text"}
                hits.append({
                    "id": res.payload.get("id"),
                    "text": res.payload.get("text"),
                    "metadata": metadata,
                    "score": res.score
                })
                
        except Exception as e:
            logger.error(f"Errore durante la ricerca Qdrant: {e}")
            return 0.0, []
            
        elapsed = time.time() - start_time
        return elapsed, hits


def compute_embeddings(texts: List[str], model_name: str = None) -> np.ndarray:
    """
    Calcola embeddings usando Ollama.
    
    Args:
        texts: Lista di testi
        model_name: Nome del modello Ollama
        
    Returns:
        Matrice di embeddings normalizzati
    """
    import requests
    import time
    from concurrent.futures import ThreadPoolExecutor
    
    model = model_name or EMBEDDING_CONFIG["model"]
    host = EMBEDDING_CONFIG["ollama_host"]
    port = EMBEDDING_CONFIG["ollama_port"]
    concurrency = EMBEDDING_CONFIG["concurrency"]
    retries = EMBEDDING_CONFIG["retries"]
    retry_delay = EMBEDDING_CONFIG["retry_delay"]
    
    def embed_text(text: str) -> np.ndarray:
        """Calcola embedding per un singolo testo."""
        for attempt in range(retries):
            try:
                response = requests.post(
                    f"{host}:{port}/api/embeddings",
                    json={"model": model, "prompt": text}
                )
                response.raise_for_status()
                embedding = np.array(response.json()["embedding"], dtype=np.float32)
                
                # Normalizza il vettore (L2)
                norm = np.linalg.norm(embedding)
                if norm > 0:
                    embedding = embedding / norm
                    
                return embedding
                
            except Exception as e:
                if attempt < retries - 1:
                    logger.warning(f"Tentativo {attempt+1} fallito: {e}. Riprovo tra {retry_delay}s...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    logger.error(f"Errore embedding testo: {e}")
                    raise
    
    # Calcola embeddings in parallelo
    logger.info(f"Calcolo embeddings per {len(texts)} testi con {model}...")
    embeddings = []
    
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        embeddings = list(executor.map(embed_text, texts))
    
    # Converti in array numpy
    embeddings_array = np.array(embeddings, dtype=np.float32)
    logger.info(f"Embeddings calcolati: shape={embeddings_array.shape}")
    
    return embeddings_array


def load_corpus(corpus_path: str) -> Tuple[List[str], List[str], List[Dict], List[str]]:
    """
    Carica corpus da file JSONL.
    
    Args:
        corpus_path: Path al file corpus JSONL
        
    Returns:
        Tuple di (ids, texts, metadatas, sources)
    """
    ids = []
    texts = []
    metadatas = []
    sources = []
    
    with open(corpus_path, 'r', encoding='utf-8') as f:
        for line in f:
            doc = json.loads(line)
            ids.append(doc.get("id", str(uuid.uuid4())))
            texts.append(doc.get("text", ""))
            
            # Estrai metadati
            metadata = doc.get("metadata", {})
            if not metadata and "source" in doc:
                # Compatibilità con vecchio formato
                metadata = {"source": doc["source"]}
                
            # Assicura presenza di metadati minimi
            if "pdf_file" not in metadata and "source" in metadata:
                source = doc.get("source", "")
                if isinstance(source, str) and source.endswith(".pdf"):
                    metadata["pdf_file"] = os.path.basename(source)
                    
            metadatas.append(metadata)
            sources.append(doc.get("source", ""))
    
    logger.info(f"Caricato corpus da {corpus_path}: {len(ids)} documenti")
    return ids, texts, metadatas, sources


if __name__ == "__main__":
    import argparse
    from bench_config import get_paths_from_config
    
    parser = argparse.ArgumentParser(description="Benchmark ottimizzato per backend vettoriali")
    parser.add_argument("--recreate", action="store_true", help="Ricrea indici se esistono")
    parser.add_argument("--skip-backends", type=str, default="", help="Backend da saltare (chroma,faiss,qdrant)")
    
    args = parser.parse_args()
    
    # Ottieni paths da configurazione
    paths = get_paths_from_config()
    corpus_path = paths["corpus_jsonl"]
    
    # Carica corpus
    ids, texts, metadatas, sources = load_corpus(corpus_path)
    
    # Calcola embeddings (normalizzati)
    embeddings = compute_embeddings(texts)
    
    # Salva embeddings per riuso
    os.makedirs("bench_opt", exist_ok=True)
    np.save(os.path.join("bench_opt", "embeddings_bge_m3.npy"), embeddings)
    with open(os.path.join("bench_opt", "embeddings_bge_m3.json"), 'w') as f:
        json.dump({"ids": ids, "shape": embeddings.shape}, f)
    
    # Lista backend da saltare
    skip_backends = [b.strip() for b in args.skip_backends.split(",") if b.strip()]
    
    # Benchmark Chroma
    if "chroma" not in skip_backends:
        try:
            chroma_store = ChromaBenchStore(recreate=args.recreate)
            t_chroma = chroma_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"Chroma: {t_chroma:.2f}s ({len(ids)/t_chroma:.1f} doc/s)")
            
            # Test ricerca
            query_vec = np.random.randn(embeddings.shape[1])
            query_vec = query_vec / np.linalg.norm(query_vec)
            t_search, hits = chroma_store.search(query_vec, top_k=10)
            logger.info(f"Chroma search: {t_search*1000:.2f}ms, {len(hits)} hits")
            
        except Exception as e:
            logger.error(f"Errore Chroma: {e}")
    
    # Benchmark FAISS
    if "faiss" not in skip_backends:
        try:
            faiss_store = FaissBenchStore(recreate=args.recreate)
            t_faiss = faiss_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"FAISS: {t_faiss:.2f}s ({len(ids)/t_faiss:.1f} doc/s)")
            
            # Test ricerca
            query_vec = np.random.randn(embeddings.shape[1])
            query_vec = query_vec / np.linalg.norm(query_vec)
            t_search, hits = faiss_store.search(query_vec, top_k=10)
            logger.info(f"FAISS search: {t_search*1000:.2f}ms, {len(hits)} hits")
            
        except Exception as e:
            logger.error(f"Errore FAISS: {e}")
    
    # Benchmark Qdrant
    if "qdrant" not in skip_backends:
        try:
            qdrant_store = QdrantBenchStore(recreate=args.recreate)
            t_qdrant = qdrant_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"Qdrant: {t_qdrant:.2f}s ({len(ids)/t_qdrant:.1f} doc/s)")
            
            # Test ricerca
            query_vec = np.random.randn(embeddings.shape[1])
            query_vec = query_vec / np.linalg.norm(query_vec)
            t_search, hits = qdrant_store.search(query_vec, top_k=10)
            logger.info(f"Qdrant search: {t_search*1000:.2f}ms, {len(hits)} hits")
            
        except Exception as e:
            logger.error(f"Errore Qdrant: {e}")
