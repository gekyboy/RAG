#!/usr/bin/env python3
"""
Vettorializzazione completa di PDF con smart chunking e metadati.
"""

import os
import sys
import json
import time
import logging
import argparse
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
from pathlib import Path
from tqdm import tqdm

# Import configurazione
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.bench_config import get_paths_from_config, OUTPUT_PATHS, EMBEDDING_CONFIG
from tools.bench_vectorstores import compute_embeddings, ChromaBenchStore, FaissBenchStore, QdrantBenchStore

# Import RAG local
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from rag_local.rag.pdf_ingest import extract_text_from_pdf, build_corpus

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def vectorize_pdfs(config_path: str, recreate: bool = True, skip_backends: List[str] = None) -> Dict[str, Any]:
    """
    Esegue la vettorializzazione completa dei PDF.
    
    Args:
        config_path: Path al file di configurazione
        recreate: Se True, ricrea gli indici esistenti
        skip_backends: Lista di backend da saltare
        
    Returns:
        Dizionario con statistiche di vettorializzazione
    """
    # Carica configurazione
    import yaml
    with open(config_path, 'r') as f:
        cfg = yaml.safe_load(f)
    
    # Paths
    paths = get_paths_from_config()
    pdf_dir = paths["pdf_dir"]
    corpus_path = paths["corpus_jsonl"]
    
    # Statistiche
    stats = {
        "start_time": time.time(),
        "pdf_count": 0,
        "page_count": 0,
        "chunk_count": 0,
        "t_ingest_s": 0,
        "t_embed_s": 0,
        "backends": {}
    }
    
    # 1. Ingest PDF con smart chunking
    logger.info(f"Importazione PDF da {pdf_dir}")
    start_ingest = time.time()
    
    # Modifica cfg per usare bge-m3:latest
    if "embedding" in cfg and "model_name" in cfg["embedding"]:
        cfg["embedding"]["model_name"] = EMBEDDING_CONFIG["model"]
    
    # Esegui build_corpus
    corpus = build_corpus(
        pdf_dir=pdf_dir,
        ingest_cfg=cfg["ingest"],
        splitter_cfg=cfg.get("splitter", {}),
        metadata_cfg=cfg.get("metadata", {}),
        ollama_cfg=cfg.get("ollama", {}),
        output_path=corpus_path
    )
    
    stats["t_ingest_s"] = time.time() - start_ingest
    stats["pdf_count"] = len(os.listdir(pdf_dir))
    stats["chunk_count"] = len(corpus)
    
    # Estrai dati per embedding e storage
    ids = [doc["id"] for doc in corpus]
    texts = [doc["text"] for doc in corpus]
    metadatas = [doc.get("metadata", {}) for doc in corpus]
    
    # Conta pagine
    page_set = set()
    for meta in metadatas:
        if "page" in meta:
            page_set.add(meta["page"])
    stats["page_count"] = len(page_set)
    
    # Verifica metadati minimi
    for i, meta in enumerate(metadatas):
        if "pdf_file" not in meta and "source" in meta:
            source = meta["source"]
            if isinstance(source, str) and source.endswith(".pdf"):
                metadatas[i]["pdf_file"] = os.path.basename(source)
        
        # Assicura presenza di metadati minimi
        for key in ["pdf_file", "page", "title", "section", "doc_id"]:
            if key not in meta:
                if key == "doc_id":
                    metadatas[i][key] = ids[i]
                elif key == "title" and "pdf_file" in meta:
                    metadatas[i][key] = meta["pdf_file"].replace(".pdf", "")
                elif key == "section":
                    metadatas[i][key] = ""
                elif key == "page" and "source" in meta and "#page=" in meta["source"]:
                    # Estrai numero pagina da source
                    try:
                        page_str = meta["source"].split("#page=")[1].split("&")[0]
                        metadatas[i][key] = int(page_str)
                    except:
                        metadatas[i][key] = 1
                elif key == "page":
                    metadatas[i][key] = 1
    
    # 2. Calcola embeddings
    logger.info(f"Calcolo embeddings per {len(texts)} chunk")
    start_embed = time.time()
    embeddings = compute_embeddings(texts, model_name=EMBEDDING_CONFIG["model"])
    stats["t_embed_s"] = time.time() - start_embed
    stats["embedding_dim"] = embeddings.shape[1]
    
    # Salva embeddings per riuso
    os.makedirs(OUTPUT_PATHS["qa_dir"], exist_ok=True)
    np.save(os.path.join(OUTPUT_PATHS["qa_dir"], "embeddings.npy"), embeddings)
    with open(os.path.join(OUTPUT_PATHS["qa_dir"], "embeddings_meta.json"), 'w') as f:
        json.dump({"ids": ids, "shape": embeddings.shape.tolist()}, f)
    
    # 3. Upsert nei backend
    skip_backends = skip_backends or []
    
    # Chroma
    if "chroma" not in skip_backends:
        try:
            logger.info("Inserimento in Chroma")
            start_time = time.time()
            chroma_store = ChromaBenchStore(recreate=recreate)
            t_add = chroma_store.add(ids, texts, metadatas, embeddings)
            stats["backends"]["chroma"] = {
                "t_add_s": t_add,
                "docs_per_sec": len(ids) / t_add if t_add > 0 else 0
            }
        except Exception as e:
            logger.error(f"Errore durante inserimento in Chroma: {e}")
            stats["backends"]["chroma"] = {"error": str(e)}
    
    # FAISS
    if "faiss" not in skip_backends:
        try:
            logger.info("Inserimento in FAISS")
            start_time = time.time()
            faiss_store = FaissBenchStore(recreate=recreate)
            t_add = faiss_store.add(ids, texts, metadatas, embeddings)
            stats["backends"]["faiss"] = {
                "t_add_s": t_add,
                "docs_per_sec": len(ids) / t_add if t_add > 0 else 0
            }
        except Exception as e:
            logger.error(f"Errore durante inserimento in FAISS: {e}")
            stats["backends"]["faiss"] = {"error": str(e)}
    
    # Qdrant
    if "qdrant" not in skip_backends:
        try:
            logger.info("Inserimento in Qdrant")
            start_time = time.time()
            qdrant_store = QdrantBenchStore(recreate=recreate)
            t_add = qdrant_store.add(ids, texts, metadatas, embeddings)
            stats["backends"]["qdrant"] = {
                "t_add_s": t_add,
                "docs_per_sec": len(ids) / t_add if t_add > 0 else 0
            }
        except Exception as e:
            logger.error(f"Errore durante inserimento in Qdrant: {e}")
            stats["backends"]["qdrant"] = {"error": str(e)}
    
    # Calcola tempo totale
    stats["total_time_s"] = time.time() - stats["start_time"]
    
    # Salva risultati
    save_results(stats)
    
    return stats

def save_results(stats: Dict[str, Any]):
    """
    Salva risultati di vettorializzazione.
    
    Args:
        stats: Statistiche di vettorializzazione
    """
    # Crea CSV
    results = []
    for backend, backend_stats in stats["backends"].items():
        if "error" in backend_stats:
            continue
            
        results.append({
            "backend": backend,
            "chunk_count": stats["chunk_count"],
            "t_add_s": backend_stats["t_add_s"],
            "docs_per_sec": backend_stats["docs_per_sec"]
        })
    
    # Salva CSV
    if results:
        df = pd.DataFrame(results)
        df.to_csv(OUTPUT_PATHS["ingest_results"], index=False)
    
    # Salva JSON
    with open(os.path.join(OUTPUT_PATHS["qa_dir"], "ingest_results.json"), 'w') as f:
        json.dump(stats, f, indent=2)
    
    # Log risultati
    logger.info(f"Vettorializzazione completata in {stats['total_time_s']:.2f}s")
    logger.info(f"PDF processati: {stats['pdf_count']}")
    logger.info(f"Pagine processate: {stats['page_count']}")
    logger.info(f"Chunk generati: {stats['chunk_count']}")
    logger.info(f"Tempo ingest: {stats['t_ingest_s']:.2f}s")
    logger.info(f"Tempo embedding: {stats['t_embed_s']:.2f}s")
    
    for backend, backend_stats in stats["backends"].items():
        if "error" in backend_stats:
            logger.info(f"{backend}: ERRORE - {backend_stats['error']}")
        else:
            logger.info(f"{backend}: {backend_stats['t_add_s']:.2f}s ({backend_stats['docs_per_sec']:.1f} doc/s)")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vettorializzazione completa di PDF")
    parser.add_argument("--config", type=str, default="rag_local/config.smart.quality.yaml", help="Path al file di configurazione")
    parser.add_argument("--recreate", action="store_true", help="Ricrea indici se esistono")
    parser.add_argument("--skip-backends", type=str, default="", help="Backend da saltare (chroma,faiss,qdrant)")
    
    args = parser.parse_args()
    
    # Lista backend da saltare
    skip_backends = [b.strip() for b in args.skip_backends.split(",") if b.strip()]
    
    # Esegui vettorializzazione
    stats = vectorize_pdfs(args.config, args.recreate, skip_backends)
