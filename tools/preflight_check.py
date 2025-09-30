#!/usr/bin/env python3
"""
Preflight check per benchmark RAG.
Verifica che l'ambiente sia pronto per l'esecuzione del benchmark.
"""

import os
import sys
import json
import time
import logging
import argparse
import requests
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
ROOT_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
BENCH_DIR = os.path.join(ROOT_DIR, "bench_opt")
PREFLIGHT_OK_PATH = os.path.join(BENCH_DIR, "preflight_ok.json")
PREFLIGHT_FAIL_PATH = os.path.join(BENCH_DIR, "FAIL_Preflight.md")

# Costanti
OLLAMA_URL = "http://localhost:11434"
QDRANT_URL = "http://localhost:6333/healthz"
REQUIRED_MODELS = ["bge-m3:latest", "llama3.1:8b-instruct-q4_K_M"]

def check_ollama() -> Dict[str, Any]:
    """
    Verifica che Ollama sia in esecuzione e che i modelli richiesti siano disponibili.
    
    Returns:
        Dizionario con stato e dettagli
    """
    result = {
        "status": "FAIL",
        "url": OLLAMA_URL,
        "is_running": False,
        "models": {},
        "errors": []
    }
    
    # Verifica che Ollama sia in esecuzione
    try:
        response = requests.get(OLLAMA_URL, timeout=5)
        if response.status_code == 200:
            result["is_running"] = True
            logger.info(f"Ollama in esecuzione su {OLLAMA_URL}")
        else:
            result["errors"].append(f"Ollama non risponde correttamente: {response.status_code} {response.text}")
            logger.error(f"Ollama non risponde correttamente: {response.status_code} {response.text}")
            return result
    except Exception as e:
        result["errors"].append(f"Errore connessione a Ollama: {e}")
        logger.error(f"Errore connessione a Ollama: {e}")
        return result
    
    # Verifica che i modelli richiesti siano disponibili
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models_data = response.json()
            available_models = [model["name"] for model in models_data.get("models", [])]
            
            for required_model in REQUIRED_MODELS:
                if required_model in available_models:
                    model_info = next(m for m in models_data.get("models", []) if m["name"] == required_model)
                    result["models"][required_model] = {
                        "available": True,
                        "size": model_info.get("size", "N/A"),
                        "modified": model_info.get("modified", "N/A")
                    }
                    logger.info(f"Modello {required_model} disponibile")
                else:
                    result["models"][required_model] = {
                        "available": False
                    }
                    result["errors"].append(f"Modello {required_model} non disponibile")
                    logger.error(f"Modello {required_model} non disponibile")
        else:
            result["errors"].append(f"Errore lista modelli Ollama: {response.status_code} {response.text}")
            logger.error(f"Errore lista modelli Ollama: {response.status_code} {response.text}")
            return result
    except Exception as e:
        result["errors"].append(f"Errore verifica modelli Ollama: {e}")
        logger.error(f"Errore verifica modelli Ollama: {e}")
        return result
    
    # Verifica finale
    if result["is_running"] and all(m["available"] for m in result["models"].values()):
        result["status"] = "OK"
    
    return result

def check_qdrant() -> Dict[str, Any]:
    """
    Verifica che Qdrant sia in esecuzione.
    
    Returns:
        Dizionario con stato e dettagli
    """
    result = {
        "status": "FAIL",
        "url": QDRANT_URL,
        "is_running": False,
        "errors": []
    }
    
    # Verifica che Qdrant sia in esecuzione
    try:
        response = requests.get(QDRANT_URL, timeout=5)
        if response.status_code == 200:
            result["is_running"] = True
            result["status"] = "OK"
            logger.info(f"Qdrant in esecuzione su {QDRANT_URL}")
        else:
            result["errors"].append(f"Qdrant non risponde correttamente: {response.status_code} {response.text}")
            logger.error(f"Qdrant non risponde correttamente: {response.status_code} {response.text}")
    except Exception as e:
        result["errors"].append(f"Errore connessione a Qdrant: {e}")
        logger.error(f"Errore connessione a Qdrant: {e}")
    
    return result

def check_config() -> Dict[str, Any]:
    """
    Verifica la configurazione.
    
    Returns:
        Dizionario con stato e dettagli
    """
    result = {
        "status": "FAIL",
        "paths": {},
        "errors": []
    }
    
    # Importa configurazione
    try:
        sys.path.append(os.path.join(ROOT_DIR, "rag_local"))
        from rag.config import load_config
        
        cfg = load_config("quality")
        
        # Verifica percorsi
        pdf_dir = cfg.paths.get("pdf_dir", "data/pdfs")
        corpus_jsonl = cfg.paths.get("corpus_jsonl", "data/corpus.jsonl")
        
        # Converti percorsi relativi in assoluti
        pdf_dir_abs = os.path.join(ROOT_DIR, pdf_dir)
        corpus_jsonl_abs = os.path.join(ROOT_DIR, corpus_jsonl)
        
        # Verifica che le directory esistano
        if os.path.isdir(pdf_dir_abs):
            result["paths"]["pdf_dir"] = {
                "path": pdf_dir,
                "abs_path": pdf_dir_abs,
                "exists": True,
                "file_count": len([f for f in os.listdir(pdf_dir_abs) if f.endswith(".pdf")])
            }
        else:
            result["paths"]["pdf_dir"] = {
                "path": pdf_dir,
                "abs_path": pdf_dir_abs,
                "exists": False
            }
            result["errors"].append(f"Directory PDF non trovata: {pdf_dir_abs}")
            logger.error(f"Directory PDF non trovata: {pdf_dir_abs}")
        
        # Verifica directory bench_opt
        bench_dir_abs = os.path.join(ROOT_DIR, "bench_opt")
        os.makedirs(bench_dir_abs, exist_ok=True)
        result["paths"]["bench_dir"] = {
            "path": "bench_opt",
            "abs_path": bench_dir_abs,
            "exists": True
        }
        
        # Verifica corpus_jsonl
        corpus_dir = os.path.dirname(corpus_jsonl_abs)
        if not os.path.isdir(corpus_dir):
            os.makedirs(corpus_dir, exist_ok=True)
            
        result["paths"]["corpus_jsonl"] = {
            "path": corpus_jsonl,
            "abs_path": corpus_jsonl_abs,
            "exists": os.path.isfile(corpus_jsonl_abs)
        }
        
        # Verifica finale
        if result["paths"]["pdf_dir"]["exists"] and result["paths"]["bench_dir"]["exists"]:
            result["status"] = "OK"
            
    except Exception as e:
        result["errors"].append(f"Errore caricamento configurazione: {e}")
        logger.error(f"Errore caricamento configurazione: {e}")
    
    return result

def check_gpu() -> Dict[str, Any]:
    """
    Verifica disponibilità GPU.
    
    Returns:
        Dizionario con stato e dettagli
    """
    result = {
        "status": "UNKNOWN",
        "has_gpu": False,
        "torch_cuda": False,
        "gpu_info": {},
        "errors": []
    }
    
    # Verifica CUDA con torch
    try:
        import torch
        result["torch_version"] = torch.__version__
        result["torch_cuda"] = torch.cuda.is_available()
        
        if torch.cuda.is_available():
            result["has_gpu"] = True
            result["gpu_info"]["device_count"] = torch.cuda.device_count()
            result["gpu_info"]["device_name"] = torch.cuda.get_device_name(0)
            result["gpu_info"]["device_capability"] = torch.cuda.get_device_capability(0)
            result["status"] = "OK"
            logger.info(f"GPU disponibile: {result['gpu_info']['device_name']}")
        else:
            result["status"] = "WARNING"
            result["errors"].append("CUDA non disponibile in torch")
            logger.warning("CUDA non disponibile in torch")
    except Exception as e:
        result["errors"].append(f"Errore verifica GPU: {e}")
        logger.error(f"Errore verifica GPU: {e}")
    
    return result

def check_system() -> Dict[str, Any]:
    """
    Verifica informazioni di sistema.
    
    Returns:
        Dizionario con stato e dettagli
    """
    result = {
        "status": "OK",
        "python_version": sys.version,
        "platform": sys.platform,
        "errors": []
    }
    
    # Verifica librerie
    try:
        import numpy
        result["numpy_version"] = numpy.__version__
    except Exception as e:
        result["errors"].append(f"Errore importazione numpy: {e}")
        logger.error(f"Errore importazione numpy: {e}")
    
    try:
        import faiss
        result["faiss_version"] = getattr(faiss, "__version__", "unknown")
    except Exception as e:
        result["errors"].append(f"Errore importazione faiss: {e}")
        logger.error(f"Errore importazione faiss: {e}")
    
    try:
        import chromadb
        result["chromadb_version"] = chromadb.__version__
    except Exception as e:
        result["errors"].append(f"Errore importazione chromadb: {e}")
        logger.error(f"Errore importazione chromadb: {e}")
    
    try:
        from qdrant_client import __version__ as qdrant_version
        result["qdrant_client_version"] = qdrant_version
    except Exception as e:
        result["errors"].append(f"Errore importazione qdrant_client: {e}")
        logger.error(f"Errore importazione qdrant_client: {e}")
    
    if result["errors"]:
        result["status"] = "WARNING"
    
    return result

def run_preflight() -> Dict[str, Any]:
    """
    Esegue tutti i controlli preflight.
    
    Returns:
        Dizionario con risultati di tutti i controlli
    """
    logger.info("Esecuzione preflight check")
    
    # Crea directory bench_opt se non esiste
    os.makedirs(BENCH_DIR, exist_ok=True)
    
    # Esegui controlli
    results = {
        "timestamp": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "ollama": check_ollama(),
        "qdrant": check_qdrant(),
        "config": check_config(),
        "gpu": check_gpu(),
        "system": check_system()
    }
    
    # Verifica stato complessivo
    all_ok = (
        results["ollama"]["status"] == "OK" and
        results["qdrant"]["status"] == "OK" and
        results["config"]["status"] == "OK"
    )
    
    results["status"] = "OK" if all_ok else "FAIL"
    
    # Salva risultati
    if all_ok:
        with open(PREFLIGHT_OK_PATH, 'w') as f:
            json.dump(results, f, indent=2)
        logger.info(f"Preflight check completato con successo. Risultati salvati in {PREFLIGHT_OK_PATH}")
    else:
        # Crea report di errore
        with open(PREFLIGHT_FAIL_PATH, 'w') as f:
            f.write("# Preflight Check Fallito\n\n")
            f.write(f"Data: {results['date']}\n\n")
            
            f.write("## Errori riscontrati\n\n")
            
            if results["ollama"]["status"] != "OK":
                f.write("### Ollama\n\n")
                for error in results["ollama"]["errors"]:
                    f.write(f"- {error}\n")
                f.write("\n")
            
            if results["qdrant"]["status"] != "OK":
                f.write("### Qdrant\n\n")
                for error in results["qdrant"]["errors"]:
                    f.write(f"- {error}\n")
                f.write("\n")
            
            if results["config"]["status"] != "OK":
                f.write("### Configurazione\n\n")
                for error in results["config"]["errors"]:
                    f.write(f"- {error}\n")
                f.write("\n")
            
            f.write("## Suggerimenti\n\n")
            
            if results["ollama"]["status"] != "OK":
                if not results["ollama"]["is_running"]:
                    f.write("- Avviare Ollama con `ollama serve`\n")
                
                for model, info in results["ollama"].get("models", {}).items():
                    if not info.get("available", False):
                        f.write(f"- Scaricare il modello {model} con `ollama pull {model}`\n")
            
            if results["qdrant"]["status"] != "OK":
                f.write("- Verificare che Qdrant sia in esecuzione su localhost:6333\n")
            
            if results["config"]["status"] != "OK":
                pdf_dir = results["config"]["paths"].get("pdf_dir", {}).get("path", "data/pdfs")
                if not results["config"]["paths"].get("pdf_dir", {}).get("exists", False):
                    f.write(f"- Creare la directory {pdf_dir} e inserire i file PDF\n")
        
        logger.error(f"Preflight check fallito. Report salvato in {PREFLIGHT_FAIL_PATH}")
    
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preflight check per benchmark RAG")
    parser.add_argument("--output-dir", type=str, default="bench_opt", help="Directory di output")
    
    args = parser.parse_args()
    
    # Aggiorna path di output
    BENCH_DIR = os.path.join(ROOT_DIR, args.output_dir)
    PREFLIGHT_OK_PATH = os.path.join(BENCH_DIR, "preflight_ok.json")
    PREFLIGHT_FAIL_PATH = os.path.join(BENCH_DIR, "FAIL_Preflight.md")
    
    # Esegui preflight check
    results = run_preflight()
    
    # Esci con codice appropriato
    sys.exit(0 if results["status"] == "OK" else 1)