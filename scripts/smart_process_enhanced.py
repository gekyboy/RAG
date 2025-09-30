#!/usr/bin/env python
"""
Smart Process Enhanced - Processo di Smart Chunking e Metadata Extraction migliorato

Questo script applica smart chunking e estrazione metadati a un corpus esistente,
con miglioramenti specifici per rilevare valori numerici e riferimenti normativi.
"""

import os
import sys
import json
import re
import argparse
import logging
import yaml
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("smart_process")

# Path repository
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(REPO_ROOT))

# Controlla disponibilità metadata_enricher
HAS_ENRICHER = False
try:
    # Primo tentativo: metadati migliorati
    sys.path.insert(0, str(REPO_ROOT))
    from tools.metadata_enricher_enhanced import MetadataEnricher
    HAS_ENRICHER = True
    logger.info("Usando metadata_enricher_enhanced per estrazione metadati")
except ImportError:
    try:
        # Secondo tentativo: metadati originali
        from tools.metadata_enricher import MetadataEnricher
        HAS_ENRICHER = True
        logger.info("Usando metadata_enricher per estrazione metadati")
    except ImportError:
        logger.warning("tools.metadata_enricher non trovato. L'estrazione metadati non sarà disponibile.")
        HAS_ENRICHER = False


def load_config(config_path: str) -> Dict[str, Any]:
    """Carica configurazione da file YAML.
    
    Args:
        config_path: Percorso file configurazione
        
    Returns:
        Dizionario configurazione
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.error(f"Errore caricamento configurazione {config_path}: {e}")
        raise


def load_corpus(corpus_path: str) -> List[Dict[str, Any]]:
    """Carica corpus da file JSONL.
    
    Args:
        corpus_path: Percorso file corpus
        
    Returns:
        Lista di chunk
    """
    corpus = []
    try:
        with open(corpus_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    corpus.append(json.loads(line))
        logger.info(f"Corpus caricato: {len(corpus)} chunk")
        return corpus
    except Exception as e:
        logger.error(f"Errore caricamento corpus {corpus_path}: {e}")
        raise


def apply_smart_chunking(corpus: List[Dict[str, Any]], config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Applica smart chunking a un corpus esistente.
    
    Args:
        corpus: Lista di chunk esistente
        config: Configurazione con parametri per smart chunking
        
    Returns:
        Lista di chunk ottimizzati
    """
    splitter_cfg = config.get("splitter", {})
    if splitter_cfg.get("mode", "legacy") != "smart":
        logger.warning("Smart chunking non abilitato in configurazione, corpus non modificato")
        return corpus.copy()
        
    # Parametri chunking
    params = splitter_cfg.get("params", {})
    chunk_size = params.get("chunk_size_base", 1000)
    overlap_default = params.get("overlap_default", 200)
    overlap_table = params.get("overlap_if_table_or_numbers", 300)
    overlap_plain = params.get("overlap_if_plain", 150)
    
    # Pattern rilevamento contenuto
    patterns = splitter_cfg.get("smart_patterns", {})
    table_pattern = patterns.get("table_pattern", r"\|[-+|]+\|")
    number_pattern = patterns.get("number_pattern", r"\b\d+(?:[,.]\d+)?\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\b")
    heading_pattern = patterns.get("heading_pattern", r"^\s*(?:\d+(?:\.\d+)*\s+)?[A-Z][A-Za-z0-9\s]+\s*$")
    
    # Compila regex
    table_regex = re.compile(table_pattern)
    number_regex = re.compile(number_pattern)
    heading_regex = re.compile(heading_pattern, re.MULTILINE)
    
    # Funzione per determinare overlap ottimale
    def determine_overlap(text: str) -> int:
        """Determina overlap ottimale in base al contenuto."""
        has_table = bool(table_regex.search(text))
        has_numbers = bool(number_regex.search(text))
        has_heading = bool(heading_regex.search(text))
        
        if has_table or has_numbers:
            logger.debug(f"Rilevata tabella o numeri, overlap aumentato a {overlap_table}")
            return overlap_table
        elif has_heading:
            logger.debug(f"Rilevata intestazione, overlap default {overlap_default}")
            return overlap_default
        else:
            logger.debug(f"Testo semplice, overlap ridotto a {overlap_plain}")
            return overlap_plain
    
    # Migliora pattern per numeri con unità di misura
    def enhance_numeric_context(text: str) -> str:
        """Migliora il contesto intorno ai valori numerici."""
        # Trova tutti i match di numeri con unità
        matches = list(number_regex.finditer(text))
        if not matches:
            return text
            
        # Ottimizza il testo per preservare il contesto attorno ai numeri
        for match in matches:
            # Estrai il contesto della frase
            start_idx = max(0, match.start() - 100)
            end_idx = min(len(text), match.end() + 100)
            
            # Aggiungi marcatori speciali attorno ai numeri importanti
            # Questo è solo interno al processo, non modifica l'output finale
            text = text[:match.start()] + "§§§" + text[match.start():match.end()] + "§§§" + text[match.end():]
            
        return text
    
    # Applica smart chunking
    smart_corpus = []
    for chunk in corpus:
        # Copia base del chunk
        smart_chunk = chunk.copy()
        
        # Determina overlap ottimale
        text = chunk.get("text", "")
        enhanced_text = enhance_numeric_context(text)
        overlap = determine_overlap(enhanced_text)
        
        # Aggiungi informazione smart al metadata
        metadata = chunk.get("metadata", {}).copy()
        metadata["smart_chunking"] = {
            "applied": True,
            "overlap": overlap,
            "has_table": bool(table_regex.search(text)),
            "has_numbers": bool(number_regex.search(text)),
            "has_heading": bool(heading_regex.search(text)),
            "numeric_values": [m.group(0) for m in number_regex.finditer(text)]
        }
        smart_chunk["metadata"] = metadata
        
        # Aggiungi chunk alla lista
        smart_corpus.append(smart_chunk)
        
    logger.info(f"Smart chunking applicato: {len(smart_corpus)} chunk ottimizzati")
    return smart_corpus


def process_corpus(corpus_path: str, config_path: str, output_corpus: Optional[str] = None,
                  extract_metadata: bool = True) -> bool:
    """Processo completo di smart chunking e estrazione metadati.
    
    Args:
        corpus_path: Percorso file corpus
        config_path: Percorso file configurazione
        output_corpus: Percorso output corpus smart (opzionale)
        extract_metadata: Se estrarre metadati
        
    Returns:
        True se processo completato con successo
    """
    # Carica configurazione
    logger.info(f"Caricamento configurazione da {config_path}")
    cfg = load_config(config_path)
    
    # Carica corpus
    logger.info(f"Caricamento corpus da {corpus_path}")
    corpus = load_corpus(corpus_path)
    
    # Applica smart chunking
    logger.info("Applicazione smart chunking...")
    smart_corpus = apply_smart_chunking(corpus, cfg)
    
    # Determina percorso output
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
    parser = argparse.ArgumentParser(description="Smart Process - Smart Chunking e Metadata Extraction")
    parser.add_argument("--config", required=True, help="Percorso configurazione YAML")
    parser.add_argument("--corpus", default="data/corpus.jsonl", help="Percorso corpus JSONL")
    parser.add_argument("--output", help="Percorso output corpus smart (opzionale)")
    parser.add_argument("--skip-metadata", action="store_true", help="Salta estrazione metadati")
    args = parser.parse_args()
    
    try:
        success = process_corpus(
            corpus_path=args.corpus,
            config_path=args.config,
            output_corpus=args.output,
            extract_metadata=not args.skip_metadata
        )
        
        if success:
            logger.info("Processo completato con successo!")
            return 0
        else:
            logger.error("Processo fallito!")
            return 1
    except Exception as e:
        logger.exception(f"Errore durante il processo: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
