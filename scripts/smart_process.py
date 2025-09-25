#!/usr/bin/env python
"""
Smart Process Script - Applica smart chunking e estrazione metadati al corpus esistente.

Questo script lavora in sequenza al sistema esistente:
1. Legge un corpus JSONL esistente (già creato con il sistema standard)
2. Applica smart chunking secondo le configurazioni
3. Estrae metadati tramite qwen2.5 se abilitato
4. Salva un nuovo corpus JSONL arricchito e il file metadata.jsonl separato

Usage:
    python -m scripts.smart_process --config rag_local/config.smart.quality.yaml [--output-corpus data/corpus.smart.jsonl]
"""

import os
import sys
import json
import logging
import argparse
import re
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import requests
import yaml

# Aggiungi la directory del repo alla path per importare i moduli
repo_root = Path(__file__).resolve().parents[1]
sys.path.append(str(repo_root))

from rag_local.rag.config import load_config
from rag_local.rag.tokenizer import get_tokenizer, build_boundary_regex

# Importa metadata_enricher se esiste
try:
    from tools.metadata_enricher import MetadataEnricher
    HAS_ENRICHER = True
except ImportError:
    HAS_ENRICHER = False
    print("[AVVISO] tools.metadata_enricher non trovato. L'estrazione metadati non sarà disponibile.")

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("smart_process")

class SmartChunker:
    """Implementa lo smart chunking secondo le configurazioni."""
    
    def __init__(self, config: Dict[str, Any]):
        """Inizializza lo smart chunker con la configurazione."""
        self.config = config
        self.splitter_cfg = config.get("splitter", {})
        
        # Parametri di base
        params = self.splitter_cfg.get("params", {})
        self.chunk_size_base = params.get("chunk_size_base", 600)
        self.overlap_default = params.get("overlap_default", 150)
        self.overlap_if_table_or_numbers = params.get("overlap_if_table_or_numbers", 200)
        self.overlap_if_plain = params.get("overlap_if_plain", 100)
        
        # Pattern smart
        patterns = self.splitter_cfg.get("smart_patterns", {})
        self.table_pattern = self._compile_pattern(patterns.get("table_pattern", "\\|[-+|]+\\|"))
        self.number_pattern = self._compile_pattern(patterns.get("number_pattern", "\\b\\d+(?:[,.](\\d+))?\\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\\b"))
        self.heading_pattern = self._compile_pattern(patterns.get("heading_pattern", "^\\s*(?:\\d+(?:\\.\\d+)*\\s+)?[A-Z][\\w\\s]+\\s*$"))
        
        # Tokenizer
        model_path = config.get("ingest", {}).get("tokenizer", {}).get("model_path")
        heur_cpt = float(config.get("ingest", {}).get("tokenizer", {}).get("heuristic_chars_per_token", 4.0))
        self.tokenizer = get_tokenizer(model_path=model_path, heuristic_chars_per_token=heur_cpt)
        
        # Boundary pattern
        boundary_pattern = config.get("ingest", {}).get("tokenizer", {}).get("boundary_pattern")
        self.boundary_re = build_boundary_regex(boundary_pattern)

    def _compile_pattern(self, pattern: str) -> re.Pattern:
        """Compila una regex pattern."""
        try:
            return re.compile(pattern, re.MULTILINE)
        except Exception as e:
            logger.warning(f"Errore nella compilazione della regex '{pattern}': {str(e)}")
            return re.compile(r"$^")  # Regex che non matcha nulla
    
    def detect_content_type(self, text: str) -> str:
        """Rileva il tipo di contenuto: table, numbers, heading o plain."""
        if self.table_pattern.search(text):
            return "table"
        elif self.number_pattern.search(text):
            return "numbers"
        elif self.heading_pattern.search(text):
            return "heading"
        else:
            return "plain"
    
    def get_overlap_for_content(self, content_type: str) -> int:
        """Determina l'overlap appropriato in base al tipo di contenuto."""
        if content_type == "table" or content_type == "numbers":
            return self.overlap_if_table_or_numbers
        elif content_type == "plain":
            return self.overlap_if_plain
        return self.overlap_default
    
    def process_chunk(self, chunk: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Applica smart chunking a un singolo chunk."""
        text = chunk.get("text", "")
        if not text:
            return [chunk]
        
        # Rileva tipo di contenuto
        content_type = self.detect_content_type(text)
        
        # Determina overlap
        overlap = self.get_overlap_for_content(content_type)
        
        # Prepara parametri per tokenizzazione
        target_tokens = self.chunk_size_base
        overlap_tokens = overlap
        
        # Tokenizza e split
        from rag_local.rag.tokenizer import SplitChunk
        split_chunks = self.tokenizer.split(
            text=text,
            target_tokens=target_tokens,
            overlap_tokens=overlap_tokens,
            boundary_regex=self.boundary_re
        )
        
        # Se non ci sono split, ritorna il chunk originale
        if not split_chunks:
            chunk["smart_metadata"] = {
                "content_type": content_type,
                "smart_chunked": False
            }
            return [chunk]
        
        # Altrimenti crea nuovi chunk
        results = []
        for i, sc in enumerate(split_chunks):
            # Copia i metadati originali
            metadata = dict(chunk.get("metadata", {}) or {})
            # Aggiungi metadati smart
            metadata["smart_metadata"] = {
                "content_type": content_type,
                "smart_chunked": True,
                "chunk_index": i,
                "total_chunks": len(split_chunks),
                "boundary_label": sc.boundary_label
            }
            
            # Crea nuovo ID per il chunk smart
            import hashlib
            h = hashlib.sha1()
            h.update(sc.text.encode("utf-8", errors="ignore"))
            h.update(str(metadata).encode("utf-8", errors="ignore"))
            chunk_id = f"{chunk['id']}_smart_{i}_{h.hexdigest()[:8]}"
            
            # Crea nuovo chunk
            new_chunk = {
                "id": chunk_id,
                "text": sc.text,
                "metadata": metadata,
                "parent_id": chunk["id"]  # Riferimento al chunk originale
            }
            results.append(new_chunk)
        
        return results

def process_corpus(corpus_path: str, config_path: str, output_corpus: str = None, 
                  extract_metadata: bool = True):
    """Processa l'intero corpus con smart chunking e estrazione metadati."""
    # Carica configurazione
    cfg = None
    if config_path.endswith(".yaml") or config_path.endswith(".yml"):
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    else:
        cfg = load_config(config_path)
    
    # Verifica se lo smart chunking è abilitato
    splitter_cfg = cfg.get("splitter", {})
    mode = splitter_cfg.get("mode", "legacy").lower()
    
    if mode != "smart":
        logger.warning(f"Smart chunking non abilitato in configurazione (mode = {mode}). Attivalo con splitter.mode = 'smart'.")
        return False
    
    # Carica corpus originale
    logger.info(f"Caricando corpus da {corpus_path}...")
    corpus = []
    try:
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    obj = json.loads(line.strip())
                    corpus.append(obj)
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        logger.error(f"Errore nel caricamento del corpus: {str(e)}")
        return False
    
    logger.info(f"Caricati {len(corpus)} chunk dal corpus originale.")
    
    # Inizializza smart chunker
    chunker = SmartChunker(cfg)
    
    # Processa ogni chunk
    smart_corpus = []
    for chunk in corpus:
        smart_chunks = chunker.process_chunk(chunk)
        smart_corpus.extend(smart_chunks)
    
    logger.info(f"Creati {len(smart_corpus)} chunk dopo smart chunking.")
    
    # Output path
    if not output_corpus:
        output_corpus = corpus_path.replace(".jsonl", ".smart.jsonl")
    
    # Salva corpus smart
    with open(output_corpus, "w", encoding="utf-8") as f:
        for chunk in smart_corpus:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    
    logger.info(f"Corpus smart salvato in {output_corpus}.")
    
    # Estrai metadati se richiesto
    if extract_metadata and HAS_ENRICHER:
        metadata_cfg = cfg.get("metadata", {})
        if metadata_cfg.get("enabled", False):
            logger.info("Avvio estrazione metadati...")
            enricher = MetadataEnricher(cfg)
            
            if not enricher.check_llm_availability():
                logger.error(f"LLM {enricher.model} non disponibile. Estrazione metadati saltata.")
            else:
                count = enricher.process_corpus(output_corpus)
                logger.info(f"Estratti metadati per {count} chunk.")
        else:
            logger.info("Estrazione metadati non abilitata in configurazione.")
    elif extract_metadata:
        logger.warning("Estrazione metadati richiesta ma tools.metadata_enricher non disponibile.")
    
    return True

def main():
    """Punto di ingresso principale."""
    parser = argparse.ArgumentParser(description="Smart Process: Smart chunking e estrazione metadati")
    parser.add_argument("--config", type=str, required=True, help="Path alla configurazione smart")
    parser.add_argument("--corpus", type=str, help="Path al corpus originale (default: dal config)")
    parser.add_argument("--output-corpus", type=str, help="Path dove salvare il corpus smart")
    parser.add_argument("--no-metadata", action="store_true", help="Disattiva estrazione metadati")
    args = parser.parse_args()
    
    # Carica configurazione per trovare corpus path
    cfg = None
    corpus_path = args.corpus
    
    if not corpus_path:
        if args.config.endswith(".yaml") or args.config.endswith(".yml"):
            with open(args.config, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = load_config(args.config)
        
        corpus_path = cfg.get("paths", {}).get("corpus_jsonl", "data/corpus.jsonl")
    
    if not os.path.exists(corpus_path):
        logger.error(f"Corpus non trovato: {corpus_path}")
        return 1
    
    # Processa corpus
    success = process_corpus(
        corpus_path=corpus_path,
        config_path=args.config,
        output_corpus=args.output_corpus,
        extract_metadata=not args.no_metadata
    )
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
