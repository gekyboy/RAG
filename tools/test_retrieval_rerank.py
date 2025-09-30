#!/usr/bin/env python3
"""
Test di retrieval denso + rerank su tutti i backend vettoriali:
- Chroma, FAISS (Flat e HNSW), Qdrant
- Usa gli indici creati nella fase di ingestione
- Misura tempi di retrieval e rerank
"""

import os
import sys
import json
import time
import numpy as np
import requests
import csv
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid5, NAMESPACE_URL
import statistics

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.reranker import Reranker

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
RETRIEVAL_DIR = Path("retrieval_test")
INGEST_DIR = Path("ingest_test")
CHROMA_DIR = INGEST_DIR / "chroma"
FAISS_DIR = INGEST_DIR / "faiss"
EMBED_CACHE_FILE = INGEST_DIR / "embeddings_cache.npy"
METADATA_CACHE_FILE = INGEST_DIR / "metadata_cache.json"
TOP_K = 8  # Numero di risultati da recuperare
RUNS = 3   # Numero di run per query

# Crea directory se non esistono
RETRIEVAL_DIR.mkdir(exist_ok=True)

# Query di test
TEST_QUERIES = [
    "terminologia interna",
    "procedura di controllo qualità",
    "capitolo sicurezza"
]

def normalize_vector(vector: np.ndarray) -> np.ndarray:
    """Normalizza un vettore (L2)."""
    norm = np.linalg.norm(vector)
    if norm > 0:
        return vector / norm
    return vector

def get_query_embeddings(cfg, queries: List[str]) -> np.ndarray:
    """Calcola gli embedding per le query."""
    print(f"Calcolo embeddings per {len(queries)} query...")
    
    # Calcola embedding
    embedder = Embedder(cfg.embedding, cfg.ollama)
    query_embeddings = []
    
    for query in queries:
        embedding = embedder.encode_query(query)
        query_embeddings.append(embedding)
    
    return np.array(query_embeddings)

def load_metadata():
    """Carica i metadati salvati durante l'ingestione."""
    faiss_flat_metadata_path = FAISS_DIR / "ingest_flat_metadata.json"
    
    with open(faiss_flat_metadata_path, 'r') as f:
        metadata = json.load(f)
    
    return metadata

def rerank_results(cfg, query: str, texts: List[str], scores: List[float]) -> Tuple[List[float], float]:
    """Applica reranking ai risultati."""
    if not texts:
        return [], 0.0
    
    # Modifichiamo l'input per adattarlo all'API del reranker
    # Il reranker si aspetta una lista di dict con chiave "text"
    text_objects = [{"text": text} for text in texts]
    
    reranker = Reranker(cfg.reranker, cfg.ollama)
    
    t0 = time.perf_counter()
    reranked_scores = reranker.rerank(query, text_objects)
    t_rerank = time.perf_counter() - t0
    
    return reranked_scores, t_rerank

def test_chroma(cfg, query: str, query_embedding: np.ndarray) -> Tuple[Dict, float, List[Dict]]:
    """Test retrieval su ChromaDB."""
    if not CHROMA_AVAILABLE:
        return {"error": "ChromaDB non disponibile"}, 0.0, []
    
    collection_name = "ingest_full_corpus"
    
    try:
        # Inizializza client
        settings = Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(CHROMA_DIR), settings=settings)
        
        # Ottieni collection
        collection = client.get_collection(name=collection_name)
        
        # Query
        t0 = time.perf_counter()
        query_results = collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=TOP_K,
            include=["metadatas", "documents", "distances"]
        )
        t_query = time.perf_counter() - t0
        
        # Estrai risultati
        result_ids = query_results.get("ids", [[]])[0]
        result_texts = query_results.get("documents", [[]])[0]
        result_scores = query_results.get("distances", [[]])[0]
        result_metadatas = query_results.get("metadatas", [[]])[0]
        
        # Prepara risultati
        results = []
        for i, (doc_id, text, score, metadata) in enumerate(zip(result_ids, result_texts, result_scores, result_metadatas)):
            results.append({
                "id": doc_id,
                "text": text,
                "score": score,
                "metadata": metadata
            })
        
        return {"status": "OK", "t_query_s": t_query}, t_query, results
    
    except Exception as e:
        print(f"CHROMA_RETRIEVAL=FAIL")
        print(f"  Errore: {str(e)}")
        return {"error": str(e)}, 0.0, []

def test_faiss_flat(query: str, query_embedding: np.ndarray) -> Tuple[Dict, float, List[Dict]]:
    """Test retrieval su FAISS Flat."""
    if not FAISS_AVAILABLE:
        return {"error": "FAISS non disponibile"}, 0.0, []
    
    index_path = FAISS_DIR / "ingest_flat.index"
    metadata_path = FAISS_DIR / "ingest_flat_metadata.json"
    
    try:
        # Carica indice
        index = faiss.read_index(str(index_path))
        
        # Carica metadati
        with open(metadata_path, "r") as f:
            metadata_store = json.load(f)
        
        ids = metadata_store["ids"]
        texts = metadata_store["texts"]
        metadatas = metadata_store["metadatas"]
        
        # Query
        t0 = time.perf_counter()
        D, I = index.search(query_embedding.reshape(1, -1), TOP_K)
        t_query = time.perf_counter() - t0
        
        # Estrai risultati
        results = []
        for i, (idx, score) in enumerate(zip(I[0], D[0])):
            if 0 <= idx < len(ids):
                results.append({
                    "id": ids[idx],
                    "text": texts[idx],
                    "score": float(score),
                    "metadata": metadatas[idx]
                })
        
        return {"status": "OK", "t_query_s": t_query}, t_query, results
    
    except Exception as e:
        print(f"FAISS_FLAT_RETRIEVAL=FAIL")
        print(f"  Errore: {str(e)}")
        return {"error": str(e)}, 0.0, []

def test_faiss_hnsw(query: str, query_embedding: np.ndarray) -> Tuple[Dict, float, List[Dict]]:
    """Test retrieval su FAISS HNSW."""
    if not FAISS_AVAILABLE:
        return {"error": "FAISS non disponibile"}, 0.0, []
    
    index_path = FAISS_DIR / "ingest_hnsw.index"
    metadata_path = FAISS_DIR / "ingest_hnsw_metadata.json"
    
    try:
        # Carica indice
        index = faiss.read_index(str(index_path))
        
        # Carica metadati
        with open(metadata_path, "r") as f:
            metadata_store = json.load(f)
        
        ids = metadata_store["ids"]
        texts = metadata_store["texts"]
        metadatas = metadata_store["metadatas"]
        
        # Query
        t0 = time.perf_counter()
        D, I = index.search(query_embedding.reshape(1, -1), TOP_K)
        t_query = time.perf_counter() - t0
        
        # Estrai risultati
        results = []
        for i, (idx, score) in enumerate(zip(I[0], D[0])):
            if 0 <= idx < len(ids):
                results.append({
                    "id": ids[idx],
                    "text": texts[idx],
                    "score": float(score),
                    "metadata": metadatas[idx]
                })
        
        return {"status": "OK", "t_query_s": t_query}, t_query, results
    
    except Exception as e:
        print(f"FAISS_HNSW_RETRIEVAL=FAIL")
        print(f"  Errore: {str(e)}")
        return {"error": str(e)}, 0.0, []

def test_qdrant(query: str, query_embedding: np.ndarray) -> Tuple[Dict, float, List[Dict]]:
    """Test retrieval su Qdrant."""
    if not QDRANT_AVAILABLE:
        return {"error": "Qdrant client non disponibile"}, 0.0, []
    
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
        
        # Query
        t0 = time.perf_counter()
        search_results = client.search(
            collection_name=collection_name,
            query_vector=query_embedding.astype(float).tolist(),
            limit=TOP_K
        )
        t_query = time.perf_counter() - t0
        
        # Estrai risultati
        results = []
        for r in search_results:
            payload = r.payload or {}
            text = payload.pop("text", "")
            results.append({
                "id": str(r.id),
                "text": text,
                "score": float(r.score),
                "metadata": payload
            })
        
        return {"status": "OK", "t_query_s": t_query}, t_query, results
    
    except Exception as e:
        print(f"QDRANT_RETRIEVAL=FAIL")
        print(f"  Errore: {str(e)}")
        return {"error": str(e)}, 0.0, []

def run_benchmark():
    """Esegue il benchmark di retrieval e rerank su tutti i backend."""
    print("=== RETRIEVAL + RERANK BENCHMARK ===")
    
    results = {
        "timestamp": time.time(),
        "config": {
            "top_k": TOP_K,
            "runs": RUNS,
            "queries": TEST_QUERIES
        },
        "backends": {},
        "summary": {}
    }
    
    # Carica configurazione
    cfg = load_config('fast')
    
    # Calcola embedding per le query
    query_embeddings = get_query_embeddings(cfg, TEST_QUERIES)
    
    # Esegui benchmark per ogni backend e query
    for backend_name, test_func in [
        ("chroma", test_chroma),
        ("faiss_flat", test_faiss_flat),
        ("faiss_hnsw", test_faiss_hnsw),
        ("qdrant", test_qdrant)
    ]:
        results["backends"][backend_name] = {}
        
        for q_idx, query in enumerate(TEST_QUERIES):
            print(f"\n=== QUERY: '{query}' ===")
            print(f"Backend: {backend_name}")
            
            query_results = []
            dense_times = []
            rerank_times = []
            
            # Warmup
            print("Warmup run...")
            if backend_name == "chroma":
                _, _, _ = test_func(cfg, query, query_embeddings[q_idx])
            else:
                _, _, _ = test_func(query, query_embeddings[q_idx])
            
            # Run multiple times
            for run in range(RUNS):
                print(f"Run {run+1}/{RUNS}...")
                
                # Retrieval denso
                if backend_name == "chroma":
                    retrieval_result, t_dense, hits = test_func(cfg, query, query_embeddings[q_idx])
                else:
                    retrieval_result, t_dense, hits = test_func(query, query_embeddings[q_idx])
                
                dense_times.append(t_dense)
                
                # Rerank
                if hits:
                    texts = [hit["text"] for hit in hits]
                    scores = [hit["score"] for hit in hits]
                    
                    reranked_scores, t_rerank = rerank_results(cfg, query, texts, scores)
                    rerank_times.append(t_rerank)
                    
                    # Aggiorna scores con reranked
                    # Il reranker restituisce una lista di dict con score_rerank
                    for i, reranked_result in enumerate(reranked_scores):
                        if i < len(hits):
                            if isinstance(reranked_result, dict):
                                hits[i]["reranked_score"] = float(reranked_result.get("score_rerank", 0.0))
                            else:
                                # Fallback se restituisce direttamente i punteggi
                                hits[i]["reranked_score"] = float(reranked_result)
                
                # Salva risultati del run
                query_results.append({
                    "run": run,
                    "t_dense_s": t_dense,
                    "t_rerank_s": t_rerank if rerank_times else 0.0,
                    "hits": hits
                })
            
            # Calcola statistiche
            if dense_times:
                dense_median = statistics.median(dense_times)
                dense_mean = statistics.mean(dense_times)
                dense_p95 = sorted(dense_times)[int(len(dense_times) * 0.95)] if dense_times else 0
            else:
                dense_median = dense_mean = dense_p95 = 0
            
            if rerank_times:
                rerank_median = statistics.median(rerank_times)
                rerank_mean = statistics.mean(rerank_times)
                rerank_p95 = sorted(rerank_times)[int(len(rerank_times) * 0.95)] if rerank_times else 0
            else:
                rerank_median = rerank_mean = rerank_p95 = 0
            
            total_times = [d + r for d, r in zip(dense_times, rerank_times)] if rerank_times else dense_times
            if total_times:
                total_median = statistics.median(total_times)
                total_mean = statistics.mean(total_times)
                total_p95 = sorted(total_times)[int(len(total_times) * 0.95)] if total_times else 0
            else:
                total_median = total_mean = total_p95 = 0
            
            # Salva risultati della query
            results["backends"][backend_name][query] = {
                "runs": query_results,
                "stats": {
                    "dense": {
                        "median_s": dense_median,
                        "mean_s": dense_mean,
                        "p95_s": dense_p95
                    },
                    "rerank": {
                        "median_s": rerank_median,
                        "mean_s": rerank_mean,
                        "p95_s": rerank_p95
                    },
                    "total": {
                        "median_s": total_median,
                        "mean_s": total_mean,
                        "p95_s": total_p95
                    }
                }
            }
            
            print(f"Dense retrieval: median={dense_median*1000:.2f}ms, mean={dense_mean*1000:.2f}ms, p95={dense_p95*1000:.2f}ms")
            print(f"Rerank: median={rerank_median*1000:.2f}ms, mean={rerank_mean*1000:.2f}ms, p95={rerank_p95*1000:.2f}ms")
            print(f"Total: median={total_median*1000:.2f}ms, mean={total_mean*1000:.2f}ms, p95={total_p95*1000:.2f}ms")
    
    # Calcola statistiche riassuntive
    for backend_name in results["backends"]:
        dense_medians = []
        rerank_medians = []
        total_medians = []
        
        for query in TEST_QUERIES:
            if query in results["backends"][backend_name]:
                stats = results["backends"][backend_name][query]["stats"]
                dense_medians.append(stats["dense"]["median_s"])
                rerank_medians.append(stats["rerank"]["median_s"])
                total_medians.append(stats["total"]["median_s"])
        
        if dense_medians:
            results["summary"][backend_name] = {
                "dense_median_s": statistics.mean(dense_medians),
                "rerank_median_s": statistics.mean(rerank_medians),
                "total_median_s": statistics.mean(total_medians)
            }
    
    # Genera report
    print("\n=== RETRIEVAL_SUMMARY ===")
    print(f"{'Backend':<12} | {'Dense (ms)':<15} | {'Rerank (ms)':<15} | {'Total (ms)':<15}")
    print("-" * 70)
    
    for backend_name, stats in results["summary"].items():
        dense_ms = stats["dense_median_s"] * 1000
        rerank_ms = stats["rerank_median_s"] * 1000
        total_ms = stats["total_median_s"] * 1000
        print(f"{backend_name:<12} | {dense_ms:<15.2f} | {rerank_ms:<15.2f} | {total_ms:<15.2f}")
    
    # Salva risultati
    with open(RETRIEVAL_DIR / "retrieval_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\nRisultati salvati in {RETRIEVAL_DIR / 'retrieval_results.json'}")
    
    # Genera CSV per facile importazione
    with open(RETRIEVAL_DIR / "retrieval_summary.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["backend", "dense_ms", "rerank_ms", "total_ms"])
        
        for backend_name, stats in results["summary"].items():
            dense_ms = stats["dense_median_s"] * 1000
            rerank_ms = stats["rerank_median_s"] * 1000
            total_ms = stats["total_median_s"] * 1000
            writer.writerow([backend_name, f"{dense_ms:.2f}", f"{rerank_ms:.2f}", f"{total_ms:.2f}"])
    
    print(f"Riepilogo salvato in {RETRIEVAL_DIR / 'retrieval_summary.csv'}")
    
    return 0

if __name__ == "__main__":
    sys.exit(run_benchmark())
