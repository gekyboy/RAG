#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per la costruzione del grafo di conoscenza dai file PDF.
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
logger = logging.getLogger("build_knowledge_graph")

# Aggiungi la directory principale al path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.insert(0, parent_dir)

# Prova a importare i moduli necessari
try:
    # Prima prova con i moduli direttamente
    from enrichment.knowledge_graph import build_document_graph, print_document_info
except ImportError:
    try:
        # Prova con il namespace rag
        from rag.enrichment.knowledge_graph import build_document_graph, print_document_info
    except ImportError:
        logger.error("Impossibile importare i moduli di knowledge graph.")
        # Qui potremmo implementare una versione di fallback, ma sarebbe troppo complessa

def find_pdf_files(directory: str) -> List[str]:
    """
    Trova tutti i file PDF in una directory e le sue sottodirectory.
    
    Args:
        directory: Directory da cercare
        
    Returns:
        List[str]: Lista di percorsi di file PDF
    """
    pattern = os.path.join(directory, "**", "*.pdf")
    pdf_files = glob(pattern, recursive=True)
    logger.info(f"Trovati {len(pdf_files)} file PDF in {directory}")
    return pdf_files

def build_graph(corpus_dir: str, output_file: str) -> None:
    """
    Costruisce il grafo di conoscenza dai file PDF.
    
    Args:
        corpus_dir: Directory contenente i file PDF
        output_file: Percorso del file di output
    """
    # Trova tutti i file PDF
    pdf_files = find_pdf_files(corpus_dir)
    
    if not pdf_files:
        logger.error(f"Nessun file PDF trovato in {corpus_dir}")
        return
    
    logger.info(f"Costruzione del grafo di conoscenza da {len(pdf_files)} file PDF...")
    
    try:
        # Crea la directory di output se non esiste
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        
        # Costruisci il grafo
        graph = build_document_graph(pdf_files, output_file)
        
        logger.info(f"Grafo di conoscenza costruito: {len(graph.graph.nodes)} nodi, {len(graph.graph.edges)} relazioni")
        
        # Mostra le informazioni sui documenti
        try:
            print_document_info(graph)
        except Exception as e:
            logger.warning(f"Impossibile visualizzare le informazioni sui documenti: {e}")
        
    except Exception as e:
        logger.error(f"Errore nella costruzione del grafo di conoscenza: {e}")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Costruisci il grafo di conoscenza dai file PDF.")
    parser.add_argument("--corpus_dir", type=str, required=True,
                        help="Directory contenente i file PDF")
    parser.add_argument("--output", type=str, required=True,
                        help="Percorso del file di output per il grafo")
    
    args = parser.parse_args()
    
    start_time = time.time()
    build_graph(
        corpus_dir=args.corpus_dir,
        output_file=args.output
    )
    elapsed_time = time.time() - start_time
    
    logger.info(f"Processo completato in {elapsed_time:.2f} secondi.")

if __name__ == "__main__":
    main()






