#!/usr/bin/env python
"""
Smart Index Optimized - Script ottimizzato per indicizzazione di corpus smart

Questo script automatizza l'intero processo di:
1. Generazione corpus standard
2. Applicazione smart processing con chunking avanzato
3. Estrazione metadati tramite LLM
4. Vettorializzazione e indicizzazione
5. Test di qualità del retrieval

Con particolare enfasi sui valori numerici e riferimenti normativi.
"""

import os
import sys
import json
import logging
import argparse
import subprocess
import time
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("smart_index")

# Path repository
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(REPO_ROOT))

# Controllo disponibilità moduli
def check_tools_init():
    """Verifica presenza __init__.py nella directory tools."""
    init_path = REPO_ROOT / "tools" / "__init__.py"
    if not init_path.exists():
        logger.warning(f"File {init_path} non trovato, lo creo...")
        tools_dir = REPO_ROOT / "tools"
        if not tools_dir.exists():
            tools_dir.mkdir()
        with open(init_path, "w") as f:
            f.write("# Inizializzazione del modulo tools\n")
        logger.info(f"File {init_path} creato")

# Esecuzione comando con output in tempo reale
def run_command(cmd: str, timeout: int = None) -> Tuple[int, str, str]:
    """Esegue un comando e mostra output in tempo reale.
    
    Args:
        cmd: Comando da eseguire
        timeout: Timeout in secondi (opzionale)
        
    Returns:
        Tuple con (exit_code, stdout, stderr)
    """
    logger.info(f"Esecuzione: {cmd}")
    
    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=1,
            universal_newlines=True
        )
        
        # Cattura output in tempo reale
        stdout_lines = []
        stderr_lines = []
        
        # Funzione per stampare output con prefisso
        def process_stream(stream, prefix, lines_list):
            for line in stream:
                line = line.rstrip()
                if line:
                    logger.info(f"{prefix} {line}")
                    lines_list.append(line)
        
        # Usa thread separati per stdout e stderr
        import threading
        stdout_thread = threading.Thread(
            target=process_stream,
            args=(process.stdout, "OUT>", stdout_lines)
        )
        stderr_thread = threading.Thread(
            target=process_stream,
            args=(process.stderr, "ERR>", stderr_lines)
        )
        
        # Avvia thread
        stdout_thread.daemon = True
        stderr_thread.daemon = True
        stdout_thread.start()
        stderr_thread.start()
        
        # Attendi completamento con timeout opzionale
        exit_code = process.wait(timeout=timeout)
        
        # Attendi thread
        stdout_thread.join()
        stderr_thread.join()
        
        # Componi output
        stdout = "\n".join(stdout_lines)
        stderr = "\n".join(stderr_lines)
        
        return exit_code, stdout, stderr
        
    except subprocess.TimeoutExpired:
        process.kill()
        logger.error(f"Comando terminato per timeout: {cmd}")
        return 1, "", f"Timeout after {timeout}s"
    except Exception as e:
        logger.error(f"Errore esecuzione comando {cmd}: {e}")
        return 1, "", str(e)

def create_temp_config(base_config: str, output_path: str, 
                      override_values: Dict[str, Any]) -> bool:
    """Crea config temporanea con valori sovrascrittura.
    
    Args:
        base_config: Percorso config base
        output_path: Percorso output
        override_values: Valori da sovrascrivere
        
    Returns:
        True se creazione riuscita
    """
    try:
        # Carica config base
        with open(base_config, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # Sovrascrive valori
        for key_path, value in override_values.items():
            keys = key_path.split('.')
            current = config
            for key in keys[:-1]:
                if key not in current:
                    current[key] = {}
                current = current[key]
            current[keys[-1]] = value
        
        # Salva config temporanea
        with open(output_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False)
            
        logger.info(f"Configurazione temporanea creata: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Errore creazione config temporanea: {e}")
        return False

def generate_standard_corpus(config_path: str = "rag_local/config.quality.yaml",
                            output_path: str = "data/corpus.jsonl",
                            docs_path: Optional[str] = None) -> bool:
    """Genera corpus standard.
    
    Args:
        config_path: Percorso configurazione
        output_path: Percorso output corpus
        docs_path: Percorso documenti (opzionale)
        
    Returns:
        True se generazione riuscita
    """
    cmd_args = [
        f"python rag_local/main.py",
        "--mode ingest",
        f"--config {config_path}",
        f"--output {output_path}"
    ]
    
    if docs_path:
        cmd_args.append(f"--docs {docs_path}")
    
    cmd = " ".join(cmd_args)
    exit_code, stdout, stderr = run_command(cmd)
    
    if exit_code != 0:
        logger.error(f"Errore generazione corpus: {stderr}")
        return False
        
    return True

def apply_smart_process(corpus_path: str, config_path: str, 
                       output_path: Optional[str] = None,
                       skip_metadata: bool = False) -> bool:
    """Applica smart processing a un corpus.
    
    Args:
        corpus_path: Percorso corpus input
        config_path: Percorso configurazione
        output_path: Percorso output (opzionale)
        skip_metadata: Se saltare estrazione metadati
        
    Returns:
        True se processo riuscito
    """
    # Verifica esistenza script ottimizzato
    smart_process_script = "scripts/smart_process_enhanced.py"
    if not os.path.exists(smart_process_script):
        smart_process_script = "scripts/smart_process.py"
        
    cmd_args = [
        f"python {smart_process_script}",
        f"--corpus {corpus_path}",
        f"--config {config_path}"
    ]
    
    if output_path:
        cmd_args.append(f"--output {output_path}")
        
    if skip_metadata:
        cmd_args.append("--skip-metadata")
    
    cmd = " ".join(cmd_args)
    exit_code, stdout, stderr = run_command(cmd)
    
    if exit_code != 0:
        logger.error(f"Errore smart process: {stderr}")
        return False
        
    return True

def index_corpus(corpus_path: str, config_path: str, 
                collection_name: str) -> bool:
    """Indicizza corpus in Chroma.
    
    Args:
        corpus_path: Percorso corpus
        config_path: Percorso configurazione
        collection_name: Nome collection Chroma
        
    Returns:
        True se indicizzazione riuscita
    """
    cmd_args = [
        f"set RAG_COLLECTION_NAME={collection_name} &&",
        f"python rag_local/main.py",
        "--mode index",
        f"--config {config_path}",
        f"--corpus {corpus_path}"
    ]
    
    cmd = " ".join(cmd_args)
    exit_code, stdout, stderr = run_command(cmd)
    
    if exit_code != 0:
        logger.error(f"Errore indicizzazione corpus: {stderr}")
        return False
        
    return True

def test_collections(collections: List[str]) -> bool:
    """Esegue test di retrieval su collection.
    
    Args:
        collections: Lista di collection da testare
        
    Returns:
        True se test completati
    """
    # Verifica esistenza script test
    test_script = "scripts/test_retrieval.py"
    if not os.path.exists(test_script):
        logger.warning("Script test non trovato, salto test")
        return False
        
    cmd_args = [
        f"python {test_script}",
        f"--collections {' '.join(collections)}",
        "--output reports/retrieval_results.json"
    ]
    
    cmd = " ".join(cmd_args)
    exit_code, stdout, stderr = run_command(cmd)
    
    if exit_code != 0:
        logger.error(f"Errore test retrieval: {stderr}")
        return False
        
    return True

def main():
    """Punto di ingresso principale."""
    start_time = time.time()
    
    parser = argparse.ArgumentParser(description="Smart Index Optimized - Processo completo di indicizzazione smart")
    parser.add_argument("--skip-fast", action="store_true", help="Salta indicizzazione fast")
    parser.add_argument("--skip-quality", action="store_true", help="Salta indicizzazione quality")
    parser.add_argument("--skip-original", action="store_true", help="Salta generazione corpus originale")
    parser.add_argument("--skip-metadata", action="store_true", help="Salta estrazione metadati")
    parser.add_argument("--skip-test", action="store_true", help="Salta test finali")
    parser.add_argument("--docs", help="Percorso documenti (opzionale)")
    args = parser.parse_args()
    
    # Verifica modulo tools/__init__.py
    check_tools_init()
    
    # Crea directory necessarie
    os.makedirs("data/chroma_new", exist_ok=True)
    os.makedirs("reports", exist_ok=True)
    os.makedirs("temp_configs", exist_ok=True)
    
    # Step 1: Genera corpus standard (se richiesto)
    if not args.skip_original:
        logger.info("=== GENERAZIONE CORPUS STANDARD ===")
        success = generate_standard_corpus(
            config_path="rag_local/config.quality.yaml",
            output_path="data/corpus.jsonl",
            docs_path=args.docs
        )
        if not success:
            logger.error("Generazione corpus fallita, termino")
            return 1
    else:
        logger.info("=== GENERAZIONE CORPUS STANDARD SALTATA ===")
    
    # Corpus e collection da generare
    configurations = []
    
    # Aggiungi configurazione smart quality
    if not args.skip_quality:
        configurations.append({
            "name": "quality",
            "config_base": "rag_local/config.quality.yaml",
            "config_smart": "rag_local/config.smart.quality.yaml",
            "temp_config": "temp_configs/config.smart.quality.temp.yaml",
            "corpus_output": "data/corpus.smart.quality.jsonl",
            "collection": "docs_pc_smart_quality"
        })
    
    # Aggiungi configurazione smart fast
    if not args.skip_fast:
        configurations.append({
            "name": "fast",
            "config_base": "rag_local/config.fast.yaml",
            "config_smart": "rag_local/config.smart.fast.yaml",
            "temp_config": "temp_configs/config.smart.fast.temp.yaml",
            "corpus_output": "data/corpus.smart.fast.jsonl",
            "collection": "docs_pc_smart_fast"
        })
    
    # Elaborate ogni configurazione
    collections = ["docs_pc"]  # Collection standard per test
    for cfg in configurations:
        logger.info(f"=== ELABORAZIONE CONFIGURAZIONE {cfg['name'].upper()} ===")
        
        # Step 2: Applica smart processing
        logger.info(f"Applico smart processing per {cfg['name']}...")
        success = apply_smart_process(
            corpus_path="data/corpus.jsonl",
            config_path=cfg["config_smart"],
            output_path=cfg["corpus_output"],
            skip_metadata=args.skip_metadata
        )
        if not success:
            logger.error(f"Smart processing fallito per {cfg['name']}")
            continue
            
        # Step 3: Crea configurazione temporanea per indicizzazione
        success = create_temp_config(
            base_config=cfg["config_base"],
            output_path=cfg["temp_config"],
            override_values={
                "chromadb.path": "data/chroma_new",
                "chromadb.collection_name": cfg["collection"]
            }
        )
        if not success:
            logger.error(f"Creazione configurazione temporanea fallita per {cfg['name']}")
            continue
            
        # Step 4: Indicizza corpus smart
        logger.info(f"Indicizzazione corpus smart per {cfg['name']}...")
        success = index_corpus(
            corpus_path=cfg["corpus_output"],
            config_path=cfg["temp_config"],
            collection_name=cfg["collection"]
        )
        if not success:
            logger.error(f"Indicizzazione fallita per {cfg['name']}")
            continue
            
        # Aggiungi collection per test
        collections.append(cfg["collection"])
    
    # Step 5: Esegui test comparativo
    if not args.skip_test and len(collections) > 1:
        logger.info("=== TEST COMPARATIVO RETRIEVAL ===")
        test_collections(collections)
    
    # Calcola tempo totale
    elapsed = time.time() - start_time
    logger.info(f"=== PROCESSO COMPLETATO IN {elapsed:.2f}s ===")
    logger.info(f"Collection generate: {', '.join(collections[1:])}")
    logger.info("Per usare le nuove collection:")
    logger.info("  set RAG_COLLECTION_NAME=docs_pc_smart_quality && python rag_local\\main.py --mode query --config quality --question \"Qual è il limite di luminosità ambiente per il controllo visivo?\"")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
