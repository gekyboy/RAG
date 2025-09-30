#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il chunking ibrido di testo.
Combina chunking strutturale e semantico per ottenere chunk ottimali.
"""

import logging
from typing import List, Dict, Any, Optional, Union, Tuple
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger
from rag.ingest.chunking import TextChunk, chunk_text
from rag.ingest.semantic_chunking import semantic_chunking

logger = get_component_logger("ingest.hybrid_chunking")

def hybrid_chunking(
    text: str,
    metadata: Optional[Dict[str, Any]] = None,
    llm_model: str = "llama3:8b",
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    min_chunk_size: int = 100,
    max_chunk_size: int = 1200,
    semantic_threshold: float = 0.7
) -> List[Dict[str, Any]]:
    """
    Divide un testo in chunk utilizzando un approccio ibrido.
    Prima prova il chunking semantico, poi fallback al chunking strutturale.
    
    Args:
        text: Testo da dividere in chunk
        metadata: Metadati da associare ai chunk
        llm_model: Modello LLM da utilizzare per il chunking semantico
        chunk_size: Dimensione target dei chunk
        chunk_overlap: Sovrapposizione tra chunk consecutivi
        min_chunk_size: Dimensione minima dei chunk
        max_chunk_size: Dimensione massima dei chunk
        semantic_threshold: Soglia di confidenza per il chunking semantico
        
    Returns:
        List[Dict[str, Any]]: Lista di chunk
    """
    logger.info(f"Chunking ibrido: {len(text)} caratteri")
    
    # Prova prima il chunking semantico
    try:
        semantic_chunks = semantic_chunking(
            text=text,
            metadata=metadata,
            llm_model=llm_model,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size,
            threshold=semantic_threshold
        )
        
        # Se il chunking semantico ha avuto successo, restituisci i chunk
        if semantic_chunks and len(semantic_chunks) > 0:
            logger.info(f"Chunking semantico riuscito: {len(semantic_chunks)} chunk")
            return semantic_chunks
        
        logger.warning("Chunking semantico non ha prodotto risultati, fallback al chunking strutturale")
    except Exception as e:
        logger.warning(f"Errore nel chunking semantico: {e}, fallback al chunking strutturale")
    
    # Fallback al chunking strutturale
    structural_chunks = chunk_text(
        text=text,
        strategy="recursive",
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        min_chunk_size=min_chunk_size,
        max_chunk_size=max_chunk_size,
        metadata=metadata
    )
    
    # Converti i chunk strutturali nel formato richiesto
    result_chunks = []
    
    for i, chunk in enumerate(structural_chunks):
        result_chunks.append({
            "text": chunk.text,
            "metadata": {
                "chunk_id": f"chunk_{i}",
                **chunk.metadata
            }
        })
    
    logger.info(f"Chunking strutturale completato: {len(result_chunks)} chunk")
    return result_chunks


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Testo di esempio
    text = """
    # Introduzione
    
    Questo è un testo di esempio per il chunking. Il chunking è un processo importante per la preparazione dei dati per i modelli di linguaggio.
    
    ## Motivazione
    
    Il chunking è necessario perché i modelli di linguaggio hanno una finestra di contesto limitata. Dividendo il testo in chunk più piccoli, possiamo elaborare documenti più lunghi.
    
    ## Approcci
    
    Esistono diversi approcci al chunking:
    
    1. Chunking semplice: divide il testo in chunk di dimensione fissa.
    2. Chunking con sovrapposizione: divide il testo in chunk di dimensione fissa, ma con sovrapposizione tra chunk consecutivi.
    3. Chunking semantico: divide il testo in base al significato, cercando di mantenere insieme le informazioni correlate.
    4. Chunking ibrido: combina approcci strutturali e semantici.
    
    # Implementazione
    
    In questo modulo, implementiamo diverse strategie di chunking:
    
    - TextChunker: chunking di base con sovrapposizione
    - SentenceChunker: rispetta i confini delle frasi
    - ParagraphChunker: rispetta i confini dei paragrafi
    - RecursiveChunker: approccio ricorsivo per documenti strutturati
    
    ## Configurazione
    
    Ogni chunker può essere configurato con i seguenti parametri:
    
    - chunk_size: dimensione target dei chunk
    - chunk_overlap: sovrapposizione tra chunk consecutivi
    - min_chunk_size: dimensione minima dei chunk
    - max_chunk_size: dimensione massima dei chunk
    
    # Conclusioni
    
    Il chunking è un passo fondamentale nel processo di RAG (Retrieval-Augmented Generation). La scelta della strategia di chunking può influenzare significativamente la qualità dei risultati.
    """
    
    # Crea i chunk con approccio ibrido
    chunks = hybrid_chunking(text)
    
    print(f"Numero di chunk: {len(chunks)}")
    
    for i, chunk in enumerate(chunks):
        print(f"  Chunk {i+1}: {len(chunk['text'])} caratteri")
        print(f"    Titolo: {chunk.get('title', 'N/A')}")
        print(f"    Concetti chiave: {', '.join(chunk.get('key_concepts', []))}")
        print(f"    Inizio: {chunk['text'][:50]}...")
        print(f"    Fine: ...{chunk['text'][-50:]}")
