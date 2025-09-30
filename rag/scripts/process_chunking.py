#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per il chunking dei documenti estratti dai PDF.
Supporta sia chunking tradizionale che ibrido/semantico.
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
logger = logging.getLogger("process_chunking")

# Aggiungi la directory principale al path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.insert(0, parent_dir)

# Prova a importare i moduli necessari
try:
    # Prima prova con i moduli direttamente
    from ingest.chunking import chunk_text
    from ingest.hybrid_chunking import hybrid_chunk_text
except ImportError:
    try:
        # Prova con il namespace rag
        from rag.ingest.chunking import chunk_text
        from rag.ingest.hybrid_chunking import hybrid_chunk_text
    except ImportError:
        logger.error("Impossibile importare i moduli di chunking.")
        # Implementa funzioni di fallback
        def chunk_text(text, metadata=None, chunk_size=800, chunk_overlap=200):
            """Implementazione di fallback per il chunking tradizionale."""
            if not text:
                return []
                
            chunks = []
            start = 0
            while start < len(text):
                end = min(start + chunk_size, len(text))
                # Se non siamo alla fine, cerca il punto o lo spazio più vicino
                if end < len(text):
                    # Trova l'ultima occorrenza di ., !, ? o \n
                    last_period = max(
                        text.rfind('.', start, end),
                        text.rfind('!', start, end),
                        text.rfind('?', start, end),
                        text.rfind('\n', start, end)
                    )
                    # Se trovato, termina il chunk lì
                    if last_period != -1 and last_period > start + chunk_size // 2:
                        end = last_period + 1
                
                chunk = text[start:end]
                
                # Crea il chunk con metadati
                chunk_metadata = metadata.copy() if metadata else {}
                chunk_metadata.update({
                    "chunk_index": len(chunks),
                    "chunk_start": start,
                    "chunk_end": end
                })
                
                chunks.append({
                    "text": chunk,
                    "metadata": chunk_metadata
                })
                
                # Avanza, considerando la sovrapposizione
                start = start + chunk_size - chunk_overlap
            
            return chunks
            
        def hybrid_chunk_text(text, metadata=None, chunk_size=800, chunk_overlap=200):
            """Implementazione di fallback per il chunking ibrido."""
            logger.warning("Usando chunking tradizionale come fallback (hybrid_chunk_text non disponibile)")
            return chunk_text(text, metadata, chunk_size, chunk_overlap)

def process_document(doc_data: Dict[str, Any], chunk_size: int, chunk_overlap: int, use_hybrid: bool) -> List[Dict[str, Any]]:
    """
    Processa un documento suddividendolo in chunk.
    
    Args:
        doc_data: Dati del documento
        chunk_size: Dimensione dei chunk
        chunk_overlap: Sovrapposizione tra chunk
        use_hybrid: Se utilizzare il chunking ibrido
        
    Returns:
        List[Dict[str, Any]]: Lista di chunk
    """
    text = doc_data.get("text", "")
    metadata = doc_data.get("metadata", {})
    
    # Se il documento non ha testo, ritorna una lista vuota
    if not text or not isinstance(text, str):
        logger.warning(f"Documento senza testo valido: {metadata.get('filename', 'sconosciuto')}")
        return []
    
    # Esegui il chunking appropriato
    if use_hybrid:
        logger.info(f"Eseguendo chunking ibrido per {metadata.get('filename', 'documento')}")
        chunks = hybrid_chunk_text(
            text=text,
            metadata=metadata,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
    else:
        logger.info(f"Eseguendo chunking tradizionale per {metadata.get('filename', 'documento')}")
        chunks = chunk_text(
            text=text,
            metadata=metadata,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
    
    logger.info(f"Creati {len(chunks)} chunk per {metadata.get('filename', 'documento')}")
    return chunks

def process_directory(input_dir: str, output_dir: str, chunk_size: int, chunk_overlap: int, use_hybrid: bool) -> None:
    """
    Processa tutti i file JSON in una directory, estraendo il testo e suddividendolo in chunk.
    
    Args:
        input_dir: Directory di input contenente i file JSON
        output_dir: Directory di output per i chunk
        chunk_size: Dimensione dei chunk
        chunk_overlap: Sovrapposizione tra chunk
        use_hybrid: Se utilizzare il chunking ibrido
    """
    # Crea la directory di output se non esiste
    os.makedirs(output_dir, exist_ok=True)
    
    # Cerca tutti i file JSON nella directory di input
    json_files = glob(os.path.join(input_dir, "*.json"))
    
    if not json_files:
        logger.error(f"Nessun file JSON trovato in {input_dir}")
        return
    
    logger.info(f"Trovati {len(json_files)} file JSON in {input_dir}")
    
    # Processa ogni file
    total_chunks = 0
    for i, json_file in enumerate(json_files):
        logger.info(f"Elaborazione del file {i+1}/{len(json_files)}: {json_file}")
        
        try:
            # Carica il documento
            with open(json_file, 'r', encoding='utf-8') as f:
                doc_data = json.load(f)
            
            # Processa il documento
            chunks = process_document(doc_data, chunk_size, chunk_overlap, use_hybrid)
            
            if not chunks:
                logger.warning(f"Nessun chunk creato per {json_file}")
                continue
            
            # Salva i chunk in un file JSON
            base_name = os.path.splitext(os.path.basename(json_file))[0]
            output_file = os.path.join(output_dir, f"{base_name}_chunks.json")
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "source": json_file,
                    "chunk_count": len(chunks),
                    "chunk_size": chunk_size,
                    "chunk_overlap": chunk_overlap,
                    "chunking_method": "hybrid" if use_hybrid else "traditional",
                    "chunks": chunks
                }, f, ensure_ascii=False, indent=2)
            
            total_chunks += len(chunks)
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione di {json_file}: {e}")
    
    logger.info(f"Chunking completato. Creati {total_chunks} chunk totali.")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Suddividi i documenti in chunk.")
    parser.add_argument("--input_dir", type=str, required=True,
                        help="Directory di input contenente i file JSON dei documenti")
    parser.add_argument("--output_dir", type=str, required=True,
                        help="Directory di output per i chunk")
    parser.add_argument("--chunk_size", type=int, default=800,
                        help="Dimensione dei chunk (default: 800)")
    parser.add_argument("--chunk_overlap", type=int, default=200,
                        help="Sovrapposizione tra chunk (default: 200)")
    parser.add_argument("--hybrid", action="store_true",
                        help="Usa il chunking ibrido")
    
    args = parser.parse_args()
    
    start_time = time.time()
    process_directory(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        use_hybrid=args.hybrid
    )
    elapsed_time = time.time() - start_time
    
    logger.info(f"Processo completato in {elapsed_time:.2f} secondi.")

if __name__ == "__main__":
    main()






