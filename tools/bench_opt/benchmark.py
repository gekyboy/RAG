#!/usr/bin/env python3
"""
Funzioni per il benchmark di retrieval.
"""

import os
import sys
import json
import time
import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
import statistics

# Import locale
try:
    from .vector_stores import VectorStore
except ImportError:
    # Quando eseguito direttamente
    from vector_stores import VectorStore

# Configurazione logging
logger = logging.getLogger(__name__)

def run_benchmark(
    store: VectorStore, 
    embedder, 
    reranker, 
    queries: List[str], 
    n_runs: int = 10, 
    n_warmup: int = 1,
    top_k_dense: int = 50,
    top_k_rerank: int = 8
) -> List[Dict]:
    """
    Esegue benchmark di ricerca su un backend vettoriale.
    
    Args:
        store: Backend vettoriale
        embedder: Embedder per calcolare i vettori di query
        reranker: Reranker per riordinare i risultati
        queries: Lista di query di test
        n_runs: Numero di esecuzioni per query
        n_warmup: Numero di esecuzioni di warmup (non contate nei risultati)
        top_k_dense: Numero di risultati da restituire nella ricerca densa
        top_k_rerank: Numero di risultati da restituire dopo il reranking
    
    Returns:
        Lista di risultati per ogni query e run
    """
    results = []
    
    try:
        # Inizializza store
        store.initialize()
        store._is_initialized = True
        
        # Esegui benchmark per ogni query
        for query_idx, query in enumerate(queries):
            logger.info(f"Query {query_idx+1}/{len(queries)}: '{query}'")
            
            # Calcola embedding della query
            query_vector = embedder.encode_query(query)
            
            # Normalizza il vettore di query
            norm = np.linalg.norm(query_vector)
            if norm > 0:
                query_vector = query_vector / norm
            
            # Esegui warmup
            for _ in range(n_warmup):
                _, _ = store.search(query_vector, top_k=top_k_dense)
            
            # Esegui runs
            for run in range(n_runs):
                # Dense search
                t_dense_start = time.perf_counter()
                t_dense, dense_hits = store.search(query_vector, top_k=top_k_dense)
                t_dense_end = time.perf_counter()
                
                # Reranking
                t_rerank_start = time.perf_counter()
                if reranker:
                    reranked_hits = reranker.rerank(query, dense_hits, top_k=top_k_rerank)
                else:
                    reranked_hits = dense_hits[:top_k_rerank]
                t_rerank_end = time.perf_counter()
                
                # Calcola tempi
                t_dense_ms = t_dense * 1000
                t_rerank_ms = (t_rerank_end - t_rerank_start) * 1000
                t_total_ms = (t_rerank_end - t_dense_start) * 1000
                
                # Salva risultati
                result = {
                    "backend": store.name,
                    "query_idx": query_idx,
                    "query": query,
                    "run": run,
                    "t_dense_ms": t_dense_ms,
                    "t_rerank_ms": t_rerank_ms,
                    "t_total_ms": t_total_ms,
                    "n_dense_hits": len(dense_hits),
                    "n_reranked_hits": len(reranked_hits)
                }
                results.append(result)
                
                logger.debug(f"Run {run+1}/{n_runs}: dense={t_dense_ms:.2f}ms, rerank={t_rerank_ms:.2f}ms, total={t_total_ms:.2f}ms")
            
            # Log medie per query
            dense_times = [r["t_dense_ms"] for r in results if r["query_idx"] == query_idx]
            rerank_times = [r["t_rerank_ms"] for r in results if r["query_idx"] == query_idx]
            total_times = [r["t_total_ms"] for r in results if r["query_idx"] == query_idx]
            
            logger.info(f"  Dense: {statistics.mean(dense_times):.2f}ms (median: {statistics.median(dense_times):.2f}ms)")
            logger.info(f"  Rerank: {statistics.mean(rerank_times):.2f}ms (median: {statistics.median(rerank_times):.2f}ms)")
            logger.info(f"  Total: {statistics.mean(total_times):.2f}ms (median: {statistics.median(total_times):.2f}ms)")
    finally:
        # Chiudi store
        if store._is_initialized:
            store.close()
    
    return results

def calculate_summary(results: List[Dict]) -> Dict:
    """
    Calcola statistiche riassuntive dai risultati del benchmark.
    
    Args:
        results: Lista di risultati del benchmark
    
    Returns:
        Dizionario con statistiche riassuntive
    """
    summary = {}
    
    # Raggruppa per backend
    backend_results = {}
    for result in results:
        backend = result["backend"]
        if backend not in backend_results:
            backend_results[backend] = []
        backend_results[backend].append(result)
    
    # Calcola statistiche per backend
    for backend, backend_data in backend_results.items():
        dense_times = [r["t_dense_ms"] for r in backend_data]
        rerank_times = [r["t_rerank_ms"] for r in backend_data]
        total_times = [r["t_total_ms"] for r in backend_data]
        
        summary[backend] = {
            "dense_ms_mean": statistics.mean(dense_times),
            "dense_ms_median": statistics.median(dense_times),
            "dense_ms_p95": np.percentile(dense_times, 95),
            "rerank_ms_mean": statistics.mean(rerank_times),
            "rerank_ms_median": statistics.median(rerank_times),
            "rerank_ms_p95": np.percentile(rerank_times, 95),
            "total_ms_mean": statistics.mean(total_times),
            "total_ms_median": statistics.median(total_times),
            "total_ms_p95": np.percentile(total_times, 95),
            "n_runs": len(backend_data),
            "n_queries": len(set(r["query_idx"] for r in backend_data))
        }
    
    return summary

def save_results(results: List[Dict], summary: Dict, output_dir: str = "bench_opt"):
    """
    Salva i risultati del benchmark in file CSV e JSON.
    
    Args:
        results: Lista di risultati del benchmark
        summary: Dizionario con statistiche riassuntive
        output_dir: Directory di output
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Salva risultati dettagliati in CSV
    results_file = output_dir / "retrieval_results.csv"
    with open(results_file, "w", encoding="utf-8") as f:
        f.write("backend,query_idx,query,run,t_dense_ms,t_rerank_ms,t_total_ms,n_dense_hits,n_reranked_hits\n")
        for r in results:
            f.write(f"{r['backend']},{r['query_idx']},\"{r['query']}\",{r['run']},{r['t_dense_ms']:.4f},{r['t_rerank_ms']:.4f},{r['t_total_ms']:.4f},{r['n_dense_hits']},{r['n_reranked_hits']}\n")
    
    # Salva summary in CSV
    summary_file = output_dir / "retrieval_summary.csv"
    with open(summary_file, "w", encoding="utf-8") as f:
        f.write("backend,dense_ms_mean,dense_ms_median,dense_ms_p95,rerank_ms_mean,rerank_ms_median,rerank_ms_p95,total_ms_mean,total_ms_median,total_ms_p95\n")
        for backend, stats in summary.items():
            f.write(f"{backend},{stats['dense_ms_mean']:.4f},{stats['dense_ms_median']:.4f},{stats['dense_ms_p95']:.4f},{stats['rerank_ms_mean']:.4f},{stats['rerank_ms_median']:.4f},{stats['rerank_ms_p95']:.4f},{stats['total_ms_mean']:.4f},{stats['total_ms_median']:.4f},{stats['total_ms_p95']:.4f}\n")
    
    # Salva summary completo in JSON
    json_file = output_dir / "summary.json"
    full_summary = {
        "timestamp": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "benchmark": {
            "n_runs": len(results) // len(set(r["query_idx"] for r in results)) // len(set(r["backend"] for r in results)),
            "n_queries": len(set(r["query_idx"] for r in results)),
            "n_backends": len(set(r["backend"] for r in results)),
            "queries": list(set(r["query"] for r in results))
        },
        "summary": summary
    }
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(full_summary, f, indent=2)
    
    logger.info(f"Risultati salvati in {results_file}, {summary_file} e {json_file}")
