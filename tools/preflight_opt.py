#!/usr/bin/env python3
"""
Pre-flight check per l'ottimizzazione dei backend vettoriali.
Verifica che tutti i prerequisiti siano soddisfatti.
"""

import os
import sys
import json
import requests
import platform
import psutil
from pathlib import Path

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
try:
    from rag_local.rag.config import load_config
except ImportError:
    print("ERRORE: Impossibile importare rag_local.rag.config")
    sys.exit(1)

# Costanti
BENCH_OPT_DIR = Path("bench_opt")
BENCH_OPT_DIR.mkdir(exist_ok=True)

def check_ollama():
    """Verifica che Ollama sia raggiungibile e contenga il modello bge-m3:latest."""
    print("Verifica Ollama...")
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code != 200:
            return False, f"Ollama non risponde correttamente: status code {response.status_code}"
        
        data = response.json()
        models = data.get("models", [])
        
        for model in models:
            if model.get("name") == "bge-m3:latest":
                return True, "Ollama raggiungibile e modello bge-m3:latest presente"
        
        return False, "Modello bge-m3:latest non trovato in Ollama"
    except Exception as e:
        return False, f"Errore durante la verifica di Ollama: {str(e)}"

def check_qdrant():
    """Verifica che Qdrant sia raggiungibile e in salute."""
    print("Verifica Qdrant...")
    try:
        response = requests.get("http://localhost:6333/healthz", timeout=5)
        if response.status_code == 200 and "healthz check passed" in response.text:
            # Ottieni anche la versione
            version_response = requests.get("http://localhost:6333/", timeout=5)
            if version_response.status_code == 200:
                version_data = version_response.json()
                version = version_data.get("version", "unknown")
                return True, f"Qdrant in salute (versione {version})"
            return True, "Qdrant in salute"
        return False, f"Qdrant non in salute: status code {response.status_code}, response: {response.text}"
    except Exception as e:
        return False, f"Errore durante la verifica di Qdrant: {str(e)}"

def check_corpus():
    """Verifica che il corpus esista e non sia vuoto."""
    print("Verifica corpus...")
    try:
        # Prova prima con profilo 'mid'
        try:
            cfg = load_config('mid')
            print("Profilo 'mid' caricato correttamente")
        except Exception:
            # Fallback su 'fast' se 'mid' non esiste
            cfg = load_config('fast')
            print("AVVISO: Profilo 'mid' non trovato, fallback su 'fast'")
        
        corpus_path = cfg.paths.get("corpus_jsonl")
        
        if not corpus_path:
            return False, "Percorso corpus_jsonl non trovato nella configurazione"
        
        if not os.path.exists(corpus_path):
            return False, f"File corpus {corpus_path} non trovato"
        
        # Conta le linee nel file
        with open(corpus_path, 'r', encoding='utf-8') as f:
            n_docs = sum(1 for _ in f)
        
        if n_docs == 0:
            return False, f"File corpus {corpus_path} è vuoto"
        
        return True, {"corpus_path": corpus_path, "n_docs": n_docs}
    except Exception as e:
        return False, f"Errore durante la verifica del corpus: {str(e)}"

def check_dependencies():
    """Verifica che tutte le dipendenze necessarie siano installate."""
    print("Verifica dipendenze...")
    dependencies = {
        "chromadb": False,
        "faiss": False,
        "qdrant_client": False
    }
    
    try:
        import chromadb
        dependencies["chromadb"] = True
    except ImportError:
        pass
    
    try:
        import faiss
        dependencies["faiss"] = True
    except ImportError:
        pass
    
    try:
        import qdrant_client
        dependencies["qdrant_client"] = True
    except ImportError:
        pass
    
    missing = [dep for dep, installed in dependencies.items() if not installed]
    
    if missing:
        return False, f"Dipendenze mancanti: {', '.join(missing)}"
    
    return True, "Tutte le dipendenze necessarie sono installate"

def get_device_info():
    """Raccoglie informazioni sul dispositivo."""
    print("Raccolta informazioni sul dispositivo...")
    device_info = {
        "os": f"{platform.system()} {platform.version()}",
        "python": platform.python_version(),
        "cpu": {
            "cores": os.cpu_count(),
            "model": platform.processor()
        },
        "ram": {
            "total_gb": round(psutil.virtual_memory().total / (1024**3), 2)
        }
    }
    
    # Informazioni GPU
    try:
        import torch
        device_info["gpu"] = {
            "torch_available": torch.cuda.is_available(),
            "device_count": torch.cuda.device_count()
        }
        
        if torch.cuda.is_available():
            device_info["gpu"]["name"] = torch.cuda.get_device_name(0)
            device_info["gpu"]["memory_gb"] = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2)
    except ImportError:
        device_info["gpu"] = {"torch_available": False}
    
    return device_info

def main():
    """Esegue tutti i controlli pre-flight."""
    print("=== PRE-FLIGHT CHECK PER OTTIMIZZAZIONE ===")
    
    results = {
        "ollama": {"status": False},
        "qdrant": {"status": False},
        "corpus": {"status": False},
        "dependencies": {"status": False},
        "corpus_path": "",
        "n_docs": 0,
        "device_info": {}
    }
    
    # Verifica Ollama
    ollama_ok, ollama_info = check_ollama()
    results["ollama"]["status"] = ollama_ok
    results["ollama"]["info"] = ollama_info
    
    # Verifica Qdrant
    qdrant_ok, qdrant_info = check_qdrant()
    results["qdrant"]["status"] = qdrant_ok
    results["qdrant"]["info"] = qdrant_info
    
    # Verifica corpus
    corpus_ok, corpus_info = check_corpus()
    if corpus_ok:
        if isinstance(corpus_info, dict):
            results["corpus_path"] = corpus_info.get("corpus_path", "")
            results["n_docs"] = corpus_info.get("n_docs", 0)
            results["corpus"] = {"status": True, "info": f"Corpus trovato con {corpus_info.get('n_docs', 0)} documenti"}
        else:
            results["corpus"] = {"status": True, "info": corpus_info}
    else:
        results["corpus"] = {"status": False, "info": corpus_info}
    
    # Verifica dipendenze
    deps_ok, deps_info = check_dependencies()
    results["dependencies"]["status"] = deps_ok
    results["dependencies"]["info"] = deps_info
    
    # Informazioni sul dispositivo
    results["device_info"] = get_device_info()
    
    # Salva risultati
    with open(BENCH_OPT_DIR / "preflight_opt.json", "w") as f:
        json.dump(results, f, indent=2)
    
    # Verifica se tutti i controlli sono passati
    all_ok = ollama_ok and qdrant_ok and corpus_ok and deps_ok
    
    # Stampa risultati
    print("\n=== RISULTATI PRE-FLIGHT ===")
    print(f"Ollama: {'OK' if ollama_ok else 'FAIL'} - {ollama_info}")
    print(f"Qdrant: {'OK' if qdrant_ok else 'FAIL'} - {qdrant_info}")
    print(f"Corpus: {'OK' if corpus_ok else 'FAIL'} - {corpus_info if not corpus_ok else f'Trovato con {results['n_docs']} documenti'}")
    print(f"Dipendenze: {'OK' if deps_ok else 'FAIL'} - {deps_info}")
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    print(f"\nRisultati salvati in {BENCH_OPT_DIR / 'preflight_opt.json'}")
    
    # Se uno dei controlli fallisce, genera un BLOCKER_REPORT
    if not ollama_ok:
        with open(BENCH_OPT_DIR / "BLOCKER_REPORT_ollama.json", "w") as f:
            json.dump({"error": "Ollama not reachable", "details": ollama_info}, f, indent=2)
        print("\nBLOCKER_REPORT: Ollama not reachable")
    
    if not qdrant_ok:
        with open(BENCH_OPT_DIR / "BLOCKER_REPORT_qdrant.json", "w") as f:
            json.dump({"error": "Qdrant not healthy", "details": qdrant_info}, f, indent=2)
        print("\nBLOCKER_REPORT: Qdrant not healthy")
    
    if not corpus_ok:
        with open(BENCH_OPT_DIR / "BLOCKER_REPORT_corpus.json", "w") as f:
            json.dump({"error": "corpus_jsonl missing/empty", "details": corpus_info}, f, indent=2)
        print("\nBLOCKER_REPORT: corpus_jsonl missing/empty")
    
    if not deps_ok:
        with open(BENCH_OPT_DIR / "BLOCKER_REPORT_dependencies.json", "w") as f:
            json.dump({"error": "Missing dependencies", "details": deps_info}, f, indent=2)
        print("\nBLOCKER_REPORT: Missing dependencies")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
