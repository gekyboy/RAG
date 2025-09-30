#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script semplificato per testare l'ingestione di documenti PDF.
Non dipende dai moduli interni di rag, ma usa direttamente PyMuPDF.
"""

import os
import sys
import time
import json
import logging
import fitz  # PyMuPDF
from datetime import datetime
from typing import List, Dict, Any, Optional

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("simple_ingest_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configurazione
PDF_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "procedure sistema")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 200

def find_all_pdfs(directory: str) -> List[str]:
    """
    Trova tutti i file PDF in una directory e nelle sue sottodirectory.
    
    Args:
        directory: Directory da cercare
        
    Returns:
        List[str]: Lista di percorsi ai file PDF
    """
    pdf_files = []
    
    for root, _, files in os.walk(directory):
        for file in files:
            if file.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(root, file))
    
    return pdf_files

def extract_text_from_pdf(pdf_path: str) -> Dict[str, Any]:
    """
    Estrae il testo da un file PDF.
    
    Args:
        pdf_path: Percorso del file PDF
        
    Returns:
        Dict[str, Any]: Dizionario con il testo estratto e i metadati
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"File non trovato: {pdf_path}")
    
    try:
        # Apri il documento PDF
        doc = fitz.open(pdf_path)
        
        # Estrai i metadati
        metadata = {
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
            "subject": doc.metadata.get("subject", ""),
            "keywords": doc.metadata.get("keywords", ""),
            "creator": doc.metadata.get("creator", ""),
            "producer": doc.metadata.get("producer", ""),
            "creationDate": doc.metadata.get("creationDate", ""),
            "modDate": doc.metadata.get("modDate", ""),
            "page_count": len(doc),
            "file_size": os.path.getsize(pdf_path),
            "filename": os.path.basename(pdf_path),
            "extension": os.path.splitext(pdf_path)[1].lower()
        }
        
        # Estrai il testo da ogni pagina
        pages = []
        full_text = ""
        
        for page_num, page in enumerate(doc):
            text = page.get_text()
            full_text += text + "\n\n"
            pages.append({
                "page_num": page_num,
                "text": text,
                "metadata": {
                    "page_num": page_num,
                    "width": page.rect.width,
                    "height": page.rect.height,
                    "rotation": page.rotation
                }
            })
        
        return {
            "text": full_text,
            "metadata": metadata,
            "pages": pages
        }
    
    except Exception as e:
        logger.error(f"Errore nell'estrazione del testo da {pdf_path}: {e}")
        raise

def split_text_into_chunks(text: str, chunk_size: int = 800, chunk_overlap: int = 200) -> List[Dict[str, Any]]:
    """
    Divide il testo in chunk di dimensione specificata.
    
    Args:
        text: Testo da dividere
        chunk_size: Dimensione dei chunk
        chunk_overlap: Sovrapposizione tra i chunk
        
    Returns:
        List[Dict[str, Any]]: Lista di chunk
    """
    if not text:
        return []
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = min(start + chunk_size, len(text))
        
        # Se non siamo alla fine del testo, cerca la fine dell'ultima frase completa
        if end < len(text):
            # Cerca l'ultimo punto, punto esclamativo o punto interrogativo seguito da uno spazio
            for punct in [". ", "! ", "? ", ".\n", "!\n", "?\n"]:
                last_punct = text[start:end].rfind(punct)
                if last_punct != -1:
                    end = start + last_punct + len(punct)
                    break
        
        chunk_text = text[start:end].strip()
        
        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "start_char": start,
                    "end_char": end
                }
            })
        
        # Avanza tenendo conto della sovrapposizione
        start = end - chunk_overlap if end < len(text) else len(text)
    
    return chunks

def process_pdf_file(pdf_path: str) -> Dict[str, Any]:
    """
    Processa un singolo file PDF.
    
    Args:
        pdf_path: Percorso al file PDF
        
    Returns:
        Dict[str, Any]: Risultato dell'elaborazione
    """
    start_time = time.time()
    
    try:
        # Estrai il testo dal PDF
        logger.info(f"Elaborazione di {pdf_path}")
        result = extract_text_from_pdf(pdf_path)
        
        # Calcola le statistiche
        num_pages = len(result['pages'])
        total_text_length = len(result['text'])
        
        # Dividi il testo in chunk
        chunks = split_text_into_chunks(
            text=result['text'],
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP
        )
        
        processing_time = time.time() - start_time
        
        return {
            'file_path': pdf_path,
            'file_name': os.path.basename(pdf_path),
            'num_pages': num_pages,
            'text_length': total_text_length,
            'num_chunks': len(chunks),
            'processing_time': processing_time,
            'metadata': result['metadata'],
            'success': True
        }
    
    except Exception as e:
        logger.error(f"Errore nell'elaborazione di {pdf_path}: {e}")
        processing_time = time.time() - start_time
        
        return {
            'file_path': pdf_path,
            'file_name': os.path.basename(pdf_path),
            'error': str(e),
            'processing_time': processing_time,
            'success': False
        }

def main():
    """
    Funzione principale.
    """
    # Trova tutti i file PDF
    pdf_files = find_all_pdfs(PDF_DIR)
    logger.info(f"Trovati {len(pdf_files)} file PDF in {PDF_DIR}")
    
    # Statistiche per capitolo
    chapters = {}
    
    # Elabora ogni file PDF
    results = []
    total_start_time = time.time()
    success_count = 0
    error_count = 0
    total_pages = 0
    total_chunks = 0
    
    for pdf_file in pdf_files:
        result = process_pdf_file(pdf_file)
        results.append(result)
        
        # Aggiorna le statistiche
        if result['success']:
            success_count += 1
            total_pages += result['num_pages']
            total_chunks += result['num_chunks']
            
            # Estrai il capitolo dal percorso
            path_parts = pdf_file.split(os.path.sep)
            for part in path_parts:
                if part.startswith("Cap"):
                    chapter = part
                    if chapter not in chapters:
                        chapters[chapter] = {
                            'count': 0,
                            'pages': 0,
                            'chunks': 0
                        }
                    chapters[chapter]['count'] += 1
                    chapters[chapter]['pages'] += result['num_pages']
                    chapters[chapter]['chunks'] += result['num_chunks']
                    break
        else:
            error_count += 1
    
    total_time = time.time() - total_start_time
    
    # Prepara il report
    report = {
        'timestamp': datetime.now().isoformat(),
        'summary': {
            'total_files': len(pdf_files),
            'success_count': success_count,
            'error_count': error_count,
            'total_pages': total_pages,
            'total_chunks': total_chunks,
            'total_time': total_time,
            'avg_time_per_file': total_time / len(pdf_files) if pdf_files else 0,
            'avg_chunks_per_page': total_chunks / total_pages if total_pages else 0
        },
        'chapters': chapters,
        'config': {
            'chunk_size': CHUNK_SIZE,
            'chunk_overlap': CHUNK_OVERLAP
        },
        'results': results
    }
    
    # Salva il report
    output_dir = os.path.join(OUTPUT_DIR, "ingest_reports")
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir, f"simple_ingest_report_{timestamp}.json")
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    # Stampa il riepilogo
    logger.info("-" * 50)
    logger.info("RIEPILOGO INGESTIONE")
    logger.info("-" * 50)
    logger.info(f"Totale file elaborati: {len(pdf_files)}")
    logger.info(f"File elaborati con successo: {success_count}")
    logger.info(f"File con errori: {error_count}")
    logger.info(f"Totale pagine: {total_pages}")
    logger.info(f"Totale chunks: {total_chunks}")
    logger.info(f"Tempo totale di elaborazione: {total_time:.2f} secondi")
    logger.info(f"Tempo medio per file: {(total_time / len(pdf_files) if pdf_files else 0):.2f} secondi")
    logger.info(f"Media chunks per pagina: {(total_chunks / total_pages if total_pages else 0):.2f}")
    logger.info("-" * 50)
    logger.info("STATISTICHE PER CAPITOLO")
    
    for chapter, stats in sorted(chapters.items()):
        logger.info(f"{chapter}: {stats['count']} file, {stats['pages']} pagine, {stats['chunks']} chunks")
    
    logger.info("-" * 50)
    logger.info(f"Report salvato in: {report_path}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

