#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per l'arricchimento dei chunk con metadati strutturali e NER.
"""

import os
import sys
import json
import logging
import argparse
from typing import List, Dict, Any
from glob import glob
import time

# Configurazione logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("process_enrichment")

# Aggiungi la directory principale al path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.insert(0, parent_dir)

# Prova a importare i moduli necessari
try:
    # Prima prova con i moduli direttamente
    from enrichment.metadata import enrich_metadata
    from enrichment.ner import extract_entities
except ImportError:
    try:
        # Prova con il namespace rag
        from rag.enrichment.metadata import enrich_metadata
        from rag.enrichment.ner import extract_entities
    except ImportError:
        logger.error("Impossibile importare i moduli di enrichment.")
        # Implementa funzioni di fallback
        def enrich_metadata(text, metadata=None):
            """Implementazione di fallback per l'arricchimento dei metadati."""
            if not metadata:
                metadata = {}
                
            # Estrai alcune informazioni basiche dal testo
            enriched = metadata.copy()
            
            # Lunghezza del testo
            enriched["text_length"] = len(text)
            
            # Stima del numero di parole
            enriched["word_count"] = len(text.split())
            
            # Se il metadata contiene già informazioni sul documento, mantienile
            if "doc_type" in metadata and "doc_code" in metadata:
                # Aggiungi una label descrittiva
                doc_types = {
                    "PS": "Procedura Sistema",
                    "IL": "Istruzione Lavoro",
                    "MR": "Modulo Registrazione",
                    "WO": "Workplace Organization"
                }
                enriched["doc_type_description"] = doc_types.get(metadata["doc_type"], metadata["doc_type"])
            
            return enriched
        
        def extract_entities(text):
            """Implementazione di fallback per l'estrazione delle entità."""
            # Estrai pattern comuni con regex
            import re
            
            entities = {
                "norms": [],
                "codes": [],
                "values": []
            }
            
            # Cerca norme (es. UNI EN ISO 9001)
            norm_pattern = r'(UNI|ISO|EN)\s+(?:EN\s+)?(?:ISO\s+)?(\d+(?:-\d+)*)'
            for match in re.finditer(norm_pattern, text):
                entities["norms"].append(match.group(0))
            
            # Cerca codici documento (es. IL-08_21)
            code_pattern = r'(PS|IL|MR|WO)-(\d+)[_-](\d+)'
            for match in re.finditer(code_pattern, text):
                entities["codes"].append(match.group(0))
            
            # Cerca valori numerici con unità
            value_pattern = r'(\d+(?:\.\d+)?)\s*(mm|cm|m|kg|g|lx|°C|°F|%)'
            for match in re.finditer(value_pattern, text):
                entities["values"].append(match.group(0))
            
            # Rimuovi duplicati
            for key in entities:
                entities[key] = list(set(entities[key]))
            
            return entities

def enrich_chunks(chunks_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Arricchisce i chunk con metadati strutturali e NER.
    
    Args:
        chunks_data: Dati dei chunk
        
    Returns:
        Dict[str, Any]: Dati arricchiti
    """
    source = chunks_data.get("source", "")
    chunks = chunks_data.get("chunks", [])
    
    enriched_chunks = []
    
    for i, chunk in enumerate(chunks):
        try:
            text = chunk.get("text", "")
            metadata = chunk.get("metadata", {})
            
            # Arricchisci i metadati
            enriched_metadata = enrich_metadata(text, metadata)
            
            # Estrai le entità
            entities = extract_entities(text)
            
            # Combina i risultati
            enriched_chunk = {
                "text": text,
                "metadata": {
                    **enriched_metadata,
                    "entities": entities
                }
            }
            
            enriched_chunks.append(enriched_chunk)
            
        except Exception as e:
            logger.error(f"Errore nell'arricchimento del chunk {i}: {e}")
            # Includi il chunk originale se l'arricchimento fallisce
            enriched_chunks.append(chunk)
    
    # Prepara il risultato
    result = {
        "source": source,
        "chunk_count": len(enriched_chunks),
        "chunking_method": chunks_data.get("chunking_method", "unknown"),
        "chunk_size": chunks_data.get("chunk_size", 0),
        "chunk_overlap": chunks_data.get("chunk_overlap", 0),
        "enrichment_method": "ner_metadata",
        "chunks": enriched_chunks
    }
    
    return result

def process_directory(input_dir: str, output_dir: str) -> None:
    """
    Processa tutti i file JSON in una directory, arricchendo i chunk.
    
    Args:
        input_dir: Directory di input contenente i file JSON dei chunk
        output_dir: Directory di output per i chunk arricchiti
    """
    # Crea la directory di output se non esiste
    os.makedirs(output_dir, exist_ok=True)
    
    # Cerca tutti i file JSON nella directory di input
    json_files = glob(os.path.join(input_dir, "*_chunks.json"))
    
    if not json_files:
        logger.error(f"Nessun file JSON di chunk trovato in {input_dir}")
        return
    
    logger.info(f"Trovati {len(json_files)} file JSON di chunk in {input_dir}")
    
    # Processa ogni file
    for i, json_file in enumerate(json_files):
        logger.info(f"Elaborazione del file {i+1}/{len(json_files)}: {json_file}")
        
        try:
            # Carica i dati dei chunk
            with open(json_file, 'r', encoding='utf-8') as f:
                chunks_data = json.load(f)
            
            # Arricchisci i chunk
            enriched_data = enrich_chunks(chunks_data)
            
            # Salva i chunk arricchiti in un file JSON
            base_name = os.path.splitext(os.path.basename(json_file))[0].replace("_chunks", "")
            output_file = os.path.join(output_dir, f"{base_name}_enriched.json")
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(enriched_data, f, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione di {json_file}: {e}")
    
    logger.info(f"Arricchimento completato per {len(json_files)} file.")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Arricchisci i chunk con metadati e NER.")
    parser.add_argument("--input_dir", type=str, required=True,
                        help="Directory di input contenente i file JSON dei chunk")
    parser.add_argument("--output_dir", type=str, required=True,
                        help="Directory di output per i chunk arricchiti")
    
    args = parser.parse_args()
    
    start_time = time.time()
    process_directory(
        input_dir=args.input_dir,
        output_dir=args.output_dir
    )
    elapsed_time = time.time() - start_time
    
    logger.info(f"Processo completato in {elapsed_time:.2f} secondi.")

if __name__ == "__main__":
    main()






