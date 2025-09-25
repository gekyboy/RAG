#!/usr/bin/env python
"""
Script per arricchire il corpus con metadati estratti da LLM.

Questo script utilizza il MetadataEnricher da tools/metadata_enricher.py
per processare un corpus JSONL ed estrarre metadati strutturati dai chunk
di testo tramite un LLM.

Usage:
    python -m scripts.enrich_metadata --config config.smart.quality.yaml [--limit N] [--force]
    
Esempio di attivazione via env vars:
    RAG_METADATA_ENABLED=1 RAG_METADATA_LLM=qwen2.5:7b-instruct python -m scripts.enrich_metadata --config quality
"""

import os
import sys
import logging
import argparse
from pathlib import Path

# Aggiungi la directory del repo alla path per importare i moduli
repo_root = Path(__file__).resolve().parents[1]
sys.path.append(str(repo_root))

from rag_local.rag.config import load_config
from tools.metadata_enricher import MetadataEnricher

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("enrich_metadata")

def main():
    """Entry point principale."""
    parser = argparse.ArgumentParser(description="Arricchire il corpus con metadati estratti da LLM")
    parser.add_argument("--config", type=str, default="quality", help="Config alias o path")
    parser.add_argument("--limit", type=int, help="Limite dei chunk da processare")
    parser.add_argument("--force", action="store_true", help="Forza riprocessamento di chunk esistenti")
    parser.add_argument("--mode", type=str, choices=["legacy", "smart"], 
                      help="Override modalità splitter")
    parser.add_argument("--metadata-enabled", action="store_true", 
                      help="Override attivazione metadata")
    parser.add_argument("--no-metadata", action="store_true", 
                      help="Override disattivazione metadata")
    parser.add_argument("--output", type=str, help="Path output personalizzato")
    parser.add_argument("--dry-run", action="store_true", 
                      help="Esegui in modalità dry run (nessuna scrittura)")
    args = parser.parse_args()
    
    # Carica configurazione base
    cfg = load_config(args.config)
    
    # Applica override da env vars e argomenti
    # 1. Environment variables
    if os.environ.get("RAG_SPLITTER_MODE"):
        mode = os.environ["RAG_SPLITTER_MODE"].lower()
        if mode in ("legacy", "smart"):
            cfg.splitter = cfg.splitter or {}
            cfg.splitter["mode"] = mode
            logger.info(f"Override splitter mode via env: {mode}")
    
    if os.environ.get("RAG_METADATA_ENABLED"):
        enabled = os.environ["RAG_METADATA_ENABLED"].lower() in ("1", "true", "yes", "on")
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["enabled"] = enabled
        logger.info(f"Override metadata enabled via env: {enabled}")
    
    if os.environ.get("RAG_METADATA_LLM"):
        llm = os.environ["RAG_METADATA_LLM"]
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["llm"] = llm
        logger.info(f"Override metadata LLM via env: {llm}")
    
    if os.environ.get("RAG_METADATA_OUTPUT"):
        output_path = os.environ["RAG_METADATA_OUTPUT"]
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["schema"] = cfg.metadata.get("schema", {})
        cfg.metadata["schema"]["output_path"] = output_path
        logger.info(f"Override metadata output via env: {output_path}")
    
    # 2. Command line arguments
    if args.mode:
        cfg.splitter = cfg.splitter or {}
        cfg.splitter["mode"] = args.mode
        logger.info(f"Override splitter mode via arg: {args.mode}")
    
    if args.metadata_enabled:
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["enabled"] = True
        logger.info("Override metadata enabled via arg: True")
    
    if args.no_metadata:
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["enabled"] = False
        logger.info("Override metadata enabled via arg: False")
    
    if args.output:
        cfg.metadata = cfg.metadata or {}
        cfg.metadata["schema"] = cfg.metadata.get("schema", {})
        cfg.metadata["schema"]["output_path"] = args.output
        logger.info(f"Override metadata output via arg: {args.output}")
    
    # Verifica se metadata è abilitato
    metadata_enabled = getattr(cfg, "metadata", {}).get("enabled", False)
    if not metadata_enabled:
        logger.error("Metadata extraction is not enabled in config. "
                   "Use --metadata-enabled or set RAG_METADATA_ENABLED=1")
        return 1
    
    # Mostra configurazione effettiva
    logger.info(f"Config: {args.config}")
    logger.info(f"Metadata enabled: {metadata_enabled}")
    logger.info(f"Metadata LLM: {getattr(cfg, 'metadata', {}).get('llm', 'N/A')}")
    logger.info(f"Corpus path: {cfg.paths.get('corpus_jsonl')}")
    output_path = getattr(cfg, "metadata", {}).get("schema", {}).get("output_path", "N/A")
    logger.info(f"Output path: {output_path}")
    
    if args.dry_run:
        logger.info("DRY RUN: nessuna operazione di scrittura verrà eseguita")
        return 0
    
    # Crea enricher
    try:
        enricher = MetadataEnricher(cfg)
    except Exception as e:
        logger.error(f"Error creating MetadataEnricher: {str(e)}")
        return 1
    
    # Verifica disponibilità LLM
    if not enricher.check_llm_availability():
        logger.error(f"LLM {enricher.model} non disponibile in Ollama")
        return 1
    
    # Processa corpus
    corpus_path = cfg.paths.get("corpus_jsonl")
    if not corpus_path or not os.path.exists(corpus_path):
        logger.error(f"Corpus JSONL non trovato: {corpus_path}")
        return 1
    
    try:
        count = enricher.process_corpus(
            corpus_path, 
            limit=args.limit,
            skip_existing=not args.force
        )
        
        logger.info(f"Processati con successo {count} chunk")
        logger.info(f"Metadati salvati in {enricher.output_path}")
        return 0
    except Exception as e:
        logger.error(f"Error processing corpus: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
