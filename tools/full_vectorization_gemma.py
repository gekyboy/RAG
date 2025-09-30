#!/usr/bin/env python3
"""
Vettorializzazione completa di tutti i PDF locali usando EmbeddingGemma.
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

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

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
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff, PointStruct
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

def normalize_batch(vectors: np.ndarray) -> np.ndarray:
    """Normalizza un batch di vettori (L2)."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    # Evita divisione per zero
    norms[norms == 0] = 1.0
    return vectors / norms

def load_corpus_data(corpus_jsonl: str) -> Tuple[List[str], List[str], List[Dict]]:
    """
    Carica il corpus già creato.
    """
    corpus_path = Path(corpus_jsonl)
    
    if not corpus_path.exists():
        raise FileNotFoundError(f"Corpus non trovato: {corpus_path}")
    
    ids = []
    texts = []
    metadatas = []
    
    logger.info(f"Caricamento corpus da: {corpus_path}")
    with open(corpus_path, 'r', encoding='utf-8') as f:
        for line in f:
            doc = json.loads(line)
            ids.append(doc["id"])
            texts.append(doc["text"])
            metadatas.append(doc["metadata"])
    
    logger.info(f"Corpus caricato: {len(ids)} documenti")
    return ids, texts, metadatas

def compute_embeddings(embedder: Embedder, texts: List[str], 
                       cache_file: Optional[str] = None, 
                       batch_size: int = 32,
                       normalize: bool = True) -> np.ndarray:
    """
    Calcola gli embedding per i testi forniti.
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
    
    logger.info(f"Calcolo embeddings per {len(texts)} documenti con EmbeddingGemma...")
    t0 = time.perf_counter()
    
    embeddings = []
    
    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i+batch_size]
        logger.info(f"Elaborazione batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}...")
        
        batch_embeddings = embedder.encode_docs(batch_texts)
        if normalize:
            batch_embeddings = normalize_batch(batch_embeddings)
        
        embeddings.append(batch_embeddings)
    
    # Concatena tutti gli embedding
    all_embeddings = np.vstack(embeddings) if embeddings else np.array([])
    
    t_embed = time.perf_counter() - t0
    logger.info(f"Embeddings calcolati in {t_embed:.2f}s. Dimensione: {all_embeddings.shape}")
    
    # Salva in cache se specificato
    if cache_file:
        os.makedirs(os.path.dirname(os.path.abspath(cache_file)), exist_ok=True)
        logger.info(f"Salvataggio embeddings in cache: {cache_file}")
        np.save(cache_file, all_embeddings)
    
    return all_embeddings

def vectorize_chroma(output_dir: str, collection_name: str, ids: List[str], texts: List[str], 
                    metadatas: List[Dict], embeddings: np.ndarray, 
                    hnsw_m: int = 16, hnsw_efc: int = 100, hnsw_efs: int = 50) -> None:
    """Vettorializza usando ChromaDB."""
    if not CHROMA_AVAILABLE:
        logger.error("ChromaDB non disponibile")
        return
    
    logger.info(f"Inizializzazione ChromaDB in {output_dir}")
    os.makedirs(output_dir, exist_ok=True)
    
    # Inizializza client con telemetry disabilitata
    settings = Settings(anonymized_telemetry=False)
    client = chromadb.PersistentClient(path=output_dir, settings=settings)
    
    # Elimina collezione se esiste
    try:
        client.delete_collection(name=collection_name)
        logger.info(f"Collection ChromaDB '{collection_name}' eliminata")
    except:
        pass
    
    # Crea collezione con parametri HNSW ottimizzati
    collection = client.create_collection(
            name=collection_name,
        metadata={
            "hnsw:space": "cosine",
            "hnsw:M": hnsw_m,
            "hnsw:construction_ef": hnsw_efc,
            "hnsw:search_ef": hnsw_efs
        }
    )
    logger.info(f"Collection ChromaDB '{collection_name}' creata con parametri HNSW: M={hnsw_m}, efConstruction={hnsw_efc}, efSearch={hnsw_efs}")
    
    # Prepara i metadati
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
    
    # Converti embedding in liste
    embeddings_list = embeddings.tolist()
    
    # Inserisci in batch
    batch_size = 500
    t0 = time.perf_counter()
    
    for i in range(0, len(ids), batch_size):
        end_idx = min(i + batch_size, len(ids))
        collection.add(
            ids=ids[i:end_idx],
            documents=texts[i:end_idx],
            metadatas=flattened_metadatas[i:end_idx],
            embeddings=embeddings_list[i:end_idx]
        )
        logger.info(f"Aggiunti {end_idx - i} documenti a ChromaDB ({i+1}-{end_idx} di {len(ids)})")
    
    t_upsert = time.perf_counter() - t0
    logger.info(f"Inserimento ChromaDB completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")

def vectorize_faiss(output_dir: str, index_name: str, ids: List[str], texts: List[str], 
                   metadatas: List[Dict], embeddings: np.ndarray,
                   hnsw_m: int = 16, hnsw_efc: int = 100, hnsw_efs: int = 40) -> None:
    """Vettorializza usando FAISS-HNSW."""
    if not FAISS_AVAILABLE:
        logger.error("FAISS non disponibile")
        return
    
    logger.info(f"Inizializzazione FAISS-HNSW in {output_dir}")
    os.makedirs(output_dir, exist_ok=True)
    
    dim = embeddings.shape[1]
    logger.info(f"Creazione indice HNSW con dimensione {dim}")
        
        # Crea indice HNSW
    index = faiss.IndexHNSWFlat(dim, hnsw_m, faiss.METRIC_INNER_PRODUCT)
    index.hnsw.efConstruction = hnsw_efc
    index.hnsw.efSearch = hnsw_efs
    
    # Assicura che gli embedding siano normalizzati e float32
    embeddings = embeddings.astype(np.float32)
    
    # Aggiungi vettori all'indice
    t0 = time.perf_counter()
    index.add(embeddings)
    
    # Prepara doc_map per mappare indici a documenti
    doc_map = []
    for i, doc_id in enumerate(ids):
        doc_map.append({
            "id": doc_id,
            "text": texts[i],
            "metadata": metadatas[i]
        })
    
    # Salva indice e doc_map
    index_path = os.path.join(output_dir, f"{index_name}.index")
    docmap_path = os.path.join(output_dir, f"{index_name}_docmap.json")
    
    faiss.write_index(index, index_path)
    with open(docmap_path, 'w', encoding='utf-8') as f:
        json.dump(doc_map, f, ensure_ascii=False)
    
    t_save = time.perf_counter() - t0
    logger.info(f"Indice FAISS salvato: {index_path}")
    logger.info(f"Inserimento e salvataggio FAISS completato in {t_save:.2f}s")

def vectorize_qdrant(collection_name: str, ids: List[str], texts: List[str], 
                    metadatas: List[Dict], embeddings: np.ndarray,
                    host: str = "localhost", port: int = 6333,
                    hnsw_m: int = 16, hnsw_efc: int = 100, hnsw_efs: int = 50) -> None:
    """Vettorializza usando Qdrant."""
    if not QDRANT_AVAILABLE:
        logger.error("Qdrant client non disponibile")
        return
    
    logger.info(f"Inizializzazione Qdrant su {host}:{port}")
    
    client = QdrantClient(host=host, port=port)
        
        # Elimina collezione se esiste
        try:
        client.delete_collection(collection_name=collection_name)
        logger.info(f"Collection Qdrant '{collection_name}' eliminata")
    except:
        pass
    
    dim = embeddings.shape[1]
    
    # Crea collezione
    client.create_collection(
            collection_name=collection_name,
        vectors_config=VectorParams(
            size=dim,
            distance=Distance.COSINE,
        ),
        hnsw_config=HnswConfigDiff(
            m=hnsw_m,
            ef_construct=hnsw_efc,
        )
    )
    
    # Crea indici per payload
    client.create_payload_index(
        collection_name=collection_name,
        field_name="page",
        field_schema="integer"
    )
    
    client.create_payload_index(
                    collection_name=collection_name,
        field_name="source",
        field_schema="keyword"
    )
    
    logger.info(f"Collection Qdrant '{collection_name}' creata con HNSW: M={hnsw_m}, efConstruction={hnsw_efc}")
    
    # Inserisci in batch
    batch_size = 250
    t0 = time.perf_counter()
    
    for i in range(0, len(ids), batch_size):
        end_idx = min(i + batch_size, len(ids))
        
        batch_points = []
        for j in range(i, end_idx):
            # Prepara payload
            payload = {
                "text": texts[j],
                **metadatas[j]
            }
            
            # Converti page in intero se possibile
            if "page" in payload and isinstance(payload["page"], str):
                try:
                    payload["page"] = int(payload["page"])
                except:
                    pass
            
            point = PointStruct(
                id=str(j),
                vector=embeddings[j].tolist(),
                payload=payload
            )
            batch_points.append(point)
        
        client.upsert(
            collection_name=collection_name,
            points=batch_points
        )
        logger.info(f"Aggiunti {len(batch_points)} documenti a Qdrant ({i+1}-{end_idx} di {len(ids)})")
    
    t_upsert = time.perf_counter() - t0
    logger.info(f"Inserimento Qdrant completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")

def main():
    """Funzione principale per la vettorializzazione."""
    parser = argparse.ArgumentParser(
        description="Vettorializzazione con EmbeddingGemma per i backend ChromaDB, FAISS-HNSW o Qdrant."
    )
    parser.add_argument(
        "--corpus", 
        required=True,
        help="File corpus JSONL"
    )
    parser.add_argument(
        "--output-dir", 
        default="bench_opt/gemma_vectors",
        help="Directory di output (default: bench_opt/gemma_vectors)"
    )
    parser.add_argument(
        "--backend", 
        required=True,
        choices=["chroma", "faiss", "qdrant"],
        help="Backend da utilizzare"
    )
    parser.add_argument(
        "--collection", 
        required=True,
        help="Nome della collection o dell'indice"
    )
    parser.add_argument(
        "--cache", 
        default=None,
        help="File di cache per gli embedding (default: None)"
    )
    parser.add_argument(
        "--batch-size", 
        type=int,
        default=32,
        help="Dimensione batch per gli embedding (default: 32)"
    )
    parser.add_argument(
        "--qdrant-host", 
        default="localhost",
        help="Host Qdrant (default: localhost)"
    )
    parser.add_argument(
        "--qdrant-port", 
        type=int,
        default=6333,
        help="Porta Qdrant (default: 6333)"
    )
    parser.add_argument(
        "--hnsw-m", 
        type=int,
        default=16,
        help="Parametro HNSW M (default: 16)"
    )
    parser.add_argument(
        "--hnsw-ef-construction", 
        type=int,
        default=100,
        help="Parametro HNSW efConstruction (default: 100)"
    )
    parser.add_argument(
        "--hnsw-ef-search", 
        type=int,
        default=50,
        help="Parametro HNSW efSearch (default: 50)"
    )
    
    args = parser.parse_args()
    
    # Carica corpus
    ids, texts, metadatas = load_corpus_data(args.corpus)
    
    # Carica configurazione
    config = load_config("rag_local/config.high_chroma_gemma.yaml")
    embedder = Embedder(config.embedding, config.ollama)
    
    # Calcola embeddings
    embeddings = compute_embeddings(
        embedder=embedder,
        texts=texts,
        cache_file=args.cache,
        batch_size=args.batch_size,
        normalize=True
    )
    
    # Vettorializza
    if args.backend == "chroma":
        vectorize_chroma(
            output_dir=args.output_dir,
            collection_name=args.collection,
            ids=ids,
            texts=texts,
            metadatas=metadatas,
            embeddings=embeddings,
            hnsw_m=args.hnsw_m,
            hnsw_efc=args.hnsw_ef_construction,
            hnsw_efs=args.hnsw_ef_search
        )
    elif args.backend == "faiss":
        vectorize_faiss(
            output_dir=args.output_dir,
            index_name=args.collection,
            ids=ids,
            texts=texts,
            metadatas=metadatas,
            embeddings=embeddings,
            hnsw_m=args.hnsw_m,
            hnsw_efc=args.hnsw_ef_construction,
            hnsw_efs=args.hnsw_ef_search
        )
    elif args.backend == "qdrant":
        vectorize_qdrant(
        collection_name=args.collection,
            ids=ids,
            texts=texts,
            metadatas=metadatas,
            embeddings=embeddings,
            host=args.qdrant_host,
            port=args.qdrant_port,
            hnsw_m=args.hnsw_m,
            hnsw_efc=args.hnsw_ef_construction,
            hnsw_efs=args.hnsw_ef_search
        )
    else:
        logger.error(f"Backend non supportato: {args.backend}")
        sys.exit(1)
    
    logger.info("Vettorializzazione completata con successo!")

if __name__ == "__main__":
    main()