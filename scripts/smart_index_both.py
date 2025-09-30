#!/usr/bin/env python
"""
Smart Index Both Script - Automatizza la creazione di due vettorializzazioni separate (fast e quality).

Questo script automatizza l'intero processo di:
1. Generare i corpus standard (fast e quality)
2. Applicare smart chunking su entrambe le versioni
3. Vettorializzare i nuovi corpus con collection_name diversi
4. Assicurarsi che non si sovrascrivano tra loro

Usage:
    python -m scripts.smart_index_both [--skip-original] [--skip-fast] [--skip-quality] [--no-metadata]
"""

import os
import sys
import subprocess
import argparse
import shutil
import json
import yaml
import time
from pathlib import Path
import tempfile

# Aggiungi la directory del repo alla path per importare i moduli
repo_root = Path(__file__).resolve().parents[1]
sys.path.append(str(repo_root))

# Configurazione
FAST_CONFIG = "fast"
QUALITY_CONFIG = "quality"
SMART_FAST_CONFIG = "rag_local/config.smart.fast.yaml"
SMART_QUALITY_CONFIG = "rag_local/config.smart.quality.yaml"
SMART_FAST_COLLECTION = "docs_pc_smart_fast"
SMART_QUALITY_COLLECTION = "docs_pc_smart_quality"
CORPUS_FAST = "data/corpus.fast.jsonl"
CORPUS_QUALITY = "data/corpus.quality.jsonl"
CORPUS_SMART_FAST = "data/corpus.smart.fast.jsonl"
CORPUS_SMART_QUALITY = "data/corpus.smart.quality.jsonl"

def run_command(cmd, desc=None):
    """Esegue un comando e mostra output in tempo reale."""
    if desc:
        print(f"\n=== {desc} ===")
    print(f"Eseguo: {' '.join(cmd)}")
    
    # Esegui con output in tempo reale
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE, 
        stderr=subprocess.PIPE,
        bufsize=1,
        universal_newlines=True,
        encoding='utf-8',
        errors='replace'  # Gestisce caratteri non validi
    )
    
    # Leggi stdout e stderr in tempo reale
    while True:
        stdout_line = process.stdout.readline()
        if stdout_line:
            print(stdout_line.rstrip())
        
        stderr_line = process.stderr.readline()
        if stderr_line:
            print(f"STDERR: {stderr_line.rstrip()}")
        
        # Se entrambi sono vuoti e il processo è terminato, esci
        if not stdout_line and not stderr_line and process.poll() is not None:
            break
    
    # Verifica il codice di uscita
    if process.returncode != 0:
        print(f"ERRORE: Il comando è fallito con codice {process.returncode}")
        return False
    
    return True

def create_temp_config(base_config_path, overrides=None):
    """Crea una configurazione temporanea con override."""
    # Carica la configurazione base
    if base_config_path.endswith(".yaml") or base_config_path.endswith(".yml"):
        with open(base_config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    else:
        # Carica config usando load_config se non è un path YAML
        from rag_local.rag.config import load_config
        config = load_config(base_config_path)
        if hasattr(config, "__dict__"):  # Se è un oggetto, converti in dict
            config = vars(config)
    
    # Applica override
    if overrides:
        for key, value in overrides.items():
            path_parts = key.split('.')
            c = config
            for part in path_parts[:-1]:
                if part not in c:
                    c[part] = {}
                c = c[part]
            c[path_parts[-1]] = value
    
    # Salva in file temporaneo
    fd, temp_path = tempfile.mkstemp(suffix=".yaml")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        yaml.dump(config, f)
    
    return temp_path

def generate_standard_corpus(config, output_path):
    """Genera un corpus standard con la configurazione specificata."""
    # Crea configurazione temporanea con output path personalizzato
    temp_config = create_temp_config(config, {
        'paths.corpus_jsonl': output_path
    })
    
    # Esegui indicizzazione
    success = run_command(
        ["python", "rag_local\\main.py", "--mode", "index", "--config", temp_config],
        f"Generazione corpus standard ({config})"
    )
    
    # Rimuovi file temporaneo
    os.unlink(temp_config)
    return success

def apply_smart_processing(config_path, input_corpus, output_corpus, skip_metadata=False):
    """Applica smart processing al corpus."""
    cmd = [
        "python", "-m", "scripts.smart_process",
        "--config", config_path,
        "--corpus", input_corpus,
        "--output-corpus", output_corpus
    ]
    
    if skip_metadata:
        cmd.append("--no-metadata")
    
    return run_command(cmd, f"Smart processing ({config_path})")

def vectorize_smart_corpus(base_config, corpus_path, collection_name):
    """Vettorializza un corpus smart con collection name personalizzato."""
    # Crea configurazione temporanea con path e collection_name personalizzati
    temp_config = create_temp_config(base_config, {
        'paths.corpus_jsonl': corpus_path,
        'index.collection_name': collection_name
    })
    
    # Esegui indicizzazione
    success = run_command(
        ["python", "rag_local\\main.py", "--mode", "index", "--config", temp_config],
        f"Vettorializzazione corpus smart ({collection_name})"
    )
    
    # Rimuovi file temporaneo
    os.unlink(temp_config)
    return success

def check_tools_init():
    """Verifica se esiste tools/__init__.py e lo crea se necessario."""
    init_path = Path(repo_root) / "tools" / "__init__.py"
    
    if not os.path.exists("tools"):
        os.makedirs("tools", exist_ok=True)
        print("✓ Creata directory tools/")
    
    if not os.path.exists(init_path):
        try:
            with open(init_path, "w", encoding="utf-8") as f:
                f.write("# Inizializzazione del modulo tools\n")
            print("✓ Creato file tools/__init__.py")
            return True
        except Exception as e:
            print(f"! Errore nella creazione di tools/__init__.py: {str(e)}")
            return False
    
    return True

def main():
    """Entry point principale."""
    parser = argparse.ArgumentParser(description="Genera due vettorializzazioni separate (fast e quality) con smart chunking")
    parser.add_argument("--skip-original", action="store_true", help="Salta generazione corpus originali")
    parser.add_argument("--skip-fast", action="store_true", help="Salta elaborazione versione fast")
    parser.add_argument("--skip-quality", action="store_true", help="Salta elaborazione versione quality")
    parser.add_argument("--no-metadata", action="store_true", help="Disattiva estrazione metadati")
    args = parser.parse_args()
    
    # Verifica tools/__init__.py
    if not args.no_metadata:
        check_tools_init()
        
    # Avvia timer per misurare tempo di esecuzione
    start_time = time.time()
    
    # Verifica prerequisiti
    if not os.path.exists(SMART_FAST_CONFIG):
        print(f"ERRORE: Configurazione smart fast non trovata: {SMART_FAST_CONFIG}")
        return 1
    
    if not os.path.exists(SMART_QUALITY_CONFIG):
        print(f"ERRORE: Configurazione smart quality non trovata: {SMART_QUALITY_CONFIG}")
        return 1
    
    # 1. Genera corpus standard (se non saltato)
    if not args.skip_original:
        if not args.skip_fast:
            if not generate_standard_corpus(FAST_CONFIG, CORPUS_FAST):
                print("ERRORE: Generazione corpus standard fast fallita")
                return 1
        
        if not args.skip_quality:
            if not generate_standard_corpus(QUALITY_CONFIG, CORPUS_QUALITY):
                print("ERRORE: Generazione corpus standard quality fallita")
                return 1
    
    # 2. Applica smart processing
    if not args.skip_fast:
        if not apply_smart_processing(SMART_FAST_CONFIG, CORPUS_FAST, CORPUS_SMART_FAST, args.no_metadata):
            print("ERRORE: Smart processing fast fallito")
            return 1
    
    if not args.skip_quality:
        if not apply_smart_processing(SMART_QUALITY_CONFIG, CORPUS_QUALITY, CORPUS_SMART_QUALITY, args.no_metadata):
            print("ERRORE: Smart processing quality fallito")
            return 1
    
    # 3. Vettorializza i corpus smart
    if not args.skip_fast:
        if not vectorize_smart_corpus(FAST_CONFIG, CORPUS_SMART_FAST, SMART_FAST_COLLECTION):
            print("ERRORE: Vettorializzazione smart fast fallita")
            return 1
    
    if not args.skip_quality:
        if not vectorize_smart_corpus(QUALITY_CONFIG, CORPUS_SMART_QUALITY, SMART_QUALITY_COLLECTION):
            print("ERRORE: Vettorializzazione smart quality fallita")
            return 1
    
    # 4. Riepilogo finale
    elapsed_time = time.time() - start_time
    
    print("\n" + "="*50)
    print("=== RIEPILOGO ===")
    print("="*50)
    print(f"Tempo totale di esecuzione: {elapsed_time:.1f} secondi ({elapsed_time/60:.1f} minuti)")
    print("\nCorpus generati:")
    print(f"- Fast standard corpus: {CORPUS_FAST}")
    print(f"- Fast smart corpus: {CORPUS_SMART_FAST}")
    print(f"- Fast smart collection: {SMART_FAST_COLLECTION}")
    print(f"- Quality standard corpus: {CORPUS_QUALITY}")
    print(f"- Quality smart corpus: {CORPUS_SMART_QUALITY}")
    print(f"- Quality smart collection: {SMART_QUALITY_COLLECTION}")
    
    print("\nProcesso completato con successo!")
    print("\nPer utilizzare le collezioni smart in query:")
    print(f"python rag_local\\main.py --mode query --config fast --question \"La tua domanda\" # Usa collezione standard")
    print("\nOPPURE usando una collection smart:")
    print("1. Imposta una variabile d'ambiente temporanea:")
    print(f"   set RAG_COLLECTION_NAME={SMART_FAST_COLLECTION}")
    print("2. Esegui la query normalmente:")
    print("   python rag_local\\main.py --mode query --config fast --question \"La tua domanda\"")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
