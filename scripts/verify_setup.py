#!/usr/bin/env python
"""
Verification Script - Verifica l'installazione e la configurazione per RAG Smart

Questo script verifica:
1. Che tutte le dipendenze siano installate
2. Che Ollama sia in esecuzione con i modelli richiesti
3. Che il database vettoriale esista
4. Che l'ambiente Python sia configurato correttamente
5. Che i file di configurazione YAML siano validi
"""

import os
import sys
import importlib
import requests
import time
import subprocess
import yaml
import json
from pathlib import Path

# Directory del repository
repo_root = Path(__file__).resolve().parents[1]
sys.path.append(str(repo_root))

# Configurazione colori per output
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.BLUE}=== {text} ==={Colors.END}")

def print_success(text):
    print(f"{Colors.GREEN}✓ {text}{Colors.END}")

def print_warning(text):
    print(f"{Colors.YELLOW}⚠ {text}{Colors.END}")

def print_error(text):
    print(f"{Colors.RED}✗ {text}{Colors.END}")

def check_imports():
    """Verifica che tutte le dipendenze Python siano installate."""
    print_header("Verifica dipendenze Python")
    
    dependencies = [
        "hjson", 
        "requests", 
        "yaml", 
        "tqdm", 
        "numpy", 
        "python-dotenv"
    ]
    
    for dep in dependencies:
        try:
            # Gestisce caso speciale python-dotenv
            if dep == "python-dotenv":
                importlib.import_module("dotenv")
            else:
                importlib.import_module(dep)
            print_success(f"Modulo {dep} installato")
        except ImportError:
            print_error(f"Modulo {dep} NON installato")
            print(f"  Esegui: pip install {dep}")
            return False
    
    return True

def check_ollama():
    """Verifica che Ollama sia in esecuzione e i modelli richiesti siano disponibili."""
    print_header("Verifica Ollama")
    
    # Verifica se Ollama è in esecuzione
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code != 200:
            print_error("Ollama non risponde correttamente")
            return False
        
        print_success("Ollama è in esecuzione")
        
        # Verifica modelli
        data = response.json()
        models = [model["name"] for model in data.get("models", [])]
        
        required_models = [
            "embeddinggemma:latest",
            "llama3.1:8b-instruct-q4_K_M",
            "qwen2.5:7b-instruct"
        ]
        
        for model in required_models:
            if any(m.startswith(model.split(':')[0]) for m in models):
                print_success(f"Modello {model} trovato")
            else:
                print_error(f"Modello {model} NON trovato")
                print(f"  Esegui: ollama pull {model}")
                return False
                
    except requests.exceptions.ConnectionError:
        print_error("Ollama non è in esecuzione")
        print("  Avvia Ollama e riprova")
        return False
    
    return True

def check_database():
    """Verifica che il database vettoriale esista."""
    print_header("Verifica database vettoriale")
    
    db_path = repo_root / "data" / "chroma_new" / "chroma.sqlite3"
    if db_path.exists():
        print_success(f"Database vettoriale trovato: {db_path}")
        return True
    else:
        print_error(f"Database vettoriale NON trovato: {db_path}")
        print("  Esegui prima scripts/smart_index_both.py per generare il database")
        return False

def check_configs():
    """Verifica che i file di configurazione YAML siano validi."""
    print_header("Verifica configurazioni")
    
    config_paths = [
        repo_root / "rag_local" / "config.smart.quality.yaml",
        repo_root / "rag_local" / "config.smart.fast.yaml"
    ]
    
    all_valid = True
    for path in config_paths:
        if not path.exists():
            print_error(f"File di configurazione non trovato: {path}")
            all_valid = False
            continue
        
        try:
            with open(path, "r", encoding="utf-8") as f:
                yaml.safe_load(f)
            print_success(f"Configurazione valida: {path}")
        except yaml.YAMLError as e:
            print_error(f"Errore nel file YAML {path}: {e}")
            all_valid = False
    
    return all_valid

def check_modules():
    """Verifica che i moduli Python siano configurati correttamente."""
    print_header("Verifica moduli Python")
    
    # Verifica tools/__init__.py
    init_path = repo_root / "tools" / "__init__.py"
    if not init_path.exists():
        print_error(f"File {init_path} non trovato")
        
        try:
            # Crea la directory se non esiste
            tools_dir = repo_root / "tools"
            if not tools_dir.exists():
                tools_dir.mkdir()
                print_success("Directory tools/ creata")
            
            # Crea il file __init__.py
            with open(init_path, "w") as f:
                f.write("# Inizializzazione del modulo tools\n# Questo file rende la directory tools/ un modulo Python importabile\n")
            print_success(f"File {init_path} creato")
        except Exception as e:
            print_error(f"Impossibile creare {init_path}: {e}")
            return False
    else:
        print_success(f"File {init_path} trovato")
    
    # Verifica import metadata_enricher
    try:
        sys.path.append(str(repo_root))
        # from tools import metadata_enricher
        from importlib.util import find_spec
        if find_spec("tools.metadata_enricher"):
            print_success("Modulo tools.metadata_enricher importabile")
        else:
            print_warning("Modulo tools.metadata_enricher NON importabile")
            print("  Questo può essere dovuto a errori di sintassi nel file")
    except ImportError:
        print_error("Modulo tools.metadata_enricher NON importabile")
        return False
    
    return True

def check_corpus():
    """Verifica che i corpus JSONL esistano."""
    print_header("Verifica corpus")
    
    corpus_paths = [
        repo_root / "data" / "corpus.jsonl",
        repo_root / "data" / "corpus.smart.quality.jsonl",
        repo_root / "data" / "corpus.smart.fast.jsonl"
    ]
    
    for path in corpus_paths:
        if path.exists():
            # Conta righe valide JSON
            try:
                with open(path, "r", encoding="utf-8") as f:
                    count = sum(1 for line in f if line.strip())
                print_success(f"Corpus trovato: {path} ({count} chunk)")
            except Exception as e:
                print_warning(f"Corpus trovato ma non leggibile: {path} - {e}")
        else:
            print_warning(f"Corpus NON trovato: {path}")
    
    return True

def create_dotenv():
    """Crea un file .env di esempio."""
    print_header("Creazione file .env di esempio")
    
    env_path = repo_root / ".env.example"
    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("""# Configurazione ambiente RAG
RAG_SPLITTER_MODE=smart
RAG_METADATA_ENABLED=1
RAG_COLLECTION_NAME=docs_pc_smart_quality

# Modelli
RAG_METADATA_LLM=qwen2.5:7b-instruct
RAG_EMBEDDING_MODEL=embeddinggemma:latest

# Percorsi
RAG_METADATA_OUTPUT=data/metadata_enriched.jsonl

# Parametri chunking
RAG_OVERLAP_TABLE=250
RAG_OVERLAP_NUMERIC=200
RAG_OVERLAP_PLAIN=100
""")
        print_success(f"File .env.example creato: {env_path}")
        print("  Per usare questo file: copy .env.example .env")
    except Exception as e:
        print_error(f"Impossibile creare .env.example: {e}")
        return False
    
    return True

def test_query():
    """Esegue una query di test per verificare che tutto funzioni."""
    print_header("Test query")
    
    query_test = "Qual è il limite di luminosità ambiente per il controllo visivo?"
    print(f"Query di test: \"{query_test}\"")
    
    cmd = f'set RAG_COLLECTION_NAME=docs_pc_smart_quality && python {repo_root / "rag_local" / "main.py"} --mode query --config quality --question "{query_test}"'
    
    print("Esecuzione...")
    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE,
            shell=True,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        stdout, stderr = process.communicate()
        
        if process.returncode == 0:
            print_success("Query eseguita con successo")
            
            # Verifica se "500 lx" è nella risposta
            if "500 lx" in stdout:
                print_success("Risposta contiene '500 lx' ✓")
            else:
                print_warning("Risposta NON contiene '500 lx' ✗")
                
            # Stampa risposta
            print("\nRisposta:")
            print("-" * 40)
            print(stdout)
            print("-" * 40)
        else:
            print_error(f"Query fallita con codice {process.returncode}")
            print(f"STDERR: {stderr}")
            return False
    except Exception as e:
        print_error(f"Errore durante l'esecuzione della query: {e}")
        return False
    
    return True

def main():
    """Funzione principale."""
    print_header("VERIFICA CONFIGURAZIONE RAG SMART")
    print(f"Repository: {repo_root}")
    
    results = {}
    
    # Esegui tutti i controlli
    results["imports"] = check_imports()
    results["ollama"] = check_ollama()
    results["database"] = check_database()
    results["configs"] = check_configs()
    results["modules"] = check_modules()
    results["corpus"] = check_corpus()
    
    # Crea il file .env di esempio
    create_dotenv()
    
    # Opzionalmente esegui un test di query
    if all([results["ollama"], results["database"]]):
        test_query()
    
    # Riepilogo
    print_header("RIEPILOGO")
    for check, passed in results.items():
        if passed:
            print_success(f"{check.capitalize()}: OK")
        else:
            print_error(f"{check.capitalize()}: NON OK")
    
    # Suggerimenti finali
    print_header("SUGGERIMENTI")
    if not all(results.values()):
        print("Per risolvere i problemi:")
        if not results["imports"]:
            print("1. Installa le dipendenze mancanti")
        if not results["ollama"]:
            print("2. Avvia Ollama e installa i modelli richiesti")
        if not results["database"]:
            print("3. Genera il database vettoriale con scripts/smart_index_both.py")
        if not results["modules"]:
            print("4. Verifica che il file tools/__init__.py esista")
    else:
        print("Configurazione OK! Puoi usare la modalità RAG Smart.")
        print("Per test approfonditi esegui:")
        print("  python -m scripts.smart_index_both")
        print("  python -m scripts.smart_process --config rag_local/config.smart.quality.yaml")

if __name__ == "__main__":
    main()
