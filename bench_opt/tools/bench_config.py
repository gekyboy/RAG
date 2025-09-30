#!/usr/bin/env python3
"""
Configurazione centralizzata per il benchmark ottimizzato.
"""

import os
import yaml
from typing import Dict, Any

# Paths principali
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
CONFIG_PATH = os.path.join(ROOT_DIR, "rag_local/config.smart.quality.yaml")
BENCH_DIR = os.path.join(ROOT_DIR, "bench_opt")
TESTS_PATH = os.path.join(BENCH_DIR, "tests.json")

# Parametri ottimizzati per backend vettoriali
BACKEND_CONFIG = {
    "chroma": {
        "hnsw_space": "cosine",
        "hnsw_M": 32,
        "hnsw_construction_ef": 200,
        "hnsw_search_ef": 64,
        "collection_name": "bench_mid_m3_chroma",
        "persist_dir": os.path.join(BENCH_DIR, "chroma")
    },
    "faiss": {
        "M": 32,
        "efConstruction": 200,
        "efSearch": 64,
        "collection_name": "bench_mid_m3_faiss_hnsw",
        "persist_dir": os.path.join(BENCH_DIR, "faiss")
    },
    "qdrant": {
        "host": "localhost",
        "port": 6333,
        "m": 32,
        "ef_construct": 200,
        "ef_search": 64,
        "collection_name": "bench_mid_m3_qdrant"
    }
}

# Parametri per embedding
EMBEDDING_CONFIG = {
    "model": "bge-m3:latest",  # Override rispetto alla configurazione
    "ollama_host": "http://localhost",
    "ollama_port": 11434,
    "concurrency": 4,
    "batch_size": 8,
    "retries": 3,
    "retry_delay": 1.0
}

# Parametri per reranker
RERANKER_CONFIG = {
    "model": "BAAI/bge-reranker-base",
    "device": "cuda",
    "top_k": 10
}

# Parametri per generazione risposte
GENERATOR_CONFIG = {
    "model": "llama3.1:8b-instruct-q4_K_M",
    "temperature": 0.2,
    "max_tokens": 1024,
    "system_prompt": """Sei un assistente in italiano. Rispondi citando le fonti come (NomeFile.pdf, p.X).
Se incerto, chiedi chiarimenti e non inventare dati.
Devi essere conciso e diretto e rispondere unicamente con le informazioni contenute nei documenti.
Alla fine di ogni paragrafo informativo, inserisci citazioni in forma: (NomeFile.pdf, p. X)
Se più pagine: (NomeFile.pdf, pp. X-Y).
Se non trovi evidenza documentale, dillo esplicitamente e non inventare.
Cita i termini esatti richiesti."""
}

# Parametri per benchmark
BENCHMARK_CONFIG = {
    "top_k_dense": 50,
    "top_k_rerank": 8,
    "runs_per_query": 10,
    "warmup_runs": 1
}

# Output paths
OUTPUT_PATHS = {
    "ingest_results": os.path.join(BENCH_DIR, "ingest_results.csv"),
    "retrieval_results": os.path.join(BENCH_DIR, "retrieval_results.csv"),
    "retrieval_summary": os.path.join(BENCH_DIR, "retrieval_summary.csv"),
    "summary_json": os.path.join(BENCH_DIR, "summary.json"),
    "qa_dir": os.path.join(BENCH_DIR, "qa"),
    "answers_dir": os.path.join(BENCH_DIR, "qa", "answers"),
    "metrics_dir": os.path.join(BENCH_DIR, "qa", "metrics"),
    "report": os.path.join(BENCH_DIR, "BENCH_REPORT_OPT.md"),
    "eval_checklist": os.path.join(BENCH_DIR, "EVAL_CHECKLIST.md"),
    "errors_dir": os.path.join(BENCH_DIR, "errors")
}

def load_config() -> Dict[str, Any]:
    """Carica la configurazione da file YAML."""
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    return config

def get_paths_from_config() -> Dict[str, str]:
    """Estrae i paths dalla configurazione."""
    config = load_config()
    return {
        "pdf_dir": os.path.join(ROOT_DIR, config["paths"]["pdf_dir"]),
        "corpus_jsonl": os.path.join(ROOT_DIR, config["paths"]["corpus_jsonl"]),
        "persist_dir": os.path.join(ROOT_DIR, config["paths"]["persist_dir"])
    }

def create_output_dirs():
    """Crea le directory di output necessarie."""
    for path in OUTPUT_PATHS.values():
        if path.endswith(".csv") or path.endswith(".json") or path.endswith(".md"):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        else:
            os.makedirs(path, exist_ok=True)
    
    # Crea sottodirectory per backend
    for backend in ["chroma", "faiss", "qdrant"]:
        os.makedirs(os.path.join(OUTPUT_PATHS["answers_dir"], backend), exist_ok=True)
        
    # Crea directory per errori
    os.makedirs(OUTPUT_PATHS["errors_dir"], exist_ok=True)

if __name__ == "__main__":
    # Test di caricamento configurazione
    config = load_config()
    paths = get_paths_from_config()
    print(f"Configurazione caricata da: {CONFIG_PATH}")
    print(f"PDF dir: {paths['pdf_dir']}")
    print(f"Corpus JSONL: {paths['corpus_jsonl']}")
    print(f"Persist dir: {paths['persist_dir']}")
    
    # Crea directory di output
    create_output_dirs()
    print("Directory di output create")
