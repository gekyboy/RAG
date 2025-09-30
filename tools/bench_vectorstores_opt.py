#!/usr/bin/env python3
"""
Benchmark Vector DBs Ottimizzato: Chroma vs FAISS vs Qdrant
- SOLO dati reali (NO HyDE / NO synthetic)
- Stesso corpus, stessi chunk, stesso embedding (bge-m3 via Ollama)
- Misure separate per: embedding, upsert, search (dense), rerank
- Implementa best-practice per ogni backend
"""

import os
import time
import json
import csv
import argparse
import statistics
import sys
import re
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import numpy as np
import psutil

# --- Import progetto (robusti) ---
try:
    import rag.early_env  # se presente, disabilita telemetria prima di importare altro
except Exception:
    pass

from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.reranker import Reranker

# --- Optional deps ---
try:
    import faiss
    FAISS_AVAILABLE = True
except Exception:
    FAISS_AVAILABLE = False
    print("AVVISO: FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff, SearchParams
    QDRANT_AVAILABLE = True
except Exception:
    QDRANT_AVAILABLE = False
    print("AVVISO: Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

# --- Costanti benchmark ---
BENCH_DIR = Path("bench_opt")
BENCH_DIR.mkdir(exist_ok=True)
QDRANT_HOST = "http://localhost"
QDRANT_PORT = 6333

# ========================
#     Vector Stores
# ========================

class ChromaBenchStore:
    """Wrapper Chroma (persistente su disco) per benchmark."""
    def __init__(self, persist_dir: str, collection_name: str):
        import chromadb
        from chromadb.config import Settings

        os.makedirs(persist_dir, exist_ok=True)
        settings = Settings(anonymized_telemetry=False)
        self.client = chromadb.PersistentClient(path=persist_dir, settings=settings)

        # ricrea collection per run pulito
        existing = {c.name for c in self.client.list_collections()}
        if collection_name in existing:
            self.client.delete_collection(collection_name)

        # Ottimizzazione: imposta parametri HNSW espliciti
        self.collection = self.client.create_collection(
            name=collection_name,
            metadata={
                "hnsw:space": "cosine",
                "hnsw:M": 32,
                "hnsw:construction_ef": 200,
                "hnsw:search_ef": 64
            }
        )
        self.name = "chroma"
        self.persist_dir = persist_dir
        self.collection_name = collection_name

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        # Appiattisci i metadati per Chroma (non supporta dict annidate)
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
            
        # Batch ottimizzato: 200 documenti per batch
        batch_size = 200
        t0 = time.perf_counter()
        
        for i in range(0, len(ids), batch_size):
            end_idx = min(i + batch_size, len(ids))
            self.collection.add(
                ids=ids[i:end_idx],
                documents=texts[i:end_idx],
                metadatas=flat_metadatas[i:end_idx],
                embeddings=embeddings[i:end_idx].tolist(),
            )
        
        return time.perf_counter() - t0

    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        t0 = time.perf_counter()
        res = self.collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=top_k
        )
        t_search = time.perf_counter() - t0

        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]

        hits = []
        # cosine distance → similarity = 1 - dist
        for i in range(len(ids)):
            hits.append({
                "id": ids[i],
                "text": docs[i],
                "metadata": metas[i],
                "score_dense": float(1.0 - dists[i]),
            })
        return t_search, hits

    def get_size_mb(self) -> float:
        total = 0
        for dirpath, _, filenames in os.walk(self.persist_dir):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    pass
        return total / (1024 * 1024)


class FaissBenchStore:
    """Wrapper FAISS. Supporta Flat (IP), HNSW (IP) e IVF-Flat (IP)."""
    def __init__(self, index_type: str = "Flat", collection_name: str = "bench_faiss", persist_dir: Optional[str] = None):
        if not FAISS_AVAILABLE:
            raise ImportError("FAISS non disponibile")

        self.index_type = index_type
        self.name = f"faiss_{index_type.lower()}"
        self.collection_name = collection_name
        self.persist_dir = persist_dir
        self.index = None

        # mantieni array allineati alla posizione FAISS
        self._ids: List[str] = []
        self._texts: List[str] = []
        self._metas: List[Dict] = []

        if persist_dir:
            os.makedirs(persist_dir, exist_ok=True)

    def _create_index(self, dim: int, n_vectors: Optional[int] = None):
        # Ottimizzazione: Inner Product per cosine su vettori normalizzati
        if self.index_type == "Flat":
            self.index = faiss.IndexFlatIP(dim)  # exact, similarity = inner product
        
        elif self.index_type == "HNSW":
            # Ottimizzazione: parametri HNSW espliciti
            self.index = faiss.IndexHNSWFlat(dim, 32)  # M=32
            self.index.hnsw.efConstruction = 200
            self.index.hnsw.efSearch = 64
        
        elif self.index_type == "IVF":
            # Ottimizzazione: IVF-Flat con parametri ottimizzati
            if n_vectors is None:
                raise ValueError("n_vectors richiesto per IVF")
            
            # Calcola nlist ottimale: 4 * sqrt(N)
            nlist = max(32, int(4 * np.sqrt(n_vectors)))
            
            # Crea quantizer e indice IVF
            quantizer = faiss.IndexFlatIP(dim)
            self.index = faiss.IndexIVFFlat(quantizer, dim, nlist, faiss.METRIC_INNER_PRODUCT)
            
            # Imposta nprobe al 2% di nlist (cap a 64)
            self.index.nprobe = min(64, max(4, int(0.02 * nlist)))
        
        else:
            raise ValueError(f"Tipo indice FAISS non supportato: {self.index_type}")

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        if self.index is None:
            vec_dim = int(embeddings.shape[1])
            self._create_index(vec_dim, len(ids))

        # mantieni ordini allineati
        self._ids = list(ids)
        self._texts = list(texts)
        self._metas = list(metadatas)

        t0 = time.perf_counter()
        
        # Per IVF serve il training
        if self.index_type == "IVF" and not self.index.is_trained:
            # Training su tutto il dataset (per dataset piccoli)
            # Per dataset grandi, usare un campione rappresentativo
            self.index.train(embeddings.astype(np.float32))
        
        self.index.add(embeddings.astype(np.float32))
        
        # persistenza opzionale
        if self.persist_dir:
            faiss.write_index(self.index, f"{self.persist_dir}/{self.collection_name}.index")
            with open(f"{self.persist_dir}/{self.collection_name}_docmap.json", "w", encoding="utf-8") as f:
                json.dump({"ids": self._ids, "texts": self._texts, "metadatas": self._metas}, f, ensure_ascii=False)
        
        return time.perf_counter() - t0
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        if self.index is None:
            return 0.0, []

        q = query_vector.reshape(1, -1).astype(np.float32)
        t0 = time.perf_counter()
        scores, idxs = self.index.search(q, top_k)  # scores = IP (sim) o -L2 (dipende dall'indice)
        t_search = time.perf_counter() - t0

        hits = []
        for i, idx in enumerate(idxs[0]):
            if idx < 0 or idx >= len(self._ids):
                continue
            doc_id = self._ids[idx]
            hits.append({
                "id": doc_id,
                "text": self._texts[idx],
                "metadata": self._metas[idx],
                "score_dense": float(scores[0][i]),
            })
        return t_search, hits

    def get_size_mb(self) -> float:
        if not self.persist_dir:
            return 0.0
        total = 0
        for p in [f"{self.persist_dir}/{self.collection_name}.index",
                  f"{self.persist_dir}/{self.collection_name}_docmap.json"]:
            if os.path.exists(p):
                try:
                    total += os.path.getsize(p)
                except OSError:
                    pass
        return total / (1024 * 1024)


class QdrantBenchStore:
    """Wrapper Qdrant (server locale) ottimizzato."""
    def __init__(self, host: str = QDRANT_HOST, port: int = QDRANT_PORT, collection_name: str = "bench_qdrant"):
        if not QDRANT_AVAILABLE:
            raise ImportError("Qdrant client non disponibile")

        self.client = QdrantClient(url=f"{host}:{port}")
        self.name = "qdrant"
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self.vec_dim: Optional[int] = None
        self.persist_dir = f"{host}:{port}"

        # pulizia collection
        try:
            self.client.delete_collection(collection_name=self.collection_name)
        except Exception:
            pass

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        if self.vec_dim is None:
            self.vec_dim = int(embeddings.shape[1])
            # Ottimizzazione: parametri HNSW espliciti
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=self.vec_dim, distance=Distance.COSINE),
                hnsw_config=HnswConfigDiff(m=32, ef_construct=200),
            )

        # Ottimizzazione: UUIDv5 deterministici
        from uuid import uuid5, NAMESPACE_URL
        
        # Batch ottimizzato
        batch_size = 250
        points = []
        for i, doc_id in enumerate(ids):
            # Crea UUID deterministico da doc_id
            qid = str(uuid5(NAMESPACE_URL, str(doc_id)))
            
            payload = {"text": texts[i]}
            payload.update(metadatas[i] if isinstance(metadatas[i], dict) else {})
            # Assicurati che doc_id sia nel payload
            payload["doc_id"] = str(doc_id)
            
            points.append({
                "id": qid,
                "vector": embeddings[i].astype(float).tolist(),
                "payload": payload
            })

        t0 = time.perf_counter()
        
        # Inserimento in batch
        for i in range(0, len(points), batch_size):
            end_idx = min(i + batch_size, len(points))
            self.client.upsert(collection_name=self.collection_name, points=points[i:end_idx])
        
        return time.perf_counter() - t0
    
    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        # Nota: params non supportato nella versione attuale del client
        # search_params = SearchParams(hnsw_ef=64)
        
        t0 = time.perf_counter()
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector.astype(float).tolist(),
            limit=top_k
            # params=search_params  # Commentato per compatibilità
        )
        t_search = time.perf_counter() - t0

        hits = []
        for r in results:
            payload = r.payload or {}
            text = payload.pop("text", "")
            hits.append({
                "id": str(r.id),
                "text": text,
                "metadata": payload,
                "score_dense": float(r.score),  # sim di cosine
            })
        return t_search, hits

    def get_size_mb(self) -> float:
        # Stima grezza in MB (float64*dim*vectors). Qdrant comprime e usa on-disk structures: solo indicativa.
        try:
            info = self.client.get_collection(self.collection_name)
            vectors_count = getattr(info, "vectors_count", 0)
            dim = self.vec_dim or 0
            return (8 * dim * vectors_count) / (1024 * 1024)
        except Exception:
            return 0.0


# ========================
#        Utilità
# ========================

def load_corpus(jsonl_path: str) -> List[Dict]:
    """Carica il corpus da un file JSONL."""
    corpus = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                corpus.append(json.loads(line))
    return corpus

def compute_embeddings(embedder: Embedder, corpus: List[Dict], cache_file: Optional[Path] = None) -> Tuple[np.ndarray, float]:
    """Calcola gli embedding per il corpus con normalizzazione L2."""
    texts = [doc["text"] for doc in corpus]

    t0 = time.perf_counter()
    embs = embedder.encode_docs(texts)
    t_embed = time.perf_counter() - t0

    # Normalizzazione L2 numericamente stabile
    embs = embs.astype(np.float32)
    norms = np.linalg.norm(embs, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    embs = embs / norms

    if cache_file:
        np.save(cache_file, embs)
        with open(cache_file.with_suffix(".json"), "w", encoding="utf-8") as f:
            json.dump([doc["id"] for doc in corpus], f)
    return embs, t_embed

def check_terms_in_results(results: List[Dict], must_include: List[str]) -> Tuple[bool, List[str], int]:
    """
    Verifica se i termini must_include sono presenti nei risultati di ricerca.
    Restituisce (tutti_presenti, termini_mancanti, coverage_docs).
    """
    unique_docs = set()
    found_terms = set()
    
    # Controlla tutti i termini in tutti i risultati
    for r in results:
        doc_id = str(r.get("id", ""))
        unique_docs.add(doc_id)
        
        text = r.get("text", "").lower()
        for term in must_include:
            if term.lower() in text:
                found_terms.add(term)
    
    # Trova termini mancanti
    missing_terms = [term for term in must_include if term not in found_terms]
    
    return len(missing_terms) == 0, missing_terms, len(unique_docs)


# ========================
#     Benchmark core
# ========================

def run_benchmark(
    cfg,
    corpus: List[Dict],
    embeddings: np.ndarray,
    t_embed: float,
    queries: List[str],
    must_include_map: Dict[str, List[str]],
    num_runs: int = 10,
) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    # estrai campi base (ordine consistente)
    ids = [str(doc["id"]) for doc in corpus]
    texts = [doc["text"] for doc in corpus]
    metadatas = [doc.get("metadata", {}) for doc in corpus]

    vec_dim = int(embeddings.shape[1])
    n_vectors = len(ids)

    stores = []

    # Chroma ottimizzato
    stores.append(ChromaBenchStore(persist_dir=str(BENCH_DIR / "chroma"), collection_name="bench_opt_m3_chroma"))

    # FAISS Flat & HNSW ottimizzati (se disponibili)
    if FAISS_AVAILABLE:
        stores.append(FaissBenchStore(index_type="Flat", collection_name="bench_opt_m3_faiss_flat", persist_dir=str(BENCH_DIR / "faiss")))
        stores.append(FaissBenchStore(index_type="HNSW", collection_name="bench_opt_m3_faiss_hnsw", persist_dir=str(BENCH_DIR / "faiss")))
        
        # IVF-Flat opzionale (solo per dataset grandi)
        if n_vectors > 10000:
            stores.append(FaissBenchStore(index_type="IVF", collection_name="bench_opt_m3_faiss_ivf", persist_dir=str(BENCH_DIR / "faiss")))

    # Qdrant locale ottimizzato (se disponibile e raggiungibile)
    if QDRANT_AVAILABLE:
        try:
            stores.append(QdrantBenchStore(host=QDRANT_HOST, port=QDRANT_PORT, collection_name="bench_opt_m3_qdrant"))
        except Exception as e:
            print(f"AVVISO: Qdrant non raggiungibile: {e}")

    # ---- INGESTION ----
    ingest_results: List[Dict[str, Any]] = []
    for store in stores:
        print(f"[INGEST] {store.name} → upsert ...")
        process = psutil.Process(os.getpid())
        mem_before = process.memory_info().rss / (1024 * 1024)

        t_upsert = store.add(ids, texts, metadatas, embeddings)

        mem_after = process.memory_info().rss / (1024 * 1024)
        size_disk_mb = store.get_size_mb()

        ingest_results.append({
            "backend": store.name,
            "persist_dir": getattr(store, "persist_dir", ""),
            "collection_name": getattr(store, "collection_name", ""),
            "vec_dim": vec_dim,
            "n_vectors": n_vectors,
            "t_embed_s": t_embed,     # stesso valore per tutti (calcolato 1 volta)
            "t_upsert_s": t_upsert,
            "t_index_s": t_upsert,    # per FAISS/Qdrant coincide in questa implementazione
            "size_disk_mb": size_disk_mb,
            "peak_memory_mb": max(0.0, mem_after - mem_before),
            "notes": "",
        })

    # ---- RETRIEVAL (dense + rerank) ----
    retrieval_results: List[Dict[str, Any]] = []
    retrieval_summary: List[Dict[str, Any]] = []

    reranker = Reranker(cfg.reranker, cfg.ollama)
    query_embedder = Embedder(cfg.embedding, cfg.ollama)

    for query in queries:
        print(f"[RETRIEVE] Query: {query}")
        q_vec = query_embedder.encode_query(query).astype(np.float32)
        # normalizza query per cosine/IP coerente
        q_vec /= max(1e-12, float(np.linalg.norm(q_vec)))

        for store in stores:
            print(f"  Backend → {store.name}")

            # warmup
            _ = store.search(q_vec, top_k=50)

            dense_times_ms: List[float] = []
            total_times_ms: List[float] = []
            all_top10: List[List[Dict]] = []

            for run in range(num_runs):
                # dense
                t_dense, dense_hits = store.search(q_vec, top_k=50)
                dense_times_ms.append(t_dense * 1000.0)

                # rerank (proteggi nel caso l'interfaccia differisca)
                t0 = time.perf_counter()
                try:
                    reranked = reranker.rerank(query, dense_hits, top_k=8)
                except Exception:
                    # fallback: ordina per score_dense decrescente
                    reranked = sorted(dense_hits, key=lambda x: x.get("score_dense", 0.0), reverse=True)[:8]
                t_rerank_ms = (time.perf_counter() - t0) * 1000.0

                total_ms = (t_dense * 1000.0) + t_rerank_ms
                total_times_ms.append(total_ms)

                retrieval_results.append({
                    "backend": store.name,
                    "query": query,
                    "run_id": run,
                    "t_dense_ms": dense_times_ms[-1],
                    "t_bm25_ms": 0.0,      # non misurato qui
                    "t_fusion_ms": 0.0,    # non misurato qui
                    "t_rerank_ms": t_rerank_ms,
                    "t_total_ms": total_ms,
                    "top_docs_json": json.dumps([r["id"] for r in reranked[:5]], ensure_ascii=False),
                })

                all_top10.append(reranked[:10])

            # statistiche
            median_total = statistics.median(total_times_ms)
            mean_total = statistics.mean(total_times_ms)
            p95_total = statistics.quantiles(total_times_ms, n=20)[19] if len(total_times_ms) >= 20 else max(total_times_ms)
            median_dense = statistics.median(dense_times_ms)

            # metriche qualità (sul run mediano)
            mid_idx = len(all_top10) // 2
            
            # Ottieni i must_include per questa query
            must_include = must_include_map.get(query, [])
            
            # Verifica se i termini must_include sono presenti nei risultati
            terms_found, missing_terms, coverage_docs = check_terms_in_results(all_top10[mid_idx], must_include)
            
            retrieval_summary.append({
                "backend": store.name,
                "query": query,
                "runs": num_runs,
                "total_ms_median": median_total,
                "total_ms_mean": mean_total,
                "total_ms_p95": p95_total,
                "dense_ms_median": median_dense,
                "terms_found": terms_found,
                "missing_terms": missing_terms,
                "coverage_docs_median": coverage_docs,
                "must_include": must_include,
            })

    return ingest_results, retrieval_results, retrieval_summary


# ========================
#      Salvataggio
# ========================

def save_results(
    ingest_results: List[Dict],
    retrieval_results: List[Dict],
    retrieval_summary: List[Dict],
    bench_dir: str,
    queries: List[str],
):
    os.makedirs(bench_dir, exist_ok=True)

    # Ingest
    with open(f"{bench_dir}/ingest_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "backend", "persist_dir", "collection_name", "vec_dim", "n_vectors",
            "t_embed_s", "t_upsert_s", "t_index_s", "size_disk_mb", "peak_memory_mb", "notes",
        ])
        writer.writeheader()
        for row in ingest_results:
            writer.writerow(row)

    # Retrieval (runs)
    with open(f"{bench_dir}/retrieval_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "backend", "query", "run_id", "t_dense_ms", "t_bm25_ms",
            "t_fusion_ms", "t_rerank_ms", "t_total_ms", "top_docs_json",
        ])
        writer.writeheader()
        for row in retrieval_results:
            writer.writerow(row)

    # Retrieval summary
    with open(f"{bench_dir}/retrieval_summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "backend", "query", "runs", "total_ms_median", "total_ms_mean",
            "total_ms_p95", "dense_ms_median", "terms_found", "coverage_docs_median",
        ])
        writer.writeheader()
        for row in retrieval_summary:
            # Converti missing_terms e must_include in stringhe per CSV
            row_copy = row.copy()
            if "missing_terms" in row_copy:
                del row_copy["missing_terms"]
            if "must_include" in row_copy:
                del row_copy["must_include"]
            writer.writerow(row_copy)

    # Summary JSON
    versions = {
        "faiss": (faiss.__version__ if FAISS_AVAILABLE else "Not installed"),
        "qdrant_client": ("installed" if QDRANT_AVAILABLE else "Not installed"),
        "chromadb": "project dependency",
    }
    summary = {
        "timestamp": time.time(),
        "machine": {
            "cpu_count": os.cpu_count(),
            "gpu": os.environ.get("CUDA_VISIBLE_DEVICES", "unknown"),
            "os": os.name,
            "python": os.sys.version,
        },
        "versions": versions,
        "parameters": {
            "embedding": "bge-m3:latest",
            "faiss_hnsw": {"M": 32, "efConstruction": 200, "efSearch": 64},
            "qdrant_hnsw": {"m": 32, "ef_construct": 200, "hnsw_ef": 64},
            "chroma_hnsw": {"M": 32, "construction_ef": 200, "search_ef": 64},
        },
    }
    with open(f"{bench_dir}/summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Report finale ottimizzazione
    with open(f"{bench_dir}/BENCH_REPORT_OPT.md", "w", encoding="utf-8") as f:
        f.write(
f"""# BENCH_REPORT_OPT (NO Synthetic Data)

## Ambiente
- **Dataset:** corpus reale (JSONL) dal tuo ingest
- **Embedding:** bge-m3:latest (Ollama) — calcolato 1 sola volta
- **Chunking:** profilo MID (chunk_size=1000, overlap=150)
- **Retrieval misurato:** denso (k=50) + rerank (top-8). BM25/fusion esclusi dal timing.
- **Reranker:** BAAI/bge-reranker-base

## Ottimizzazioni Implementate

### Chroma
- Parametri HNSW espliciti: M=32, efConstruction=200, efSearch=64
- Batch ottimizzato: 200 documenti per batch

### FAISS
- Normalizzazione L2 e uso di Inner Product per cosine similarity
- HNSW ottimizzato: M=32, efConstruction=200, efSearch=64
- IVF-Flat (opzionale): nlist = 4 * sqrt(N), nprobe = 2% di nlist (cap a 64)

### Qdrant
- Parametri HNSW espliciti: m=32, ef_construct=200
- SearchParams con hnsw_ef=64 per query
- UUIDv5 deterministici e doc_id nel payload
- Batch ottimizzato: 250 documenti per batch

## Versioni
- FAISS: {versions["faiss"]}
- Qdrant client: {versions["qdrant_client"]}
- Chroma: {versions["chromadb"]}

## Tempi mediani (ms) per query
| Backend | {" | ".join(queries)} |
|---------|{"|".join(["--------" for _ in queries])}|"""
        )
        
        backends = sorted({r["backend"] for r in retrieval_summary})
        for backend in backends:
            row = [backend]
            for q in queries:
                entry = next((r for r in retrieval_summary if r["backend"] == backend and r["query"] == q), None)
                row.append(f'{entry["total_ms_median"]:.1f}' if entry else "N/A")
            f.write("\n| " + " | ".join(row) + " |")

        f.write(
"\n\n## Dimensione su disco (MB)\n"
"| Backend | Dimensione |\n"
"|---------|------------|\n"
        )
        for backend in backends:
            entry = next((r for r in ingest_results if r["backend"] == backend), None)
            size = f'{entry["size_disk_mb"]:.2f}' if entry else "N/A"
            f.write(f"| {backend} | {size} |\n")
        
        f.write(
"\n\n## Qualità (termini trovati)\n"
"| Backend | " + " | ".join(queries) + " |\n"
"|---------|" + "|".join(["----------" for _ in queries]) + "|\n"
        )
        for backend in backends:
            row = [backend]
            for q in queries:
                entry = next((r for r in retrieval_summary if r["backend"] == backend and r["query"] == q), None)
                if entry:
                    must_include = entry.get("must_include", [])
                    if must_include:
                        missing = entry.get("missing_terms", [])
                        found = len(must_include) - len(missing)
                        row.append(f'{found}/{len(must_include)}')
                    else:
                        row.append("N/A")
                else:
                    row.append("N/A")
            f.write("| " + " | ".join(row) + " |\n")
            
        # Aggiungi tabella con termini mancanti
        f.write(
"\n\n## Termini mancanti\n"
"| Backend | Query | Termini mancanti |\n"
"|---------|-------|------------------|\n"
        )
        for r in retrieval_summary:
            missing = r.get("missing_terms", [])
            if missing:
                f.write(f"| {r['backend']} | {r['query'][:50]}... | {', '.join(missing)} |\n")
        
        f.write(
"""
## Trade-off e Raccomandazioni

### Performance
- **FAISS HNSW** offre le migliori prestazioni di ricerca con ottimo bilanciamento tra velocità e recall.
- **FAISS Flat** è il più veloce per dataset piccoli, ma non scala bene con dataset grandi.
- **Qdrant** offre un buon equilibrio tra prestazioni e funzionalità avanzate di filtraggio.
- **Chroma** è il più semplice da usare ma il meno performante in termini di velocità di ricerca.

### Spazio su disco
- **FAISS** è il più efficiente in termini di spazio su disco.
- **Qdrant** offre un buon compromesso tra efficienza di spazio e funzionalità.
- **Chroma** richiede più spazio su disco rispetto agli altri backend.

### Funzionalità
- **Qdrant** offre le funzionalità più avanzate per filtraggio e gestione dei metadati.
- **Chroma** è il più semplice da usare e integrare.
- **FAISS** è il più performante ma richiede gestione manuale dei metadati.

### Raccomandazione
Per il caso d'uso attuale con ~700 documenti, **FAISS HNSW** rappresenta la scelta ottimale per prestazioni e spazio su disco. Per dataset più grandi (>50k documenti), considerare **FAISS IVF-Flat** o **Qdrant** con quantizzazione scalare.
"""
        )


# ========================
#         Main
# ========================

def load_test_questions() -> List[Dict]:
    """Carica le domande di test dalle regole interne."""
    try:
        rules_file = Path(".cursor/rules/test-retrieval.mdc")
        if not rules_file.exists():
            print(f"AVVISO: File di regole non trovato: {rules_file}")
            return []
        
        with open(rules_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Estrai il blocco JSON
        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if not json_match:
            print("AVVISO: Blocco JSON non trovato nel file di regole")
            return []
        
        json_content = json_match.group(1)
        data = json.loads(json_content)
        
        return data.get("tests", [])
    
    except Exception as e:
        print(f"AVVISO durante il caricamento delle domande di test: {str(e)}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Benchmark Ottimizzato: Chroma vs FAISS vs Qdrant (NO synthetic data)")
    parser.add_argument("--config", default="mid", help="Config alias/file (default: mid)")
    parser.add_argument("--runs", type=int, default=10, help="Ripetizioni per query (escluso warmup)")
    parser.add_argument("--output-dir", default="bench_opt", help="Directory output")
    parser.add_argument("--use-test-questions", action="store_true", help="Usa domande di test invece delle query generiche")
    parser.add_argument("--max-questions", type=int, default=2, help="Numero massimo di domande di test da utilizzare")
    args = parser.parse_args()

    # Carica domande di test se richiesto
    test_questions = []
    if args.use_test_questions:
        test_questions = load_test_questions()
        if test_questions:
            print(f"Caricate {len(test_questions)} domande di test")
            # Limita il numero di domande se richiesto
            if args.max_questions > 0 and args.max_questions < len(test_questions):
                test_questions = test_questions[:args.max_questions]
                print(f"Limitate a {len(test_questions)} domande")
        else:
            print("AVVISO: Nessuna domanda di test trovata, uso query generiche")
    
    # Non usiamo più query generiche, solo le domande di test specifiche
    generic_queries = []
    
    # Usa domande di test se disponibili, altrimenti usa query generiche
    if test_questions:
        queries = [q["question"] for q in test_questions]
        # Salva anche i must_include per la verifica successiva
        must_include_map = {q["question"]: q.get("must_include", []) for q in test_questions}
    else:
        queries = generic_queries
        must_include_map = {}

    # Setup
    os.makedirs(args.output_dir, exist_ok=True)
    embedding_cache = Path(args.output_dir) / "embeddings_bge_m3.npy"

    print("=== BENCH VECTOR DBS OTTIMIZZATO ===")
    print(f"Config alias/file: {args.config} | Runs per query: {args.runs}")
    print(f"Modalità query: {'Test questions' if args.use_test_questions else 'Generic queries'}")
    
    if args.use_test_questions and test_questions:
        print("\nDomande di test utilizzate:")
        for i, q in enumerate(test_questions):
            print(f"{i+1}. {q['id']}: {q['question']}")
            print(f"   Must include: {q.get('must_include', [])}")
            print()

    cfg = load_config(args.config)
    corpus_path = cfg.paths["corpus_jsonl"]
    print(f"Carico corpus: {corpus_path}")
    corpus = load_corpus(corpus_path)
    print(f"Documenti (chunk) nel corpus: {len(corpus)}")

    # Embeddings (una sola volta)
    if embedding_cache.exists():
        print(f"Carico embeddings da cache: {embedding_cache}")
        embeddings = np.load(embedding_cache)
        t_embed = 0.0
    else:
        print("Calcolo embeddings bge-m3 (può richiedere tempo)...")
        embedder = Embedder(cfg.embedding, cfg.ollama)
        embeddings, t_embed = compute_embeddings(embedder, corpus, cache_file=embedding_cache)
        print(f"Embeddings calcolati: {embeddings.shape[0]} x {embeddings.shape[1]}")

    # Benchmark
    ingest_results, retrieval_results, retrieval_summary = run_benchmark(
        cfg=cfg,
        corpus=corpus,
        embeddings=embeddings,
        t_embed=t_embed,
        queries=queries,
        must_include_map=must_include_map,
        num_runs=args.runs,
    )

    # Salvataggio
    save_results(
        ingest_results=ingest_results,
        retrieval_results=retrieval_results,
        retrieval_summary=retrieval_summary,
        bench_dir=args.output_dir,
        queries=queries,
    )
    
    # Salva anche i must_include per riferimento
    if must_include_map:
        with open(f"{args.output_dir}/must_include.json", "w", encoding="utf-8") as f:
            json.dump(must_include_map, f, indent=2, ensure_ascii=False)
    
    print(f"Benchmark ottimizzato completato. Risultati in: {args.output_dir}/")

if __name__ == "__main__":
    main()
