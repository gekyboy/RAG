#!/usr/bin/env python3
"""
Script per eseguire il benchmark completo dei backend vettoriali.
"""

import os
import sys
import logging
import argparse
from pathlib import Path

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import bench_opt
sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from bench_opt.vector_stores import ChromaStore, FaissStore, QdrantStore
from bench_opt.benchmark import run_benchmark, calculate_summary, save_results

# Import progetto
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.reranker import Reranker

# Costanti
BENCH_DIR = Path("bench_opt")
CHROMA_COLLECTION = "bench_mid_m3_chroma"
FAISS_FLAT_INDEX = "bench_mid_m3_faiss_flat"
FAISS_HNSW_INDEX = "bench_mid_m3_faiss_hnsw"
QDRANT_COLLECTION = "bench_mid_m3_qdrant"

# Test queries
TEST_QUERIES = [
    "Qual è lo scopo del controllo visivo delle saldature?",
    "Come si dimensionano fori/asole nel file di taglio?",
    "Quali classi di importanza usa OVV per le caratteristiche di prodotto?",
    "Nella valutazione statica fornitori, qual è il punteggio massimo?",
    "Nel controllo in produzione, cosa succede ai prodotti non conformi?"
]

def main():
    """Esegue il benchmark di retrieval."""
    parser = argparse.ArgumentParser(description="Benchmark di retrieval per backend vettoriali")
    parser.add_argument("--config", type=str, default="quality", help="Profilo di configurazione (fast, quality)")
    parser.add_argument("--embedding-model", type=str, default="bge-m3:latest", help="Modello di embedding")
    parser.add_argument("--backends", type=str, default="chroma,faiss_hnsw,qdrant", 
                        help="Backend da testare (separati da virgola)")
    parser.add_argument("--runs", type=int, default=10, help="Numero di esecuzioni per query")
    parser.add_argument("--warmup", type=int, default=1, help="Numero di esecuzioni di warmup")
    parser.add_argument("--top-k-dense", type=int, default=50, help="Numero di risultati per ricerca densa")
    parser.add_argument("--top-k-rerank", type=int, default=8, help="Numero di risultati dopo reranking")
    parser.add_argument("--output-dir", type=str, default="bench_opt", help="Directory di output")
    parser.add_argument("--queries", type=str, help="File JSON con query di test")
    
    args = parser.parse_args()
    
    logger.info("=== BENCHMARK RETRIEVAL ===")
    logger.info(f"Configurazione: {args.config}")
    logger.info(f"Backend: {args.backends}")
    logger.info(f"Modello embedding: {args.embedding_model}")
    logger.info(f"Runs: {args.runs} (warmup: {args.warmup})")
    
    # Carica configurazione
    cfg = load_config(args.config)
    
    # Override del modello di embedding se specificato
    if args.embedding_model:
        cfg.embedding["model_name"] = args.embedding_model
    
    # Inizializza embedder
    embedder = Embedder(cfg_embedding=dict(cfg.embedding), cfg_ollama=dict(cfg.ollama))
    
    # Inizializza reranker
    reranker = Reranker(cfg_reranker=dict(cfg.reranker), cfg_ollama=dict(cfg.ollama))
    
    # Carica query di test
    import json
    queries = TEST_QUERIES
    if args.queries:
        try:
            with open(args.queries, 'r', encoding='utf-8') as f:
                queries_data = json.load(f)
                if "queries" in queries_data:
                    queries = queries_data["queries"]
                elif "tests" in queries_data:
                    queries = [test["question"] for test in queries_data["tests"]]
        except Exception as e:
            logger.error(f"Errore nel caricamento delle query di test: {e}")
    
    logger.info(f"Query di test: {len(queries)}")
    
    # Prepara backend
    backends = [b.strip() for b in args.backends.split(",")]
    stores = []
    
    if "chroma" in backends:
        try:
            import chromadb
            stores.append(ChromaStore(
                persist_dir=str(Path(args.output_dir) / "chroma"),
                collection_name=CHROMA_COLLECTION
            ))
        except ImportError:
            logger.error("ChromaDB non disponibile. Installa: `pip install chromadb`.")
    
    if "faiss_flat" in backends:
        try:
            import faiss
            stores.append(FaissStore(
                index_path=str(Path(args.output_dir) / "faiss" / f"{FAISS_FLAT_INDEX}.index"),
                metadata_path=str(Path(args.output_dir) / "faiss" / f"{FAISS_FLAT_INDEX}_docmap.json"),
                index_type="flat"
            ))
        except ImportError:
            logger.error("FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")
    
    if "faiss_hnsw" in backends:
        try:
            import faiss
            stores.append(FaissStore(
                index_path=str(Path(args.output_dir) / "faiss" / f"{FAISS_HNSW_INDEX}.index"),
                metadata_path=str(Path(args.output_dir) / "faiss" / f"{FAISS_HNSW_INDEX}_docmap.json"),
                index_type="hnsw"
            ))
        except ImportError:
            logger.error("FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")
    
    if "qdrant" in backends:
        try:
            from qdrant_client import QdrantClient
            stores.append(QdrantStore(
                host="localhost",
                port=6333,
                collection_name=QDRANT_COLLECTION
            ))
        except ImportError:
            logger.error("Qdrant client non disponibile. Installa: `pip install qdrant-client`.")
    
    if not stores:
        logger.error("Nessun backend disponibile per il benchmark.")
        return 1
    
    # Esegui benchmark
    all_results = []
    for store in stores:
        logger.info(f"\n=== BENCHMARK {store.name.upper()} ===")
        try:
            results = run_benchmark(
                store=store,
                embedder=embedder,
                reranker=reranker,
                queries=queries,
                n_runs=args.runs,
                n_warmup=args.warmup,
                top_k_dense=args.top_k_dense,
                top_k_rerank=args.top_k_rerank
            )
            all_results.extend(results)
        except Exception as e:
            logger.error(f"Errore durante il benchmark di {store.name}: {e}")
    
    # Calcola e salva risultati
    if all_results:
        summary = calculate_summary(all_results)
        save_results(all_results, summary, output_dir=args.output_dir)
        
        # Log summary
        logger.info("\n=== RETRIEVAL_SUMMARY ===")
        logger.info(f"{'Backend':<12} | {'Dense (ms)':<20} | {'Rerank (ms)':<20} | {'Total (ms)':<20}")
        logger.info("-" * 80)
        
        for backend, stats in summary.items():
            dense_stats = f"med={stats['dense_ms_median']:.2f}, p95={stats['dense_ms_p95']:.2f}"
            rerank_stats = f"med={stats['rerank_ms_median']:.2f}, p95={stats['rerank_ms_p95']:.2f}"
            total_stats = f"med={stats['total_ms_median']:.2f}, p95={stats['total_ms_p95']:.2f}"
            logger.info(f"{backend:<12} | {dense_stats:<20} | {rerank_stats:<20} | {total_stats:<20}")
        
        return 0
    else:
        logger.error("Nessun risultato di benchmark disponibile.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
