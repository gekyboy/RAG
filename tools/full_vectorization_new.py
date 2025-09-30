#!/usr/bin/env python3
"""
Vettorializzazione completa di tutti i PDF locali.
- Usa bge-m3:latest (Ollama) per l'embedding
- Popola tre backend in parallelo: FAISS-HNSW, Qdrant, Chroma
- Schema metadati uniforme per tutti i backend
- Supporta parametri HNSW ottimizzati per ciascun backend
"""

import os
import sys
import json
import time
import logging
import argparse
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid4, uuid5, NAMESPACE_URL
import concurrent.futures

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.pdf_ingest import build_corpus

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("AVVISO: FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff, PointStruct, SearchParams
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    logger.warning("AVVISO: Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("AVVISO: ChromaDB non disponibile. Installa: `pip install chromadb`.")

# Costanti
DEFAULT_PERSIST_ROOT = "bench_opt"
DEFAULT_EMBEDDING_MODEL = "bge-m3:latest"
DEFAULT_BATCH_SIZE = 64
DEFAULT_CONCURRENCY = 4

# Collezioni/indici
CHROMA_COLLECTION = "bench_mid_m3_chroma"
FAISS_HNSW_INDEX = "bench_mid_m3_faiss_hnsw"
QDRANT_COLLECTION = "bench_mid_m3_qdrant"

# Parametri HNSW
DEFAULT_HNSW_M = 32
DEFAULT_HNSW_EFC = 200
DEFAULT_HNSW_EFS = 64

def normalize_vector(vector: np.ndarray) -> np.ndarray:
    """Normalizza un vettore (L2)."""
    norm = np.linalg.norm(vector)
    if norm > 0:
        return vector / norm
    return vector

def normalize_batch(vectors: np.ndarray) -> np.ndarray:
    """Normalizza un batch di vettori (L2)."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    # Evita divisione per zero
    norms[norms == 0] = 1.0
    return vectors / norms

def load_corpus_data(pdf_dir: str, corpus_jsonl_path: str, reindex: bool = False) -> Tuple[List[str], List[str], List[Dict]]:
    """
    Carica o crea il corpus dei documenti.
    
    Args:
        pdf_dir: Directory contenente i PDF
        corpus_jsonl_path: Path del file corpus JSONL
        reindex: Se True, forza la ricreazione del corpus
        
    Returns:
        Tuple di (ids, texts, metadatas)
    """
    corpus_path = Path(corpus_jsonl_path)

    if corpus_path.exists() and not reindex:
        logger.info(f"Caricamento corpus da cache: {corpus_path}")
        ids = []
        texts = []
        metadatas = []
        with open(corpus_path, 'r', encoding='utf-8') as f:
            for line in f:
                doc = json.loads(line)
                ids.append(doc["id"])
                texts.append(doc["text"])
                metadatas.append(doc["metadata"])
        logger.info(f"Corpus caricato: {len(ids)} documenti")
        return ids, texts, metadatas
    else:
        logger.info(f"Creazione corpus da PDF in {pdf_dir}...")
        corpus_start_time = time.perf_counter()
        
        # Configurazione per build_corpus
        ingest_cfg = {
            "chunk_size": 600,
            "chunk_overlap": 150,
            "ocr_scanned_pdfs": False,
            "parent_child": {
                "enabled": True
            }
        }
        
        splitter_cfg = {
            "mode": "smart",
            "params": {
                "chunk_size_base": 600,
                "overlap_default": 150,
                "overlap_if_table_or_numbers": 200,
                "overlap_if_plain": 100
            }
        }
        
        metadata_cfg = {
            "enabled": True
        }
        
        # Aggiungi le configurazioni specifiche nel dizionario ingest_cfg
        ingest_cfg["splitter"] = splitter_cfg
        ingest_cfg["metadata"] = metadata_cfg
        
        corpus_docs = build_corpus(
            pdf_dir=pdf_dir,
            corpus_jsonl=str(corpus_path),
            ingest_cfg=ingest_cfg,
            use_ocr=ingest_cfg.get("ocr_scanned_pdfs", False)
        )
        corpus_end_time = time.perf_counter()
        logger.info(f"Corpus creato: {len(corpus_docs)} chunk in {corpus_end_time - corpus_start_time:.2f}s")

        ids = [doc["id"] for doc in corpus_docs]
        texts = [doc["text"] for doc in corpus_docs]
        metadatas = [doc["metadata"] for doc in corpus_docs]
        
        # Assicurati che i metadati contengano i campi richiesti
        for i, meta in enumerate(metadatas):
            if "source" not in meta and "source_file" in meta:
                meta["source"] = os.path.basename(meta["source_file"])
            
            if "page" not in meta and "page_number" in meta:
                meta["page"] = str(meta["page_number"])
            
            if "doc_id" not in meta:
                meta["doc_id"] = ids[i]
        
        return ids, texts, metadatas

def compute_embeddings(embedder: Embedder, texts: List[str], 
                       cache_file: Optional[str] = None, 
                       normalize: bool = True) -> np.ndarray:
    """
    Calcola gli embedding per i testi forniti.
    
    Args:
        embedder: Istanza di Embedder
        texts: Lista di testi da trasformare in embedding
        cache_file: Se specificato, salva/carica gli embedding da questo file
        normalize: Se True, normalizza i vettori
        
    Returns:
        Array numpy di embedding
    """
    if cache_file and os.path.exists(cache_file):
        logger.info(f"Caricamento embeddings da cache: {cache_file}")
        embeddings = np.load(cache_file)
        if len(embeddings) != len(texts):
            logger.warning(f"ATTENZIONE: Numero di embedding ({len(embeddings)}) diverso dal numero di documenti ({len(texts)})")
            # Usa solo i primi N embedding, dove N è il minimo tra len(embeddings) e len(texts)
            min_len = min(len(embeddings), len(texts))
            embeddings = embeddings[:min_len]
        return embeddings
    
    logger.info(f"Calcolo embeddings per {len(texts)} documenti...")
    t0 = time.perf_counter()
    
    batch_size = DEFAULT_BATCH_SIZE
    all_embeddings = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=DEFAULT_CONCURRENCY) as executor:
        future_to_batch = {
            executor.submit(embedder.encode_docs, texts[i:i + batch_size]): i 
            for i in range(0, len(texts), batch_size)
        }
        
        for future in concurrent.futures.as_completed(future_to_batch):
            i = future_to_batch[future]
            batch_texts = texts[i:i + batch_size]
            try:
                batch_embeddings = future.result()
                if normalize:
                    batch_embeddings = normalize_batch(batch_embeddings)
                all_embeddings.append(batch_embeddings)
                logger.info(f"Batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1} completato")
            except Exception as e:
                logger.error(f"Errore nel calcolo degli embedding per il batch {i//batch_size + 1}: {e}")
                # Inserisci embedding vuoti per mantenere l'allineamento
                dummy_embeddings = np.zeros((len(batch_texts), embedder.get_dimension()))
                all_embeddings.append(dummy_embeddings)
    
    # Concatena tutti gli embedding
    embeddings = np.vstack(all_embeddings) if all_embeddings else np.array([])
    
    t_embed = time.perf_counter() - t0
    logger.info(f"Embeddings calcolati in {t_embed:.2f}s. Dimensione: {embeddings.shape}")
    
    # Salva in cache se specificato
    if cache_file:
        os.makedirs(os.path.dirname(os.path.abspath(cache_file)), exist_ok=True)
        logger.info(f"Salvataggio embeddings in cache: {cache_file}")
        np.save(cache_file, embeddings)
    
    return embeddings

class ChromaVectorStore:
    """Wrapper per ChromaDB."""
    
    def __init__(self, persist_dir: str, collection_name: str, hnsw_m: int = DEFAULT_HNSW_M,
                 hnsw_efc: int = DEFAULT_HNSW_EFC, hnsw_efs: int = DEFAULT_HNSW_EFS):
        """
        Inizializza ChromaDB.
        
        Args:
            persist_dir: Directory di persistenza
            collection_name: Nome della collezione
            hnsw_m: Parametro M per HNSW
            hnsw_efc: Parametro efConstruction per HNSW
            hnsw_efs: Parametro efSearch per HNSW
        """
        if not CHROMA_AVAILABLE:
            raise ImportError("ChromaDB non disponibile")
        
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.hnsw_m = hnsw_m
        self.hnsw_efc = hnsw_efc
        self.hnsw_efs = hnsw_efs
        self.client = None
        self.collection = None
    
    def initialize(self, recreate: bool = False) -> None:
        """
        Inizializza la connessione e la collezione.
        
        Args:
            recreate: Se True, ricrea la collezione se esiste
        """
        logger.info(f"Inizializzazione ChromaDB in {self.persist_dir}")
        
        # Crea directory se non esiste
        os.makedirs(self.persist_dir, exist_ok=True)
        
        # Inizializza client con telemetry disabilitata
        settings = Settings(anonymized_telemetry=False)
        self.client = chromadb.PersistentClient(path=self.persist_dir, settings=settings)
        
        # Elimina collezione se richiesto
        if recreate:
            try:
                self.client.delete_collection(name=self.collection_name)
                logger.info(f"Collection ChromaDB '{self.collection_name}' eliminata")
            except Exception as e:
                logger.info(f"Collection '{self.collection_name}' non trovata o impossibile eliminare: {e}")
        
        # Crea collezione con parametri HNSW ottimizzati
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "hnsw:space": "cosine",
                "hnsw:M": self.hnsw_m,
                "hnsw:construction_ef": self.hnsw_efc,
                "hnsw:search_ef": self.hnsw_efs
            }
        )
        logger.info(f"Collection ChromaDB '{self.collection_name}' inizializzata con HNSW: M={self.hnsw_m}, construction_ef={self.hnsw_efc}, search_ef={self.hnsw_efs}")
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], 
            embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti alla collezione.
        
        Args:
            ids: Lista di ID
            texts: Lista di testi
            metadatas: Lista di metadati
            embeddings: Array numpy di embedding
            
        Returns:
            Tempo di inserimento in secondi
        """
        if self.collection is None:
            raise ValueError("ChromaDB non inizializzato")
        
        t0 = time.perf_counter()
        
        # Converti embedding in liste
        embeddings_list = embeddings.tolist()
        
        # ChromaDB non supporta dizionari annidati nei metadati, appiattiscili
        flattened_metadatas = []
        for meta in metadatas:
            flat_meta = {}
            for key, value in meta.items():
                # Se è un dizionario, appiattiscilo con prefisso
                if isinstance(value, dict):
                    for sub_key, sub_value in value.items():
                        if sub_value is not None:  # Skip None values
                            if isinstance(sub_value, (str, int, float, bool)):
                                flat_meta[f"{key}_{sub_key}"] = sub_value
                            else:
                                flat_meta[f"{key}_{sub_key}"] = str(sub_value)
                # ChromaDB accetta solo tipi primitivi (str, int, float, bool) - None NON è supportato
                elif isinstance(value, (str, int, float, bool)):
                    flat_meta[key] = value
                elif value is not None:  # Skip None values
                    # Converti altri tipi in stringa
                    flat_meta[key] = str(value)
            flattened_metadatas.append(flat_meta)
        
        # Batch insert
        batch_size = 500  # Ottimizzato per ChromaDB
        for i in range(0, len(ids), batch_size):
            end_idx = min(i + batch_size, len(ids))
            self.collection.add(
                ids=ids[i:end_idx],
                documents=texts[i:end_idx],
                metadatas=flattened_metadatas[i:end_idx],
                embeddings=embeddings_list[i:end_idx]
            )
            logger.debug(f"Aggiunti {end_idx - i} documenti a ChromaDB ({i+1}-{end_idx} di {len(ids)})")
        
        t_upsert = time.perf_counter() - t0
        logger.info(f"Inserimento ChromaDB completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        
        return t_upsert
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue una ricerca vettoriale.
        
        Args:
            query_vector: Vettore di query
            top_k: Numero di risultati da restituire
            
        Returns:
            Tuple di (tempo di ricerca in secondi, lista di risultati)
        """
        if self.collection is None:
            raise ValueError("ChromaDB non inizializzato")
        
        t0 = time.perf_counter()
        
        results = self.collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=top_k,
            include=['documents', 'metadatas', 'distances']
        )
        
        t_search = time.perf_counter() - t0
        
        hits = []
        if results and results['documents']:
            for i in range(len(results['documents'][0])):
                hit = {
                    "text": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "score": float(results['distances'][0][i])
                }
                hits.append(hit)
        
        logger.debug(f"Ricerca ChromaDB completata in {t_search:.4f}s, trovati {len(hits)} risultati")
        
        return t_search, hits
    
    def get_size_mb(self) -> float:
        """
        Calcola la dimensione su disco in MB.
        
        Returns:
            Dimensione in MB
        """
        size_bytes = 0
        for root, _, files in os.walk(self.persist_dir):
            for file in files:
                file_path = os.path.join(root, file)
                size_bytes += os.path.getsize(file_path)
        
        return size_bytes / (1024 * 1024)
    
    def close(self) -> None:
        """Chiude la connessione."""
        logger.info("Chiusura connessione ChromaDB")
        self.client = None
        self.collection = None

class FaissHnswStore:
    """Wrapper per FAISS HNSW."""
    
    def __init__(self, persist_dir: str, index_name: str, dim: int, 
                 hnsw_m: int = DEFAULT_HNSW_M, hnsw_efc: int = DEFAULT_HNSW_EFC, 
                 hnsw_efs: int = DEFAULT_HNSW_EFS):
        """
        Inizializza FAISS HNSW.
        
        Args:
            persist_dir: Directory di persistenza
            index_name: Nome dell'indice
            dim: Dimensione dei vettori
            hnsw_m: Parametro M per HNSW
            hnsw_efc: Parametro efConstruction per HNSW
            hnsw_efs: Parametro efSearch per HNSW
        """
        if not FAISS_AVAILABLE:
            raise ImportError("FAISS non disponibile")
        
        self.persist_dir = persist_dir
        self.index_name = index_name
        self.dim = dim
        self.hnsw_m = hnsw_m
        self.hnsw_efc = hnsw_efc
        self.hnsw_efs = hnsw_efs
        self.index = None
        self.doc_map = []  # Lista di dizionari {id, text, metadata}
        
        self.index_path = os.path.join(self.persist_dir, f"{self.index_name}.index")
        self.docmap_path = os.path.join(self.persist_dir, f"{self.index_name}_docmap.json")
    
    def initialize(self, recreate: bool = False) -> None:
        """
        Inizializza l'indice FAISS.
        
        Args:
            recreate: Se True, ricrea l'indice se esiste
        """
        logger.info(f"Inizializzazione FAISS HNSW in {self.persist_dir}")
        
        # Crea directory se non esiste
        os.makedirs(self.persist_dir, exist_ok=True)
        
        if recreate:
            # Rimuovi indice e docmap esistenti
            if os.path.exists(self.index_path):
                os.remove(self.index_path)
                logger.info(f"Indice FAISS rimosso: {self.index_path}")
            if os.path.exists(self.docmap_path):
                os.remove(self.docmap_path)
                logger.info(f"Docmap FAISS rimossa: {self.docmap_path}")
            
            # Crea nuovo indice
            self._create_index()
        else:
            # Carica indice esistente se presente
            if os.path.exists(self.index_path) and os.path.exists(self.docmap_path):
                self.index = faiss.read_index(self.index_path)
                with open(self.docmap_path, 'r', encoding='utf-8') as f:
                    self.doc_map = json.load(f)
                logger.info(f"Indice FAISS caricato: {self.index_path} con {len(self.doc_map)} documenti")
            else:
                # Crea nuovo indice se non esiste
                logger.info("Indice FAISS non trovato, creazione nuovo indice")
                self._create_index()
    
    def _create_index(self) -> None:
        """Crea un nuovo indice HNSW."""
        # Crea indice HNSW con parametri ottimizzati
        self.index = faiss.IndexHNSWFlat(self.dim, self.hnsw_m, faiss.METRIC_INNER_PRODUCT)
        self.index.hnsw.efConstruction = self.hnsw_efc
        self.index.hnsw.efSearch = self.hnsw_efs
        self.doc_map = []
        
        logger.info(f"Indice FAISS HNSW creato: dim={self.dim}, M={self.hnsw_m}, efConstruction={self.hnsw_efc}, efSearch={self.hnsw_efs}")
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], 
            embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti all'indice.
        
        Args:
            ids: Lista di ID
            texts: Lista di testi
            metadatas: Lista di metadati
            embeddings: Array numpy di embedding
            
        Returns:
            Tempo di inserimento in secondi
        """
        if self.index is None:
            raise ValueError("FAISS non inizializzato")
        
        t0 = time.perf_counter()
        
        # Assicurati che gli embedding siano float32
        embeddings = embeddings.astype(np.float32)
        
        # Aggiungi vettori all'indice
        self.index.add(embeddings)
        
        # Aggiorna doc_map
        for i, doc_id in enumerate(ids):
            self.doc_map.append({
                "id": doc_id,
                "text": texts[i],
                "metadata": metadatas[i]
            })
        
        # Salva indice e doc_map
        faiss.write_index(self.index, self.index_path)
        with open(self.docmap_path, 'w', encoding='utf-8') as f:
            json.dump(self.doc_map, f, ensure_ascii=False)
        
        t_upsert = time.perf_counter() - t0
        logger.info(f"Inserimento FAISS completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        logger.info(f"Indice FAISS salvato: {self.index_path}")
        
        return t_upsert
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue una ricerca vettoriale.
        
        Args:
            query_vector: Vettore di query
            top_k: Numero di risultati da restituire
            
        Returns:
            Tuple di (tempo di ricerca in secondi, lista di risultati)
        """
        if self.index is None:
            raise ValueError("FAISS non inizializzato")
        
        t0 = time.perf_counter()
        
        # Assicurati che il vettore di query sia float32 e 2D
        query_vector = query_vector.astype(np.float32).reshape(1, -1)
        
        # Esegui la ricerca
        distances, indices = self.index.search(query_vector, top_k)
        
        t_search = time.perf_counter() - t0
        
        hits = []
        for i, idx in enumerate(indices[0]):
            if idx == -1:  # Indice non valido
                continue
            doc = self.doc_map[idx]
            hit = {
                "text": doc["text"],
                "metadata": doc["metadata"],
                "score": float(distances[0][i])
            }
            hits.append(hit)
        
        logger.debug(f"Ricerca FAISS completata in {t_search:.4f}s, trovati {len(hits)} risultati")
        
        return t_search, hits
    
    def get_size_mb(self) -> float:
        """
        Calcola la dimensione su disco in MB.
        
        Returns:
            Dimensione in MB
        """
        if not os.path.exists(self.index_path) or not os.path.exists(self.docmap_path):
            return 0.0
        
        index_size = os.path.getsize(self.index_path)
        docmap_size = os.path.getsize(self.docmap_path)
        
        return (index_size + docmap_size) / (1024 * 1024)
    
    def close(self) -> None:
        """Chiude l'indice."""
        logger.info("Chiusura indice FAISS")
        self.index = None
        self.doc_map = []

class QdrantStore:
    """Wrapper per Qdrant."""
    
    def __init__(self, collection_name: str, host: str = "localhost", port: int = 6333,
                 hnsw_m: int = DEFAULT_HNSW_M, hnsw_efc: int = DEFAULT_HNSW_EFC, 
                 hnsw_efs: int = DEFAULT_HNSW_EFS):
        """
        Inizializza Qdrant.
        
        Args:
            collection_name: Nome della collezione
            host: Host del server Qdrant
            port: Porta del server Qdrant
            hnsw_m: Parametro M per HNSW
            hnsw_efc: Parametro efConstruction per HNSW
            hnsw_efs: Parametro efSearch per HNSW
        """
        if not QDRANT_AVAILABLE:
            raise ImportError("Qdrant client non disponibile")
        
        self.collection_name = collection_name
        self.host = host
        self.port = port
        self.hnsw_m = hnsw_m
        self.hnsw_efc = hnsw_efc
        self.hnsw_efs = hnsw_efs
        self.client = None
        self.dim = 0  # Sarà impostata durante l'inizializzazione
    
    def initialize(self, dim: int, recreate: bool = False) -> None:
        """
        Inizializza la connessione e la collezione.
        
        Args:
            dim: Dimensione dei vettori
            recreate: Se True, ricrea la collezione se esiste
        """
        logger.info(f"Inizializzazione Qdrant su {self.host}:{self.port}")
        
        self.dim = dim
        self.client = QdrantClient(host=self.host, port=self.port)
        
        # Controllo connessione
        try:
            self.client.get_collections()
            logger.info("Connessione a Qdrant stabilita")
        except Exception as e:
            raise ConnectionError(f"Impossibile connettersi a Qdrant: {e}")
        
        # Elimina collezione se richiesto
        if recreate:
            try:
                self.client.delete_collection(collection_name=self.collection_name)
                logger.info(f"Collection Qdrant '{self.collection_name}' eliminata")
            except Exception as e:
                logger.info(f"Collection '{self.collection_name}' non trovata o impossibile eliminare: {e}")
        
        # Controlla se la collezione esiste
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name not in collection_names:
            # Crea collezione con parametri HNSW ottimizzati
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=dim,
                    distance=Distance.COSINE,  # Cosine è ottimale per vettori normalizzati
                ),
                hnsw_config=HnswConfigDiff(
                    m=self.hnsw_m,
                    ef_construct=self.hnsw_efc,
                )
            )
            
            # Nota: Il parametro efSearch viene utilizzato solo a runtime
            # Non è necessario configurarlo durante la creazione della collezione
            # Verrà utilizzato nelle query di ricerca
            
            # Crea indici per i payload per filtri veloci
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="page",
                field_schema="integer"
            )
            
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="source",
                field_schema="keyword"
            )
            
            logger.info(f"Collection Qdrant '{self.collection_name}' creata con HNSW: M={self.hnsw_m}, efConstruction={self.hnsw_efc}, efSearch={self.hnsw_efs}")
        else:
            logger.info(f"Collection Qdrant '{self.collection_name}' già esistente")
    
    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], 
            embeddings: np.ndarray) -> float:
        """
        Aggiunge documenti alla collezione.
        
        Args:
            ids: Lista di ID
            texts: Lista di testi
            metadatas: Lista di metadati
            embeddings: Array numpy di embedding
            
        Returns:
            Tempo di inserimento in secondi
        """
        if self.client is None:
            raise ValueError("Qdrant non inizializzato")
        
        t0 = time.perf_counter()
        
        # Prepara i punti
        points = []
        for i, doc_id in enumerate(ids):
            # Crea UUID deterministico basato sull'ID del documento
            point_id = uuid5(NAMESPACE_URL, doc_id)
            
            # Prepara payload con testo e metadati
            payload = {
                "text": texts[i],
                **metadatas[i]  # Includi tutti i metadati
            }
            
            # Converti le pagine in interi per ottimizzare i filtri
            if "page" in payload and isinstance(payload["page"], str):
                try:
                    payload["page"] = int(payload["page"])
                except ValueError:
                    pass  # Mantieni come stringa se non è un numero
            
            # Crea punto
            point = PointStruct(
                id=str(point_id),
                vector=embeddings[i].tolist(),
                payload=payload
            )
            points.append(point)
        
        # Batch insert
        batch_size = 250  # Ottimizzato per Qdrant
        for i in range(0, len(points), batch_size):
            end_idx = min(i + batch_size, len(points))
            self.client.upsert(
                collection_name=self.collection_name,
                points=points[i:end_idx]
            )
            logger.debug(f"Aggiunti {end_idx - i} documenti a Qdrant ({i+1}-{end_idx} di {len(ids)})")
        
        t_upsert = time.perf_counter() - t0
        logger.info(f"Inserimento Qdrant completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        
        return t_upsert
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        """
        Esegue una ricerca vettoriale.
        
        Args:
            query_vector: Vettore di query
            top_k: Numero di risultati da restituire
            
        Returns:
            Tuple di (tempo di ricerca in secondi, lista di risultati)
        """
        if self.client is None:
            raise ValueError("Qdrant non inizializzato")
        
        t0 = time.perf_counter()
        
        # Imposta efSearch a runtime nelle search_params
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector.tolist(),
            limit=top_k,
            with_payload=True,
            search_params={"hnsw_ef": self.hnsw_efs}  # Utilizzo come dizionario
        )
        
        t_search = time.perf_counter() - t0
        
        hits = []
        for hit in results:
            payload = hit.payload
            text = payload.pop("text", "")  # Estrai il testo dal payload
            
            hit_data = {
                "text": text,
                "metadata": payload,  # Il resto del payload va nei metadati
                "score": hit.score
            }
            hits.append(hit_data)
        
        logger.debug(f"Ricerca Qdrant completata in {t_search:.4f}s, trovati {len(hits)} risultati")
        
        return t_search, hits
    
    def get_size_mb(self) -> float:
        """
        Stima la dimensione della collezione in MB.
        
        Returns:
            Dimensione stimata in MB (approssimativa)
        """
        if self.client is None:
            return 0.0
        
        try:
            info = self.client.get_collection(collection_name=self.collection_name)
            # Verifica che vectors_count non sia None
            vectors_count = info.vectors_count or 0
            
            # Stima approssimativa basata sui punti e dimensione vettori
            vectors_size = vectors_count * self.dim * 4  # float32 = 4 bytes
            # Stima per payload (testo + metadati)
            payload_size = vectors_count * 500  # ~500 bytes per documento in media
            
            total_size = (vectors_size + payload_size) / (1024 * 1024)
            return total_size
        except Exception as e:
            logger.warning(f"Impossibile ottenere dimensione Qdrant: {e}")
            return 0.0
    
    def close(self) -> None:
        """Chiude la connessione."""
        logger.info("Chiusura connessione Qdrant")
        if self.client:
            self.client = None

def main():
    """Funzione principale per la vettorializzazione completa."""
    parser = argparse.ArgumentParser(
        description="Vettorializzazione completa dei PDF per RAG su tre backend vettoriali."
    )
    parser.add_argument(
        "--pdf-dir", 
        default="data/pdfs", 
        help="Directory contenente i file PDF (default: %(default)s)"
    )
    parser.add_argument(
        "--corpus-jsonl", 
        default="data/corpus.smart.quality.jsonl", 
        help="Path del file corpus JSONL (default: %(default)s)"
    )
    parser.add_argument(
        "--persist-dir", 
        default=DEFAULT_PERSIST_ROOT, 
        help="Directory di persistenza (default: %(default)s)"
    )
    parser.add_argument(
        "--embedding-model", 
        default=DEFAULT_EMBEDDING_MODEL, 
        help="Modello di embedding Ollama (default: %(default)s)"
    )
    parser.add_argument(
        "--batch-size", 
        type=int, 
        default=DEFAULT_BATCH_SIZE,
        help="Dimensione batch per embedding (default: %(default)s)"
    )
    parser.add_argument(
        "--concurrency", 
        type=int, 
        default=DEFAULT_CONCURRENCY,
        help="Numero di thread concorrenti (default: %(default)s)"
    )
    parser.add_argument(
        "--recreate", 
        action="store_true",
        help="Ricrea indici/collezioni esistenti"
    )
    parser.add_argument(
        "--reindex", 
        action="store_true",
        help="Rigenera corpus da PDF ignorando cache"
    )
    parser.add_argument(
        "--backends", 
        default="all",
        choices=["all", "chroma", "faiss", "qdrant"],
        help="Backend da utilizzare: all, chroma, faiss, qdrant (default: %(default)s)"
    )
    parser.add_argument(
        "--log-level", 
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Livello di logging (default: %(default)s)"
    )
    parser.add_argument(
        "--hnsw-m", 
        type=int, 
        default=DEFAULT_HNSW_M,
        help=f"Parametro HNSW M (default: {DEFAULT_HNSW_M})"
    )
    parser.add_argument(
        "--hnsw-efc", 
        type=int, 
        default=DEFAULT_HNSW_EFC,
        help=f"Parametro HNSW efConstruction (default: {DEFAULT_HNSW_EFC})"
    )
    parser.add_argument(
        "--hnsw-efs", 
        type=int, 
        default=DEFAULT_HNSW_EFS,
        help=f"Parametro HNSW efSearch (default: {DEFAULT_HNSW_EFS})"
    )
    parser.add_argument(
        "--qdrant-host", 
        default="localhost",
        help="Host del server Qdrant (default: %(default)s)"
    )
    parser.add_argument(
        "--qdrant-port", 
        type=int, 
        default=6333,
        help="Porta del server Qdrant (default: %(default)s)"
    )
    parser.add_argument(
        "--cache-embeddings", 
        action="store_true",
        help="Salva/carica embeddings da file cache"
    )
    
    args = parser.parse_args()
    
    # Configura logging
    logging.getLogger().setLevel(getattr(logging, args.log_level))
    
    # Crea directory di persistenza se non esiste
    os.makedirs(args.persist_dir, exist_ok=True)
    
    try:
        # Step 1: Carica o crea corpus
        logger.info(f"=== STEP 1: Caricamento corpus da {args.pdf_dir} ===")
        ids, texts, metadatas = load_corpus_data(args.pdf_dir, args.corpus_jsonl, args.reindex)
        logger.info(f"Corpus caricato: {len(ids)} documenti")
        
        # Step 2: Calcola embeddings
        logger.info(f"=== STEP 2: Calcolo embeddings con {args.embedding_model} ===")
        config = load_config("rag_local/config.smart.quality.yaml")  # Carica config base
        
        # Sovrascrivi parametri di configurazione con argomenti CLI
        config.embedding["model_name"] = args.embedding_model
        config.embedding["concurrency"] = args.concurrency
        
        # Inizializza embedder con gli attributi dell'oggetto AppConfig
        embedder = Embedder(config.embedding, config.ollama)
        
        # Calcola o carica embeddings
        cache_file = None
        if args.cache_embeddings:
            cache_file = os.path.join(args.persist_dir, f"{os.path.basename(args.corpus_jsonl)}.embeddings.npy")
        
        embeddings = compute_embeddings(
            embedder=embedder, 
            texts=texts, 
            cache_file=cache_file,
            normalize=True
        )
        
        if embeddings.shape[0] != len(ids):
            logger.error(f"Numero di embedding ({embeddings.shape[0]}) diverso dal numero di documenti ({len(ids)})")
            sys.exit(1)
        
        # Step 3: Popola backend vettoriali
        logger.info(f"=== STEP 3: Popolazione backend vettoriali ===")
        
        # Inizializza oggetti di backend in base alla selezione
        stores = []
        
        # ChromaDB
        if args.backends in ["all", "chroma"]:
            if CHROMA_AVAILABLE:
                try:
                    chroma_dir = os.path.join(args.persist_dir, "chroma")
                    chroma_store = ChromaVectorStore(
                        persist_dir=chroma_dir,
                        collection_name=CHROMA_COLLECTION,
                        hnsw_m=args.hnsw_m,
                        hnsw_efc=args.hnsw_efc,
                        hnsw_efs=args.hnsw_efs
                    )
                    chroma_store.initialize(recreate=args.recreate)
                    stores.append(("ChromaDB", chroma_store))
                except Exception as e:
                    logger.error(f"Errore inizializzazione ChromaDB: {e}")
            else:
                logger.warning("ChromaDB non disponibile, saltato")
        
        # FAISS-HNSW
        if args.backends in ["all", "faiss"]:
            if FAISS_AVAILABLE:
                try:
                    faiss_dir = os.path.join(args.persist_dir, "faiss")
                    faiss_store = FaissHnswStore(
                        persist_dir=faiss_dir,
                        index_name=FAISS_HNSW_INDEX,
                        dim=embeddings.shape[1],
                        hnsw_m=args.hnsw_m,
                        hnsw_efc=args.hnsw_efc,
                        hnsw_efs=args.hnsw_efs
                    )
                    faiss_store.initialize(recreate=args.recreate)
                    stores.append(("FAISS-HNSW", faiss_store))
                except Exception as e:
                    logger.error(f"Errore inizializzazione FAISS: {e}")
            else:
                logger.warning("FAISS non disponibile, saltato")
        
        # Qdrant
        if args.backends in ["all", "qdrant"]:
            if QDRANT_AVAILABLE:
                try:
                    qdrant_store = QdrantStore(
                        collection_name=QDRANT_COLLECTION,
                        host=args.qdrant_host,
                        port=args.qdrant_port,
                        hnsw_m=args.hnsw_m,
                        hnsw_efc=args.hnsw_efc,
                        hnsw_efs=args.hnsw_efs
                    )
                    qdrant_store.initialize(dim=embeddings.shape[1], recreate=args.recreate)
                    stores.append(("Qdrant", qdrant_store))
                except Exception as e:
                    logger.error(f"Errore inizializzazione Qdrant: {e}")
            else:
                logger.warning("Qdrant client non disponibile, saltato")
        
        if not stores:
            logger.error("Nessun backend vettoriale inizializzato")
            sys.exit(1)
        
        # Popola i backend
        for name, store in stores:
            logger.info(f"Popolamento {name}...")
            try:
                insert_time = store.add(ids, texts, metadatas, embeddings)
                logger.info(f"{name}: inseriti {len(ids)} documenti in {insert_time:.2f}s")
                
                # Stima dimensione
                size_mb = store.get_size_mb()
                logger.info(f"{name}: dimensione stimata {size_mb:.2f} MB")
            except Exception as e:
                logger.error(f"Errore durante popolazione {name}: {e}")
        
        # Step 4: Pulizia
        logger.info("=== STEP 4: Pulizia ===")
        for name, store in stores:
            try:
                store.close()
            except Exception as e:
                logger.warning(f"Errore durante chiusura {name}: {e}")
        
        logger.info("=== Vettorializzazione completata con successo ===")
    except Exception as e:
        logger.error(f"Errore durante la vettorializzazione: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()