#!/usr/bin/env python3
"""
Ingestione completa del corpus nei tre backend vettoriali:
- Chroma, FAISS (Flat e HNSW), Qdrant
- Usa dati reali dal corpus
- Calcola embedding una sola volta
- Misura tempi e dimensioni
"""

import os
import sys
import json
import time
import numpy as np
import requests
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid5, NAMESPACE_URL
import psutil

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    print("AVVISO: FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    print("AVVISO: Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    print("AVVISO: ChromaDB non disponibile. Installa: `pip install chromadb`.")

# Costanti
INGEST_DIR = Path("ingest_test")
CHROMA_DIR = INGEST_DIR / "chroma"
FAISS_DIR = INGEST_DIR / "faiss"
EMBED_CACHE_FILE = INGEST_DIR / "embeddings_cache.npy"
METADATA_CACHE_FILE = INGEST_DIR / "metadata_cache.json"

# Crea directory se non esistono
INGEST_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)
FAISS_DIR.mkdir(exist_ok=True)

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

def load_corpus_data(cfg) -> Tuple[List[str], List[str], List[Dict]]:
    """Carica tutti i documenti dal corpus."""
    print("Caricamento corpus completo...")
    
    corpus_path = cfg.paths.get("corpus_jsonl")
    
    # Carica tutti i documenti
    ids = []
    texts = []
    metadatas = []
    
    with open(corpus_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            doc = json.loads(line)
            doc_id = doc.get("id", f"doc_{i}")
            text = doc.get("text", "")
            metadata = {
                "source": doc.get("source", ""),
                "title": doc.get("title", ""),
                "page": doc.get("page", 0),
                "section": doc.get("section", ""),
                "doc_id": doc_id
            }
            
            ids.append(doc_id)
            texts.append(text)
            metadatas.append(metadata)
    
    print(f"Corpus caricato: {len(ids)} documenti")
    return ids, texts, metadatas

def compute_or_load_embeddings(cfg, texts: List[str]) -> np.ndarray:
    """Calcola o carica gli embedding dal cache."""
    if EMBED_CACHE_FILE.exists() and METADATA_CACHE_FILE.exists():
        print(f"Caricamento embeddings da cache: {EMBED_CACHE_FILE}")
        embeddings = np.load(EMBED_CACHE_FILE)
        
        # Verifica che il numero di embeddings corrisponda al numero di testi
        with open(METADATA_CACHE_FILE, 'r') as f:
            metadata = json.load(f)
        
        if len(metadata.get("ids", [])) == len(texts):
            print(f"Embeddings caricati: {embeddings.shape}")
            return embeddings
        else:
            print("Cache non valida: numero di documenti diverso. Ricalcolo embeddings...")
    
    print(f"Calcolo embeddings per {len(texts)} documenti...")
    t0 = time.perf_counter()
    
    # Calcola embedding con concorrenza aumentata
    cfg.embedding["concurrency"] = 12  # Aumenta concorrenza per sfruttare meglio la GPU
    embedder = Embedder(cfg.embedding, cfg.ollama)
    embeddings = embedder.encode_docs(texts)
    
    t_embed = time.perf_counter() - t0
    print(f"Embeddings calcolati in {t_embed:.2f}s. Dimensione: {embeddings.shape}")
    
    # Salva embeddings in cache
    print(f"Salvataggio embeddings in cache: {EMBED_CACHE_FILE}")
    np.save(EMBED_CACHE_FILE, embeddings)
    
    # Salva metadati in cache
    with open(METADATA_CACHE_FILE, 'w') as f:
        json.dump({
            "timestamp": time.time(),
            "vec_dim": embeddings.shape[1],
            "n_vectors": embeddings.shape[0],
            "t_embed_s": t_embed
        }, f)
    
    return embeddings

def ingest_chroma(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Ingestione in ChromaDB."""
    if not CHROMA_AVAILABLE:
        return {"status": "FAIL", "error": "ChromaDB non disponibile"}
    
    print("\n=== INGEST CHROMA ===")
    collection_name = "ingest_full_corpus"
    
    try:
        # Appiattisci i metadati per Chroma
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
        
        # Inizializza client
        settings = Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(CHROMA_DIR), settings=settings)
        
        # Elimina collection se esiste
        existing = {c.name for c in client.list_collections()}
        if collection_name in existing:
            client.delete_collection(collection_name)
        
        # Crea collection
        collection = client.create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in ChromaDB...")
        t0 = time.perf_counter()
        
        # Inserimento in batch con dimensione ottimizzata
        batch_size = 200  # Aumentato per migliori prestazioni
        for i in range(0, len(ids), batch_size):
            end_idx = min(i + batch_size, len(ids))
            collection.add(
                ids=ids[i:end_idx],
                documents=texts[i:end_idx],
                metadatas=flat_metadatas[i:end_idx],
                embeddings=embeddings[i:end_idx].tolist()
            )
        
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s")
        
        # Calcola dimensione su disco
        size_mb = sum(f.stat().st_size for f in CHROMA_DIR.glob('**/*') if f.is_file()) / (1024 * 1024)
        print(f"Dimensione su disco: {size_mb:.2f} MB")
        
        # Test query
        print("Test query...")
        t0 = time.perf_counter()
        query_results = collection.query(
            query_embeddings=[embeddings[0].tolist()],
            n_results=1
        )
        t_query = time.perf_counter() - t0
        print(f"Query completata in {t_query:.4f}s")
        
        return {
            "status": "OK",
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"CHROMA_INGEST=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "error": str(e)}

def ingest_faiss_flat(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Ingestione in FAISS Flat."""
    if not FAISS_AVAILABLE:
        return {"status": "FAIL", "error": "FAISS non disponibile"}
    
    print("\n=== INGEST FAISS FLAT ===")
    index_path = FAISS_DIR / "ingest_flat.index"
    metadata_path = FAISS_DIR / "ingest_flat_metadata.json"
    
    try:
        # Crea indice
        print("Creazione indice FAISS Flat...")
        index = faiss.IndexFlatIP(embeddings.shape[1])
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in FAISS Flat...")
        t0 = time.perf_counter()
        index.add(embeddings)
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s")
        
        # Salva metadati separatamente
        metadata_store = {
            "ids": ids,
            "texts": texts,
            "metadatas": metadatas
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata_store, f)
        
        # Salva indice
        print(f"Salvataggio indice in {index_path}...")
        faiss.write_index(index, str(index_path))
        
        # Calcola dimensione su disco
        size_mb = (index_path.stat().st_size + metadata_path.stat().st_size) / (1024 * 1024)
        print(f"Dimensione su disco: {size_mb:.2f} MB")
        
        # Test query
        print("Test query...")
        t0 = time.perf_counter()
        D, I = index.search(embeddings[0:1], 1)
        t_query = time.perf_counter() - t0
        print(f"Query completata in {t_query:.4f}s")
        
        return {
            "status": "OK",
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"FAISS_FLAT_INGEST=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "error": str(e)}

def ingest_faiss_hnsw(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Ingestione in FAISS HNSW."""
    if not FAISS_AVAILABLE:
        return {"status": "FAIL", "error": "FAISS non disponibile"}
    
    print("\n=== INGEST FAISS HNSW ===")
    index_path = FAISS_DIR / "ingest_hnsw.index"
    metadata_path = FAISS_DIR / "ingest_hnsw_metadata.json"
    
    try:
        # Crea indice HNSW
        print("Creazione indice FAISS HNSW...")
        index = faiss.IndexHNSWFlat(embeddings.shape[1], 32)  # M=32
        index.hnsw.efConstruction = 200
        index.hnsw.efSearch = 64
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in FAISS HNSW...")
        t0 = time.perf_counter()
        index.add(embeddings)
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s")
        
        # Salva metadati separatamente
        metadata_store = {
            "ids": ids,
            "texts": texts,
            "metadatas": metadatas
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata_store, f)
        
        # Salva indice
        print(f"Salvataggio indice in {index_path}...")
        faiss.write_index(index, str(index_path))
        
        # Calcola dimensione su disco
        size_mb = (index_path.stat().st_size + metadata_path.stat().st_size) / (1024 * 1024)
        print(f"Dimensione su disco: {size_mb:.2f} MB")
        
        # Test query
        print("Test query...")
        t0 = time.perf_counter()
        D, I = index.search(embeddings[0:1], 1)
        t_query = time.perf_counter() - t0
        print(f"Query completata in {t_query:.4f}s")
        
        return {
            "status": "OK",
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"FAISS_HNSW_INGEST=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "error": str(e)}

def ingest_qdrant(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Ingestione in Qdrant."""
    if not QDRANT_AVAILABLE:
        return {"status": "FAIL", "error": "Qdrant client non disponibile"}
    
    print("\n=== INGEST QDRANT ===")
    collection_name = "ingest_full_corpus"
    
    try:
        # Inizializza client
        client = QdrantClient(url="http://localhost", port=6333)
        
        # Verifica healthcheck
        try:
            response = requests.get("http://localhost:6333/healthz")
            if response.status_code != 200 or "healthz check passed" not in response.text:
                raise ValueError(f"Qdrant healthcheck fallito: {response.text}")
        except Exception as e:
            raise ValueError(f"Errore durante healthcheck Qdrant: {str(e)}")
        
        # Elimina collection se esiste
        try:
            client.delete_collection(collection_name=collection_name)
        except Exception:
            pass
        
        # Crea collection
        print("Creazione collection Qdrant...")
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=embeddings.shape[1],
                distance=Distance.COSINE,
                hnsw_config=HnswConfigDiff(
                    m=16,
                    ef_construct=200,
                )
            )
        )
        
        # Prepara punti con UUID deterministici
        print(f"Preparazione {len(ids)} documenti per Qdrant...")
        points = []
        for i, doc_id in enumerate(ids):
            # Crea UUID deterministico da doc_id
            qid = str(uuid5(NAMESPACE_URL, str(doc_id)))
            
            payload = {"text": texts[i]}
            payload.update(metadatas[i])
            
            points.append({
                "id": qid,
                "vector": embeddings[i].astype(float).tolist(),
                "payload": payload
            })
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in Qdrant...")
        t0 = time.perf_counter()
        
        # Inserimento in batch con dimensione ottimizzata
        batch_size = 250  # Aumentato per migliori prestazioni
        for i in range(0, len(points), batch_size):
            end_idx = min(i + batch_size, len(points))
            client.upsert(collection_name=collection_name, points=points[i:end_idx])
        
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s")
        
        # Test query
        print("Test query...")
        t0 = time.perf_counter()
        search_results = client.search(
            collection_name=collection_name,
            query_vector=embeddings[0].astype(float).tolist(),
            limit=1
        )
        t_query = time.perf_counter() - t0
        print(f"Query completata in {t_query:.4f}s")
        
        return {
            "status": "OK",
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": "N/A"  # Non accessibile direttamente
        }
    
    except Exception as e:
        print(f"QDRANT_INGEST=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "error": str(e)}

def main():
    """Esegue l'ingestione completa del corpus nei tre backend."""
    print("=== INGESTIONE COMPLETA CORPUS ===")
    
    results = {
        "timestamp": time.time(),
        "backends": {},
        "system_info": {
            "cpu_count": os.cpu_count(),
            "memory_gb": psutil.virtual_memory().total / (1024**3),
            "python_version": sys.version
        }
    }
    
    # Funzione per rendere serializzabile il dizionario
    def make_json_serializable(obj):
        if isinstance(obj, dict):
            return {k: make_json_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [make_json_serializable(item) for item in obj]
        elif isinstance(obj, (bool, int, float, str, type(None))):
            return obj
        else:
            return str(obj)
    
    # Carica configurazione
    cfg = load_config('fast')
    
    # Carica corpus
    ids, texts, metadatas = load_corpus_data(cfg)
    
    # Calcola o carica embeddings
    embeddings = compute_or_load_embeddings(cfg, texts)
    
    # Ingestione in ChromaDB
    chroma_results = ingest_chroma(ids, texts, metadatas, embeddings)
    results["backends"]["chroma"] = chroma_results
    
    # Ingestione in FAISS Flat
    faiss_flat_results = ingest_faiss_flat(ids, texts, metadatas, embeddings)
    results["backends"]["faiss_flat"] = faiss_flat_results
    
    # Ingestione in FAISS HNSW
    faiss_hnsw_results = ingest_faiss_hnsw(ids, texts, metadatas, embeddings)
    results["backends"]["faiss_hnsw"] = faiss_hnsw_results
    
    # Ingestione in Qdrant
    qdrant_results = ingest_qdrant(ids, texts, metadatas, embeddings)
    results["backends"]["qdrant"] = qdrant_results
    
    # Genera report
    print("\n=== INGEST_SUMMARY ===")
    print(f"{'Backend':<12} | {'OK/FAIL':<7} | {'vec_dim':<7} | {'n_vectors':<9} | {'t_upsert_s':<10} | {'size_disk_mb':<12} | {'t_query_s':<10}")
    print("-" * 100)
    
    def print_row(backend, status, vec_dim, n_vectors, t_upsert_s, size_disk_mb, t_query_s):
        print(f"{backend:<12} | {status:<7} | {vec_dim:<7} | {n_vectors:<9} | {t_upsert_s:<10.2f} | {size_disk_mb:<12} | {t_query_s:<10.4f}")
    
    print_row(
        "chroma", 
        "OK" if chroma_results.get("status") == "OK" else "FAIL",
        chroma_results.get("vec_dim", "N/A"),
        chroma_results.get("n_vectors", "N/A"),
        chroma_results.get("t_upsert_s", 0),
        f"{chroma_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(chroma_results.get('size_disk_mb'), (int, float)) else "N/A",
        chroma_results.get("t_query_s", 0)
    )
    
    print_row(
        "faiss_flat", 
        "OK" if faiss_flat_results.get("status") == "OK" else "FAIL",
        faiss_flat_results.get("vec_dim", "N/A"),
        faiss_flat_results.get("n_vectors", "N/A"),
        faiss_flat_results.get("t_upsert_s", 0),
        f"{faiss_flat_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(faiss_flat_results.get('size_disk_mb'), (int, float)) else "N/A",
        faiss_flat_results.get("t_query_s", 0)
    )
    
    print_row(
        "faiss_hnsw", 
        "OK" if faiss_hnsw_results.get("status") == "OK" else "FAIL",
        faiss_hnsw_results.get("vec_dim", "N/A"),
        faiss_hnsw_results.get("n_vectors", "N/A"),
        faiss_hnsw_results.get("t_upsert_s", 0),
        f"{faiss_hnsw_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(faiss_hnsw_results.get('size_disk_mb'), (int, float)) else "N/A",
        faiss_hnsw_results.get("t_query_s", 0)
    )
    
    print_row(
        "qdrant", 
        "OK" if qdrant_results.get("status") == "OK" else "FAIL",
        qdrant_results.get("vec_dim", "N/A"),
        qdrant_results.get("n_vectors", "N/A"),
        qdrant_results.get("t_upsert_s", 0),
        qdrant_results.get("size_disk_mb", "N/A"),
        qdrant_results.get("t_query_s", 0)
    )
    
    # Rendi i risultati serializzabili JSON
    serializable_results = make_json_serializable(results)
    
    # Salva risultati
    with open(INGEST_DIR / "ingest_results.json", "w") as f:
        json.dump(serializable_results, f, indent=2)
    
    print(f"\nRisultati salvati in {INGEST_DIR / 'ingest_results.json'}")
    
    # Verifica se tutti i test sono passati
    all_ok = (
        chroma_results.get("status") == "OK" and
        faiss_flat_results.get("status") == "OK" and
        faiss_hnsw_results.get("status") == "OK" and
        qdrant_results.get("status") == "OK"
    )
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
