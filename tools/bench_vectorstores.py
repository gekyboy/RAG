#!/usr/bin/env python3
"""
Benchmark Vector DBs: Chroma vs FAISS vs Qdrant
- SOLO dati reali (NO HyDE / NO synthetic)
- Stesso corpus, stessi chunk, stesso embedding (bge-m3 via Ollama)
- Misure separate per: embedding, upsert, search (dense), rerank
- BM25/fusion non inclusi nelle latenze (uguali per tutti e fuori dallo scopo "DB")
"""

import os
import time
import json
import csv
import argparse
import statistics
import sys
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
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff
    QDRANT_AVAILABLE = True
except Exception:
    QDRANT_AVAILABLE = False
    print("AVVISO: Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

# --- Costanti benchmark ---
BENCH_DIR = Path("bench")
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

        self.collection = self.client.create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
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
            
        t0 = time.perf_counter()
        self.collection.add(
            ids=ids,
            documents=texts,
            metadatas=flat_metadatas,
            embeddings=embeddings.tolist(),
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
    """Wrapper FAISS. Supporta Flat (IP) e HNSW (IP se disponibile, fallback L2 su vettori normalizzati)."""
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

    def _create_index(self, dim: int):
        # preferisci Inner Product per cosine su vettori normalizzati
        if self.index_type == "Flat":
            self.index = faiss.IndexFlatIP(dim)  # exact, similarity = inner product
        elif self.index_type == "HNSW":
            # prova a creare HNSW con metrica IP (nuove versioni)
            try:
                self.index = faiss.IndexHNSWFlat(dim, 32, faiss.METRIC_INNER_PRODUCT)  # M=32
            except Exception:
                # fallback: L2 (su vettori normalizzati è correlato)
                self.index = faiss.IndexHNSWFlat(dim, 32)
            self.index.hnsw.efConstruction = 200
            self.index.hnsw.efSearch = 64
        else:
            raise ValueError(f"Tipo indice FAISS non supportato: {self.index_type}")

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings: np.ndarray) -> float:
        if self.index is None:
            vec_dim = int(embeddings.shape[1])
            self._create_index(vec_dim)

        # mantieni ordini allineati
        self._ids = list(ids)
        self._texts = list(texts)
        self._metas = list(metadatas)

        t0 = time.perf_counter()
        self.index.add(embeddings.astype(np.float32))
        # persistenza opzionale
        if self.persist_dir:
            faiss.write_index(self.index, f"{self.persist_dir}/{self.collection_name}.index")
            with open(f"{self.persist_dir}/{self.collection_name}_docmap.json", "w", encoding="utf-8") as f:
                json.dump({"ids": self._ids}, f, ensure_ascii=False)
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
    """Wrapper Qdrant (server locale)."""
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
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=self.vec_dim, distance=Distance.COSINE),
                hnsw_config=HnswConfigDiff(m=16, ef_construct=200),
            )

        # Qdrant int/uuid/string supportati; usiamo string id
        points = []
        for i, doc_id in enumerate(ids):
            payload = {"text": texts[i]}
            payload.update(metadatas[i] if isinstance(metadatas[i], dict) else {})
            points.append({"id": i, "vector": embeddings[i].astype(float).tolist(), "payload": {"original_id": doc_id, **payload}})

        t0 = time.perf_counter()
        self.client.upsert(collection_name=self.collection_name, points=points)
        return time.perf_counter() - t0

    def search(self, query_vector: np.ndarray, top_k: int = 10) -> Tuple[float, List[Dict]]:
        t0 = time.perf_counter()
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector.astype(float).tolist(),
            limit=top_k,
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
    corpus = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                corpus.append(json.loads(line))
    return corpus

def compute_embeddings(embedder: Embedder, corpus: List[Dict], cache_file: Optional[Path] = None) -> Tuple[np.ndarray, float]:
    texts = [doc["text"] for doc in corpus]

    t0 = time.perf_counter()
    embs = embedder.encode_docs(texts)
    t_embed = time.perf_counter() - t0

    # normalizzazione numericamente stabile
    embs = embs.astype(np.float32)
    norms = np.linalg.norm(embs, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    embs = embs / norms

    if cache_file:
        np.save(cache_file, embs)
        with open(cache_file.with_suffix(".json"), "w", encoding="utf-8") as f:
            json.dump([doc["id"] for doc in corpus], f)
    return embs, t_embed

def check_hit_metrics(results: List[Dict]) -> Tuple[bool, bool, int]:
    """
    Calcola (hit_MR, hit_PS6, coverage_docs) sui top-10 risultati già rerankati.
    Nota: il controllo su PS §6 richiede che l'id o i metadati includano info di sezione/pagina.
    """
    unique_docs = set()
    hit_MR = False
    hit_PS6 = False
    for r in results:
        doc_id = str(r.get("id", ""))
        unique_docs.add(doc_id)
        if any(x in doc_id for x in ("MR-10_01", "MR-10_02", "MR-10_03")):
            hit_MR = True
        # Se la granularità "§6" non è nell'id, questo controllo potrà risultare False anche se il testo è presente.
        if ("PS-10_01" in doc_id) and ("§6" in doc_id):
            hit_PS6 = True
    return hit_MR, hit_PS6, len(unique_docs)

# ========================
#     Benchmark core
# ========================

def run_benchmark(
    cfg,
    corpus: List[Dict],
    embeddings: np.ndarray,
    t_embed: float,
    queries: List[str],
    num_runs: int = 10,
) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    # estrai campi base (ordine consistente)
    ids = [str(doc["id"]) for doc in corpus]
    texts = [doc["text"] for doc in corpus]
    metadatas = [doc.get("metadata", {}) for doc in corpus]

    vec_dim = int(embeddings.shape[1])
    n_vectors = len(ids)

    stores = []

    # Chroma baseline
    stores.append(ChromaBenchStore(persist_dir="data/bench_chroma", collection_name="bench_mid_m3_chroma"))

    # FAISS Flat & HNSW (se disponibili)
    if FAISS_AVAILABLE:
        stores.append(FaissBenchStore(index_type="Flat", collection_name="bench_mid_m3_faiss_flat", persist_dir="data/bench_faiss"))
        stores.append(FaissBenchStore(index_type="HNSW", collection_name="bench_mid_m3_faiss_hnsw", persist_dir="data/bench_faiss"))

    # Qdrant locale (se disponibile e raggiungibile)
    if QDRANT_AVAILABLE:
        try:
            stores.append(QdrantBenchStore(host=QDRANT_HOST, port=QDRANT_PORT, collection_name="bench_mid_m3_qdrant"))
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
            hit_MR, hit_PS6, coverage_docs = check_hit_metrics(all_top10[mid_idx])

            retrieval_summary.append({
                "backend": store.name,
                "query": query,
                "runs": num_runs,
                "total_ms_median": median_total,
                "total_ms_mean": mean_total,
                "total_ms_p95": p95_total,
                "dense_ms_median": median_dense,
                "hit_MR": hit_MR,
                "hit_PS6": hit_PS6,
                "coverage_docs_median": coverage_docs,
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
            "total_ms_p95", "dense_ms_median", "hit_MR", "hit_PS6", "coverage_docs_median",
        ])
        writer.writeheader()
        for row in retrieval_summary:
            writer.writerow(row)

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
            "qdrant_hnsw": {"m": 16, "ef_construct": 200},
        },
    }
    with open(f"{bench_dir}/summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # README con tabelle pronte
    backends = sorted({r["backend"] for r in retrieval_summary})
    with open(f"{bench_dir}/README.md", "w", encoding="utf-8") as f:
        f.write(
f"""# Benchmark Vector Databases (NO Synthetic Data)

## Configurazione
- **Dataset:** corpus reale (JSONL) dal tuo ingest
- **Embedding:** bge-m3:latest (Ollama) — calcolato 1 sola volta
- **Chunking:** profilo MID (chunk_size=1000, overlap=150)
- **Retrieval misurato:** denso (k=50) + rerank (top-8). BM25/fusion esclusi dal timing.
- **Reranker:** BAAI/bge-reranker-base

## Versioni
- FAISS: {versions["faiss"]}
- Qdrant client: {versions["qdrant_client"]}
- Chroma: {versions["chromadb"]}

## Tempi mediani (ms) per query
| Backend | {" | ".join(queries)} |
|---------|{"|".join(["--------" for _ in queries])}|"""
        )
        for backend in backends:
            row = [backend]
            for q in queries:
                entry = next((r for r in retrieval_summary if r["backend"] == backend and r["query"] == q), None)
                row.append(f'{entry["total_ms_median"]:.1f}' if entry else "N/A")
            f.write("\n| " + " | ".join(row) + " |")

        f.write(
"\n\n## Qualità (hit_MR / hit_PS6)\n"
"| Backend | " + " | ".join(queries) + " |\n"
"|---------|" + "|".join(["----------" for _ in queries]) + "|\n"
        )
        for backend in backends:
            row = [backend]
            for q in queries:
                entry = next((r for r in retrieval_summary if r["backend"] == backend and r["query"] == q), None)
                row.append(f'{entry["hit_MR"]}/{entry["hit_PS6"]}' if entry else "N/A")
            f.write("| " + " | ".join(row) + " |\n")

# ========================
#         Main
# ========================

def main():
    parser = argparse.ArgumentParser(description="Benchmark Chroma vs FAISS vs Qdrant (NO synthetic data)")
    parser.add_argument("--config", default="mid", help="Config alias/file (default: mid)")
    parser.add_argument("--runs", type=int, default=10, help="Ripetizioni per query (escluso warmup)")
    parser.add_argument("--output-dir", default="bench", help="Directory output")
    args = parser.parse_args()

    queries = [
        "kaizen",
        "quando Quick vs Standard",
        "campi del Major Kaizen",
        "§6 miglioramento continuo",
    ]

    # Setup
    os.makedirs(args.output_dir, exist_ok=True)
    embedding_cache = Path(args.output_dir) / "embeddings_bge_m3.npy"

    print("=== BENCH VECTOR DBS ===")
    print(f"Config alias/file: {args.config} | Runs per query: {args.runs}")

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
    print(f"Benchmark completato. Risultati in: {args.output_dir}/")

if __name__ == "__main__":
    main()
