#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script principale per l'esecuzione ottimizzata del processo RAG.
Utilizza l'orchestratore per gestire la memoria in modo efficiente.

Questo script implementa il flusso di lavoro RAG completo:
1. Ingestione: estrazione del testo dai PDF
2. Chunking: suddivisione del testo in chunk
3. Arricchimento: estrazione di entità e metadati
4. Vettorializzazione: calcolo degli embedding
5. Indicizzazione: popolamento del vector store
"""

import os
import sys
import time
import json
import logging
import argparse
from datetime import datetime
from pathlib import Path

# Assicurati che la directory corrente sia nel path
current_dir = os.path.abspath(os.path.dirname(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Importa l'orchestratore
from orchestrator import (
    RAGOrchestrator,
    IngestPhase,
    ChunkPhase,
    EnrichPhase,
    VectorizePhase,
    IndexPhase
)

# Configura il logging
from core.logger import setup_logging, get_component_logger

# Ottieni il logger
try:
    setup_logging(log_level="INFO")
    logger = get_component_logger("run_rag_optimized")
except:
    logging.basicConfig(level=logging.INFO, 
                      format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger("run_rag_optimized")

def print_header(message):
    """Stampa un'intestazione."""
    print("\n" + "=" * 80)
    print(message)
    print("=" * 80)

def print_section(message):
    """Stampa una sezione."""
    print("\n" + "-" * 60)
    print(message)
    print("-" * 60)

def print_info(label, value):
    """Stampa un'informazione."""
    print(f"{label}: {value}")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Esecuzione ottimizzata del processo RAG")
    parser.add_argument("--config", type=str, default="configs/high.yaml", help="File di configurazione")
    parser.add_argument("--input-dir", type=str, default="procedure sistema", help="Directory dei file PDF")
    parser.add_argument("--output-dir", type=str, default="output", help="Directory di output")
    parser.add_argument("--temp-dir", type=str, default="temp", help="Directory temporanea")
    parser.add_argument("--phases", type=str, default="all", help="Fasi da eseguire (comma-separated): ingest,chunk,enrich,vectorize,index o 'all'")
    parser.add_argument("--max-files", type=int, default=None, help="Numero massimo di file da elaborare")
    parser.add_argument("--memory-limit", type=int, default=0, help="Limite di memoria in MB (0 = nessun limite)")
    parser.add_argument("--batch-size", type=int, default=1, help="Numero di documenti da elaborare per batch")
    parser.add_argument("--skip-errors", action="store_true", help="Continua l'elaborazione anche in caso di errori")
    parser.add_argument("--verbose", action="store_true", help="Abilita il logging dettagliato")
    
    args = parser.parse_args()
    
    # Imposta il livello di logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Stampa le informazioni iniziali
    print_header("ESECUZIONE OTTIMIZZATA DEL PROCESSO RAG")
    print_info("Data e ora", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print_info("File di configurazione", args.config)
    print_info("Directory di input", args.input_dir)
    print_info("Directory di output", args.output_dir)
    print_info("Directory temporanea", args.temp_dir)
    print_info("Fasi da eseguire", args.phases)
    print_info("Numero massimo di file", args.max_files or "Tutti")
    print_info("Limite di memoria", f"{args.memory_limit} MB" if args.memory_limit > 0 else "Nessuno")
    print_info("Dimensione batch", args.batch_size)
    print_info("Ignora errori", "Sì" if args.skip_errors else "No")
    print_info("Logging dettagliato", "Sì" if args.verbose else "No")
    
    # Crea le directory
    os.makedirs(args.output_dir, exist_ok=True)
    os.makedirs(args.temp_dir, exist_ok=True)
    
    # Determina quali fasi eseguire
    all_phases = ["ingest", "chunk", "enrich", "vectorize", "index"]
    phases_to_run = all_phases if args.phases == "all" else args.phases.split(",")
    
    # Valida le fasi
    for phase in phases_to_run:
        if phase not in all_phases:
            logger.error(f"Fase non valida: {phase}")
            return 1
    
    # Crea l'orchestratore
    try:
        print_section("Inizializzazione orchestratore")
        orchestrator = RAGOrchestrator(args.config)
        
        # Aggiungi le fasi all'orchestratore
        if "ingest" in phases_to_run:
            from core.config import load_config
            config = load_config(args.config)
            orchestrator.add_phase(IngestPhase(config))
            
        if "chunk" in phases_to_run:
            from core.config import load_config
            config = load_config(args.config)
            orchestrator.add_phase(ChunkPhase(config))
            
        if "enrich" in phases_to_run:
            from core.config import load_config
            config = load_config(args.config)
            orchestrator.add_phase(EnrichPhase(config))
            
        if "vectorize" in phases_to_run:
            from core.config import load_config
            config = load_config(args.config)
            orchestrator.add_phase(VectorizePhase(config))
            
        if "index" in phases_to_run:
            from core.config import load_config
            config = load_config(args.config)
            orchestrator.add_phase(IndexPhase(config))
        
    except Exception as e:
        logger.error(f"Errore nell'inizializzazione dell'orchestratore: {e}")
        return 1
    
    # Esegui la pipeline
    try:
        print_section("Esecuzione pipeline RAG")
        start_time = time.time()
        
        # Crea i percorsi dei file temporanei
        temp_files = {
            "ingest": os.path.join(args.temp_dir, "ingest.jsonl"),
            "chunk": os.path.join(args.temp_dir, "chunk.jsonl"),
            "enrich": os.path.join(args.temp_dir, "enrich.jsonl"),
            "vectorize": os.path.join(args.temp_dir, "vectorize.jsonl"),
            "index": os.path.join(args.output_dir, "indexed_corpus.jsonl")
        }
        
        # Fase di ingestione
        if "ingest" in phases_to_run:
            print_section("Fase: ingest")
            result = orchestrator.process_pdf_directory(
                args.input_dir,
                temp_files["ingest"],
                args.max_files
            )
            
            if not result["success"] and not args.skip_errors:
                logger.error("Errore nella fase di ingestione")
                return 1
                
            print_info("Documenti elaborati", result["documents_processed"])
            print_info("Documenti falliti", result["documents_failed"])
            print_info("Tempo di elaborazione", f"{result['processing_time']:.2f} secondi")
            
        # Fase di chunking
        current_input = temp_files["ingest"] if "ingest" in phases_to_run else None
        if "chunk" in phases_to_run and current_input:
            print_section("Fase: chunk")
            result = orchestrator.process_jsonl(current_input, temp_files["chunk"])
            
            if not result["success"] and not args.skip_errors:
                logger.error("Errore nella fase di chunking")
                return 1
                
            print_info("Documenti elaborati", result["documents_processed"])
            print_info("Documenti falliti", result["documents_failed"])
            print_info("Tempo di elaborazione", f"{result['processing_time']:.2f} secondi")
            
            current_input = temp_files["chunk"]
            
        # Fase di arricchimento
        if "enrich" in phases_to_run and current_input:
            print_section("Fase: enrich")
            result = orchestrator.process_jsonl(current_input, temp_files["enrich"])
            
            if not result["success"] and not args.skip_errors:
                logger.error("Errore nella fase di arricchimento")
                return 1
                
            print_info("Documenti elaborati", result["documents_processed"])
            print_info("Documenti falliti", result["documents_failed"])
            print_info("Tempo di elaborazione", f"{result['processing_time']:.2f} secondi")
            
            current_input = temp_files["enrich"]
            
        # Fase di vettorializzazione
        if "vectorize" in phases_to_run and current_input:
            print_section("Fase: vectorize")
            result = orchestrator.process_jsonl(current_input, temp_files["vectorize"])
            
            if not result["success"] and not args.skip_errors:
                logger.error("Errore nella fase di vettorializzazione")
                return 1
                
            print_info("Documenti elaborati", result["documents_processed"])
            print_info("Documenti falliti", result["documents_failed"])
            print_info("Tempo di elaborazione", f"{result['processing_time']:.2f} secondi")
            
            current_input = temp_files["vectorize"]
            
        # Fase di indicizzazione
        if "index" in phases_to_run and current_input:
            print_section("Fase: index")
            result = orchestrator.process_jsonl(current_input, temp_files["index"])
            
            if not result["success"] and not args.skip_errors:
                logger.error("Errore nella fase di indicizzazione")
                return 1
                
            print_info("Documenti elaborati", result["documents_processed"])
            print_info("Documenti falliti", result["documents_failed"])
            print_info("Tempo di elaborazione", f"{result['processing_time']:.2f} secondi")
        
        # Calcola le statistiche finali
        end_time = time.time()
        total_time = end_time - start_time
        
        # Stampa il riepilogo
        print_header("RIEPILOGO PIPELINE RAG")
        print_info("Fasi eseguite", ", ".join(phases_to_run))
        print_info("Documenti elaborati", orchestrator.stats["documents_processed"])
        print_info("Documenti falliti", orchestrator.stats["documents_failed"])
        print_info("Tempo totale", f"{total_time:.2f} secondi")
        print_info("Utilizzo massimo memoria", f"{orchestrator.stats['max_memory_mb']:.2f} MB")
        
        # Salva il report
        report_path = os.path.join(args.output_dir, "pipeline_report.json")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "config": args.config,
                "input_dir": args.input_dir,
                "output_dir": args.output_dir,
                "phases": phases_to_run,
                "stats": orchestrator.stats
            }, f, ensure_ascii=False, indent=2)
            
        print_info("Report salvato in", report_path)
        
        return 0
        
    except Exception as e:
        logger.error(f"Errore nell'esecuzione della pipeline: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())



