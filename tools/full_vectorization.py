#!/usr/bin/env python3
"""
Vettorializzazione completa di tutti i PDF sul corpus reale.
- Usa bge-m3:latest (Ollama) per l'embedding
- Popola tre backend in parallelo: Chroma, FAISS (Flat + HNSW), Qdrant
- Schema metadati uniforme per tutti i backend
- Una sola passata di embedding
"""

import os
import sys
import json
import time
import numpy as np
import requests
import psutil
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid5, NAMESPACE_URL
import concurrent.futures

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
BENCH_DIR = Path("bench_opt")
BENCH_DIR.mkdir(exist_ok=True)
FAISS_DIR = BENCH_DIR / "faiss"
FAISS_DIR.mkdir(exist_ok=True)
CHROMA_DIR = BENCH_DIR / "chroma"
CHROMA_DIR.mkdir(exist_ok=True)
EMBED_CACHE_FILE = BENCH_DIR / "embeddings_bge_m3.npy"
IDS_CACHE_FILE = BENCH_DIR / "ids.json"
METADATA_CACHE_FILE = BENCH_DIR / "metadata_cache.json"
EMBED_STATS_FILE = BENCH_DIR / "embed_stats.json"
EMBED_ERRORS_FILE = BENCH_DIR / "embed_errors.json"
INGEST_RESULTS_FILE = BENCH_DIR / "ingest_results.json"
INGEST_RESULTS_CSV_FILE = BENCH_DIR / "ingest_results.csv"

# Parametri comuni
EMBEDDING_MODEL = "bge-m3:latest"
BATCH_SIZE = 64
CONCURRENCY = 4

# Collezioni/indici
CHROMA_COLLECTION = "bench_mid_m3_chroma"
FAISS_FLAT_INDEX = "bench_mid_m3_faiss_flat"
FAISS_HNSW_INDEX = "bench_mid_m3_faiss_hnsw"
QDRANT_COLLECTION = "bench_mid_m3_qdrant"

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
            try:
                doc = json.loads(line)
                doc_id = doc.get("id", f"doc_{i}")
                text = doc.get("text", "")
                
                # Schema metadati uniforme
                metadata = {
                    "doc_id": doc_id,
                    "source": doc.get("source", ""),
                    "title": doc.get("title", ""),
                    "page": doc.get("page", 0),
                    "section": doc.get("section", "")
                }
                
                ids.append(doc_id)
                texts.append(text)
                metadatas.append(metadata)
            except Exception as e:
                print(f"Errore nel parsing del documento {i}: {str(e)}")
    
    print(f"Corpus caricato: {len(ids)} documenti")
    return ids, texts, metadatas

def compute_embeddings(cfg, texts: List[str]) -> Tuple[np.ndarray, Dict]:
    """Calcola gli embedding per tutti i testi con batching e concorrenza."""
    if EMBED_CACHE_FILE.exists() and IDS_CACHE_FILE.exists() and METADATA_CACHE_FILE.exists():
        print(f"Caricamento embeddings da cache: {EMBED_CACHE_FILE}")
        embeddings = np.load(EMBED_CACHE_FILE)
        
        # Verifica che il numero di embeddings corrisponda al numero di testi
        with open(IDS_CACHE_FILE, 'r') as f:
            cached_ids = json.load(f)
        
        with open(METADATA_CACHE_FILE, 'r') as f:
            metadata = json.load(f)
        
        if len(cached_ids) == len(texts):
            print(f"Embeddings caricati: {embeddings.shape}")
            return embeddings, metadata
        else:
            print("Cache non valida: numero di documenti diverso. Ricalcolo embeddings...")
    
    print(f"Calcolo embeddings per {len(texts)} documenti...")
    t0 = time.perf_counter()
    
    # Configura l'embedder con concorrenza aumentata
    cfg.embedding["concurrency"] = CONCURRENCY
    embedder = Embedder(cfg.embedding, cfg.ollama)
    
    # Calcola gli embedding in batch
    batch_size = BATCH_SIZE
    all_embeddings = []
    error_indices = []
    
    for i in range(0, len(texts), batch_size):
        end_idx = min(i + batch_size, len(texts))
        batch_texts = texts[i:end_idx]
        
        # Tenta fino a 3 volte
        success = False
        for attempt in range(3):
            try:
                print(f"Batch {i//batch_size + 1}/{len(texts)//batch_size + 1}, tentativo {attempt + 1}/3")
                batch_embeddings = embedder.encode_docs(batch_texts)
                
                # Normalizza gli embedding (L2)
                batch_embeddings = normalize_batch(batch_embeddings)
                
                all_embeddings.append(batch_embeddings)
                success = True
                break
            except Exception as e:
                print(f"Errore nel calcolo degli embedding per il batch {i//batch_size + 1}, tentativo {attempt + 1}: {str(e)}")
                if attempt == 2:  # Ultimo tentativo fallito
                    error_indices.extend(range(i, end_idx))
                    # Inserisci embedding vuoti per mantenere l'allineamento
                    dummy_embeddings = np.zeros((end_idx - i, embedder.get_dimension()))
                    all_embeddings.append(dummy_embeddings)
        
        # Piccola pausa tra i batch
        time.sleep(0.1)
    
    # Concatena tutti gli embedding
    if all_embeddings:
        embeddings = np.vstack(all_embeddings)
    else:
        # Fallback se non ci sono embedding
        embeddings = np.array([])
    
    t_embed = time.perf_counter() - t0
    print(f"Embeddings calcolati in {t_embed:.2f}s. Dimensione: {embeddings.shape}")
    
    # Salva gli errori
    if error_indices:
        error_data = {
            "error_count": len(error_indices),
            "error_indices": error_indices,
            "error_ids": [texts[i] for i in error_indices]
        }
        with open(EMBED_ERRORS_FILE, 'w') as f:
            json.dump(error_data, f, indent=2)
        print(f"Errori di embedding salvati in {EMBED_ERRORS_FILE}")
    
    # Salva embeddings in cache
    print(f"Salvataggio embeddings in cache: {EMBED_CACHE_FILE}")
    np.save(EMBED_CACHE_FILE, embeddings)
    
    # Salva IDs in cache
    with open(IDS_CACHE_FILE, 'w') as f:
        json.dump(texts, f)
    
    # Salva metadati in cache
    stats = {
        "timestamp": time.time(),
        "vec_dim": embeddings.shape[1] if embeddings.size > 0 else 0,
        "n_vectors": embeddings.shape[0] if embeddings.size > 0 else 0,
        "t_embed_s": t_embed,
        "batch_size": batch_size,
        "concurrency": CONCURRENCY,
        "errors": len(error_indices)
    }
    with open(METADATA_CACHE_FILE, 'w') as f:
        json.dump(stats, f, indent=2)
    
    # Salva statistiche di embedding
    with open(EMBED_STATS_FILE, 'w') as f:
        json.dump(stats, f, indent=2)
    
    return embeddings, stats

def upsert_chroma(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Inserisce i documenti in ChromaDB."""
    if not CHROMA_AVAILABLE:
        return {"status": "FAIL", "error": "ChromaDB non disponibile"}
    
    print("\n=== UPSERT CHROMA ===")
    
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
        if CHROMA_COLLECTION in existing:
            print(f"Eliminazione collection esistente: {CHROMA_COLLECTION}")
            client.delete_collection(CHROMA_COLLECTION)
        
        # Crea collection con parametri HNSW ottimizzati
        print(f"Creazione collection: {CHROMA_COLLECTION}")
        collection = client.create_collection(
            name=CHROMA_COLLECTION,
            metadata={
                "hnsw:space": "cosine", 
                "hnsw:M": 32, 
                "hnsw:construction_ef": 200, 
                "hnsw:search_ef": 64
            }
        )
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in ChromaDB...")
        t0 = time.perf_counter()
        
        # Inserimento in batch con dimensione ottimizzata
        batch_size = 1000  # Batch size aumentato per performance
        for i in range(0, len(ids), batch_size):
            end_idx = min(i + batch_size, len(ids))
            collection.add(
                ids=ids[i:end_idx],
                documents=texts[i:end_idx],
                metadatas=flat_metadatas[i:end_idx],
                embeddings=embeddings[i:end_idx].tolist()
            )
            print(f"  Inseriti {end_idx - i} documenti ({i+1}-{end_idx} di {len(ids)})")
        
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        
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
            "backend": "chroma",
            "collection": CHROMA_COLLECTION,
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"CHROMA_UPSERT=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "backend": "chroma", "error": str(e)}

def upsert_faiss_flat(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Inserisce i documenti in FAISS Flat."""
    if not FAISS_AVAILABLE:
        return {"status": "FAIL", "error": "FAISS non disponibile"}
    
    print("\n=== UPSERT FAISS FLAT ===")
    index_path = FAISS_DIR / f"{FAISS_FLAT_INDEX}.index"
    metadata_path = FAISS_DIR / f"{FAISS_FLAT_INDEX}_docmap.json"
    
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
            "backend": "faiss_flat",
            "index": FAISS_FLAT_INDEX,
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"FAISS_FLAT_UPSERT=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "backend": "faiss_flat", "error": str(e)}

def upsert_faiss_hnsw(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Inserisce i documenti in FAISS HNSW."""
    if not FAISS_AVAILABLE:
        return {"status": "FAIL", "error": "FAISS non disponibile"}
    
    print("\n=== UPSERT FAISS HNSW ===")
    index_path = FAISS_DIR / f"{FAISS_HNSW_INDEX}.index"
    metadata_path = FAISS_DIR / f"{FAISS_HNSW_INDEX}_docmap.json"
    
    try:
        # Crea indice HNSW con parametri ottimizzati
        print("Creazione indice FAISS HNSW...")
        index = faiss.IndexHNSWFlat(embeddings.shape[1], 32, faiss.METRIC_INNER_PRODUCT)  # M=32
        index.hnsw.efConstruction = 200
        index.hnsw.efSearch = 64
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in FAISS HNSW...")
        t0 = time.perf_counter()
        index.add(embeddings)
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        
        # Salva metadati separatamente
        # Serializziamo i metadati in modo più efficiente
        metadata_store = []
        for i, doc_id in enumerate(ids):
            metadata_store.append({
                "id": doc_id,
                "text": texts[i],
                "metadata": metadatas[i]
            })
        
        print(f"Salvataggio metadati in {metadata_path}...")
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata_store, f, ensure_ascii=False)
        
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
            "backend": "faiss_hnsw",
            "index": FAISS_HNSW_INDEX,
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb
        }
    
    except Exception as e:
        print(f"FAISS_HNSW_UPSERT=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "backend": "faiss_hnsw", "error": str(e)}

def upsert_qdrant(ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> Dict:
    """Inserisce i documenti in Qdrant."""
    if not QDRANT_AVAILABLE:
        return {"status": "FAIL", "error": "Qdrant client non disponibile"}
    
    print("\n=== UPSERT QDRANT ===")
    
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
            client.delete_collection(collection_name=QDRANT_COLLECTION)
            print(f"Collection esistente eliminata: {QDRANT_COLLECTION}")
        except Exception:
            pass
        
        # Crea collection con parametri HNSW ottimizzati
        print(f"Creazione collection: {QDRANT_COLLECTION}")
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(
                size=embeddings.shape[1],
                distance=Distance.COSINE,
                hnsw_config=HnswConfigDiff(
                    m=32,  # Aumentato da 16 a 32 come richiesto
                    ef_construct=200,
                )
            )
        )
        
        # Prepara punti con UUID deterministici
        print(f"Preparazione {len(ids)} documenti per Qdrant...")
        from qdrant_client.http.models import PointStruct
        points = []
        for i, doc_id in enumerate(ids):
            # Crea UUID deterministico da doc_id
            qid = str(uuid5(NAMESPACE_URL, str(doc_id)))
            
            # Assicurati che i metadati contengano i campi richiesti
            payload = {
                "text": texts[i],
                "doc_id": doc_id,
                "source": metadatas[i].get("source", ""),
                "title": metadatas[i].get("title", ""),
                "page": metadatas[i].get("page", 0),
                "section": metadatas[i].get("section", ""),
                "pdf_file": metadatas[i].get("pdf_file", metadatas[i].get("source", ""))
            }
            
            # Converti numpy array a lista Python per serializzazione JSON
            vector = embeddings[i].astype(float).tolist()
            
            points.append(
                PointStruct(
                    id=qid,
                    vector=vector,
                    payload=payload
                )
            )
        
        # Aggiungi documenti
        print(f"Inserimento {len(ids)} documenti in Qdrant...")
        t0 = time.perf_counter()
        
        # Inserimento in batch con dimensione ottimizzata
        batch_size = 500  # Aumentato per performance
        for i in range(0, len(points), batch_size):
            end_idx = min(i + batch_size, len(points))
            client.upsert(
                collection_name=QDRANT_COLLECTION, 
                points=points[i:end_idx],
                wait=True  # Assicura che l'operazione sia completata prima di continuare
            )
            print(f"  Inseriti {end_idx - i} documenti ({i+1}-{end_idx} di {len(ids)})")
        
        t_upsert = time.perf_counter() - t0
        print(f"Inserimento completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")
        
        # Stima dimensione su disco
        # Stima grezza: vectors_count * dim * 8 bytes per float / 1024^2 per MB
        size_mb_estimate = len(ids) * embeddings.shape[1] * 8 / (1024 * 1024)
        print(f"Dimensione su disco stimata: {size_mb_estimate:.2f} MB")
        
        # Test query con parametri ottimizzati
        print("Test query...")
        t0 = time.perf_counter()
        from qdrant_client.http.models import SearchParams
        search_results = client.search(
            collection_name=QDRANT_COLLECTION,
            query_vector=embeddings[0].astype(float).tolist(),
            limit=1,
            search_params=SearchParams(hnsw_ef=64)  # Parametro efSearch ottimizzato
        )
        t_query = time.perf_counter() - t0
        print(f"Query completata in {t_query:.4f}s")
        
        return {
            "status": "OK",
            "backend": "qdrant",
            "collection": QDRANT_COLLECTION,
            "vec_dim": embeddings.shape[1],
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb_estimate
        }
    
    except Exception as e:
        print(f"QDRANT_UPSERT=FAIL")
        print(f"  Errore: {str(e)}")
        return {"status": "FAIL", "backend": "qdrant", "error": str(e)}

def main():
    """Esegue la vettorializzazione completa."""
    import argparse
    
    # Parsing argomenti da riga di comando
    parser = argparse.ArgumentParser(description="Vettorializzazione completa dei PDF")
    parser.add_argument("--config", type=str, default="quality", help="Profilo di configurazione (fast, quality)")
    parser.add_argument("--pdf-dir", type=str, help="Directory contenente i PDF (sovrascrive config)")
    parser.add_argument("--corpus-jsonl", type=str, help="Path del file corpus.jsonl (sovrascrive config)")
    parser.add_argument("--embedding-model", type=str, default="bge-m3:latest", help="Modello di embedding")
    parser.add_argument("--normalize", type=bool, default=True, help="Normalizza i vettori")
    parser.add_argument("--backends", type=str, default="chroma,faiss_flat,faiss_hnsw,qdrant", 
                        help="Backend da utilizzare (separati da virgola)")
    parser.add_argument("--persist-root", type=str, default="bench_opt", help="Directory root per i dati persistenti")
    parser.add_argument("--reindex", action="store_true", help="Forza la reindicizzazione anche se esistono cache")
    
    args = parser.parse_args()
    
    print("=== VETTORIALIZZAZIONE COMPLETA ===")
    print(f"Configurazione: {args.config}")
    print(f"Backend: {args.backends}")
    print(f"Modello embedding: {args.embedding_model}")
    
    # Aggiorna costanti globali se necessario
    global BENCH_DIR, FAISS_DIR, CHROMA_DIR, EMBEDDING_MODEL
    if args.persist_root:
        BENCH_DIR = Path(args.persist_root)
        BENCH_DIR.mkdir(exist_ok=True)
        FAISS_DIR = BENCH_DIR / "faiss"
        FAISS_DIR.mkdir(exist_ok=True)
        CHROMA_DIR = BENCH_DIR / "chroma"
        CHROMA_DIR.mkdir(exist_ok=True)
    
    if args.embedding_model:
        EMBEDDING_MODEL = args.embedding_model
    
    results = {
        "timestamp": time.time(),
        "backends": {},
        "system_info": {
            "cpu_count": os.cpu_count(),
            "memory_gb": psutil.virtual_memory().total / (1024**3),
            "python_version": sys.version
        }
    }
    
    # Carica configurazione
    cfg = load_config(args.config)
    
    # Sovrascrive i percorsi se specificati
    if args.pdf_dir:
        cfg.paths["pdf_dir"] = args.pdf_dir
    if args.corpus_jsonl:
        cfg.paths["corpus_jsonl"] = args.corpus_jsonl
    
    # Carica corpus
    ids, texts, metadatas = load_corpus_data(cfg)
    
    # Calcola o carica embeddings
    if args.reindex and EMBED_CACHE_FILE.exists():
        print(f"Eliminazione cache embeddings esistente: {EMBED_CACHE_FILE}")
        EMBED_CACHE_FILE.unlink()
    
    embeddings, embed_stats = compute_embeddings(cfg, texts)
    results["embedding"] = embed_stats
    
    # Upsert nei backend selezionati
    backend_results = []
    backends = [b.strip() for b in args.backends.split(",")]
    
    # Chroma
    if "chroma" in backends:
        if CHROMA_AVAILABLE:
            chroma_result = upsert_chroma(ids, texts, metadatas, embeddings)
            results["backends"]["chroma"] = chroma_result
            backend_results.append(chroma_result)
        else:
            print("AVVISO: ChromaDB non disponibile, backend 'chroma' saltato.")
    
    # FAISS Flat
    if "faiss_flat" in backends:
        if FAISS_AVAILABLE:
            faiss_flat_result = upsert_faiss_flat(ids, texts, metadatas, embeddings)
            results["backends"]["faiss_flat"] = faiss_flat_result
            backend_results.append(faiss_flat_result)
        else:
            print("AVVISO: FAISS non disponibile, backend 'faiss_flat' saltato.")
    
    # FAISS HNSW
    if "faiss_hnsw" in backends:
        if FAISS_AVAILABLE:
            faiss_hnsw_result = upsert_faiss_hnsw(ids, texts, metadatas, embeddings)
            results["backends"]["faiss_hnsw"] = faiss_hnsw_result
            backend_results.append(faiss_hnsw_result)
        else:
            print("AVVISO: FAISS non disponibile, backend 'faiss_hnsw' saltato.")
    
    # Qdrant
    if "qdrant" in backends:
        if QDRANT_AVAILABLE:
            qdrant_result = upsert_qdrant(ids, texts, metadatas, embeddings)
            results["backends"]["qdrant"] = qdrant_result
            backend_results.append(qdrant_result)
        else:
            print("AVVISO: Qdrant client non disponibile, backend 'qdrant' saltato.")
    
    # Genera report
    print("\n=== INGEST_SUMMARY ===")
    print(f"{'Backend':<12} | {'OK/FAIL':<7} | {'vec_dim':<7} | {'n_vectors':<9} | {'t_upsert_s':<10} | {'size_disk_mb':<12} | {'t_query_s':<10}")
    print("-" * 100)
    
    def print_row(backend, status, vec_dim, n_vectors, t_upsert_s, size_disk_mb, t_query_s):
        print(f"{backend:<12} | {status:<7} | {vec_dim:<7} | {n_vectors:<9} | {t_upsert_s:<10.2f} | {size_disk_mb:<12} | {t_query_s:<10.4f}")
    
    # Salva risultati in CSV
    with open(INGEST_RESULTS_CSV_FILE, "w") as f:
        f.write("backend,status,vec_dim,n_vectors,t_upsert_s,size_disk_mb,t_query_s\n")
        
        for result in backend_results:
            backend = result.get("backend", "unknown")
            status = result.get("status", "FAIL")
            vec_dim = result.get("vec_dim", "N/A")
            n_vectors = result.get("n_vectors", "N/A")
            t_upsert_s = result.get("t_upsert_s", 0)
            size_disk_mb = result.get("size_disk_mb", "N/A")
            t_query_s = result.get("t_query_s", 0)
            
            # Stampa riga
            print_row(
                backend, 
                status, 
                vec_dim, 
                n_vectors, 
                t_upsert_s, 
                f"{size_disk_mb:.2f}" if isinstance(size_disk_mb, (int, float)) else size_disk_mb, 
                t_query_s
            )
            
            # Scrivi in CSV
            f.write(f"{backend},{status},{vec_dim},{n_vectors},{t_upsert_s},{size_disk_mb},{t_query_s}\n")
    
    # Salva risultati in JSON
    with open(INGEST_RESULTS_FILE, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\nRisultati salvati in {INGEST_RESULTS_FILE} e {INGEST_RESULTS_CSV_FILE}")
    
    # Verifica coerenza
    all_ok = True
    for result in backend_results:
        if result.get("status") != "OK":
            all_ok = False
            break
        
        if result.get("n_vectors") != len(ids):
            all_ok = False
            print(f"AVVISO: Incoerenza nel numero di vettori per {result.get('backend')}: {result.get('n_vectors')} vs {len(ids)}")
    
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
