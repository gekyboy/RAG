#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per testare l'ingestione completa di tutti i documenti nella cartella 'procedure sistema'.
Versione diretta senza dipendenze dai moduli interni.
"""

import os
import sys
import time
import json
import logging
import fitz  # PyMuPDF
import re
import colorama
from datetime import datetime
from typing import List, Dict, Any, Optional
from tqdm import tqdm

# Inizializza colorama per output colorato su Windows
colorama.init()

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("full_ingest_test_direct.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Colori per l'output
GREEN = colorama.Fore.GREEN
YELLOW = colorama.Fore.YELLOW
RED = colorama.Fore.RED
BLUE = colorama.Fore.BLUE
CYAN = colorama.Fore.CYAN
MAGENTA = colorama.Fore.MAGENTA
RESET = colorama.Style.RESET_ALL

# Configurazione
PDF_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "procedure sistema")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 200
OCR_ENABLED = False

def print_debug_header(message: str) -> None:
    """
    Stampa un'intestazione di debug.
    
    Args:
        message: Messaggio da stampare
    """
    print(f"\n{BLUE}{'=' * 80}{RESET}")
    print(f"{BLUE}== {message}{RESET}")
    print(f"{BLUE}{'=' * 80}{RESET}")

def print_debug_subheader(message: str) -> None:
    """
    Stampa una sotto-intestazione di debug.
    
    Args:
        message: Messaggio da stampare
    """
    print(f"\n{CYAN}{'-' * 60}{RESET}")
    print(f"{CYAN}-- {message}{RESET}")
    print(f"{CYAN}{'-' * 60}{RESET}")

def print_debug_info(label: str, value: Any) -> None:
    """
    Stampa un'informazione di debug.
    
    Args:
        label: Etichetta dell'informazione
        value: Valore dell'informazione
    """
    print(f"{GREEN}{label}:{RESET} {value}")

def print_debug_warning(message: str) -> None:
    """
    Stampa un avviso di debug.
    
    Args:
        message: Messaggio da stampare
    """
    print(f"{YELLOW}AVVISO: {message}{RESET}")

def print_debug_error(message: str) -> None:
    """
    Stampa un errore di debug.
    
    Args:
        message: Messaggio da stampare
    """
    print(f"{RED}ERRORE: {message}{RESET}")

def print_debug_progress(current: int, total: int, message: str) -> None:
    """
    Stampa un progresso di debug.
    
    Args:
        current: Valore corrente
        total: Valore totale
        message: Messaggio da stampare
    """
    percentage = (current / total) * 100 if total > 0 else 0
    print(f"{MAGENTA}[{current}/{total} - {percentage:.1f}%] {message}{RESET}")

def print_chunk_info(chunk_index: int, chunk_text: str, start_char: int, end_char: int) -> None:
    """
    Stampa informazioni su un chunk.
    
    Args:
        chunk_index: Indice del chunk
        chunk_text: Testo del chunk
        start_char: Carattere di inizio
        end_char: Carattere di fine
    """
    print(f"\n{CYAN}Chunk #{chunk_index+1} [{start_char}:{end_char}] - {len(chunk_text)} caratteri{RESET}")
    # Stampa solo i primi 100 caratteri del chunk
    preview = chunk_text[:100] + "..." if len(chunk_text) > 100 else chunk_text
    print(f"{preview}")

def find_all_pdfs(directory: str) -> List[str]:
    """
    Trova tutti i file PDF in una directory e nelle sue sottodirectory.
    
    Args:
        directory: Directory da cercare
        
    Returns:
        List[str]: Lista di percorsi ai file PDF
    """
    print_debug_subheader(f"Ricerca file PDF in {directory}")
    
    pdf_files = []
    
    for root, dirs, files in os.walk(directory):
        pdf_in_dir = [os.path.join(root, file) for file in files if file.lower().endswith('.pdf')]
        if pdf_in_dir:
            print_debug_info(f"Trovati {len(pdf_in_dir)} PDF in", os.path.relpath(root, directory))
            pdf_files.extend(pdf_in_dir)
    
    print_debug_info("Totale file PDF trovati", len(pdf_files))
    return pdf_files

def extract_metadata(doc: fitz.Document) -> Dict[str, Any]:
    """
    Estrae i metadati da un documento PDF.
    
    Args:
        doc: Documento PDF
        
    Returns:
        Dict[str, Any]: Metadati del documento
    """
    metadata = {}
    
    # Metadati standard
    for key in ["title", "author", "subject", "keywords", "creator", "producer", "creationDate", "modDate"]:
        value = doc.metadata.get(key)
        if value:
            metadata[key] = value
    
    # Informazioni sul documento
    metadata["page_count"] = len(doc)
    metadata["file_size"] = os.path.getsize(doc.name) if doc.name else 0
    
    # Estrai il nome del file
    if doc.name:
        metadata["filename"] = os.path.basename(doc.name)
        metadata["extension"] = os.path.splitext(doc.name)[1].lower()
    
    # Estrai il codice del documento dal nome del file
    if doc.name:
        filename = os.path.basename(doc.name)
        # Pattern per codici come IL-08_21, PS-06_01, ecc.
        doc_code_match = re.search(r'(IL|PS|MR|WO)-(\d+)[_-](\d+)', filename)
        if doc_code_match:
            doc_type = doc_code_match.group(1)
            chapter = doc_code_match.group(2)
            doc_number = doc_code_match.group(3)
            
            metadata["doc_type"] = doc_type
            metadata["chapter"] = chapter
            metadata["doc_number"] = doc_number
            metadata["doc_code"] = f"{doc_type}-{chapter}_{doc_number}"
        
        # Cerca la revisione (es. Rev01, Rev.02, ecc.)
        rev_match = re.search(r'Rev\.?(\d+)', filename, re.IGNORECASE)
        if rev_match:
            metadata["revision"] = rev_match.group(1)
    
    return metadata

def extract_text_from_pdf(pdf_path: str, ocr_enabled: bool = False) -> Dict[str, Any]:
    """
    Estrae il testo da un file PDF.
    
    Args:
        pdf_path: Percorso del file PDF
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        
    Returns:
        Dict[str, Any]: Dizionario con il testo estratto e i metadati
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"File non trovato: {pdf_path}")
    
    try:
        # Apri il documento PDF
        doc = fitz.open(pdf_path)
        
        # Estrai i metadati
        metadata = extract_metadata(doc)
        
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

def split_text_into_chunks(text: str, chunk_size: int = 800, chunk_overlap: int = 200, min_chunk_size: int = 100) -> List[Dict[str, Any]]:
    """
    Divide il testo in chunk di dimensione specificata.
    
    Args:
        text: Testo da dividere
        chunk_size: Dimensione dei chunk
        chunk_overlap: Sovrapposizione tra i chunk
        min_chunk_size: Dimensione minima dei chunk
        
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
        
        if chunk_text and len(chunk_text) >= min_chunk_size:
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
    file_name = os.path.basename(pdf_path)
    print_debug_subheader(f"Elaborazione di {file_name}")
    print_debug_info("Percorso completo", pdf_path)
    
    start_time = time.time()
    extraction_time = 0
    chunking_time = 0
    
    try:
        # FASE 1: Estrazione del testo
        print_debug_info("FASE", "1/2 - Estrazione testo")
        extraction_start = time.time()
        
        result = extract_text_from_pdf(
            pdf_path=pdf_path,
            ocr_enabled=OCR_ENABLED
        )
        
        extraction_time = time.time() - extraction_start
        print_debug_info("Tempo estrazione", f"{extraction_time:.2f} secondi")
        
        # Calcola le statistiche dell'estrazione
        num_pages = len(result['pages'])
        total_text_length = len(result['text'])
        print_debug_info("Numero pagine", num_pages)
        print_debug_info("Lunghezza testo", f"{total_text_length} caratteri")
        
        # Stampa i metadati estratti
        print_debug_info("Metadati", "")
        for key, value in result['metadata'].items():
            if key in ['title', 'author', 'subject', 'keywords', 'doc_type', 'chapter', 'doc_code', 'revision']:
                if value:
                    print(f"  - {key}: {value}")
        
        # FASE 2: Chunking del testo
        print_debug_info("FASE", "2/2 - Chunking del testo")
        print_debug_info("Configurazione chunking", f"size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP}")
        
        chunking_start = time.time()
        chunks = split_text_into_chunks(
            text=result['text'],
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            min_chunk_size=100
        )
        chunking_time = time.time() - chunking_start
        
        print_debug_info("Tempo chunking", f"{chunking_time:.2f} secondi")
        print_debug_info("Numero chunks", len(chunks))
        
        # Stampa informazioni sui primi 3 chunk
        if len(chunks) > 0:
            print_debug_info("Preview primi 3 chunks", "")
            for i, chunk in enumerate(chunks[:3]):
                print_chunk_info(i, chunk['text'], chunk['metadata']['start_char'], chunk['metadata']['end_char'])
            
            if len(chunks) > 3:
                print_debug_info("...", f"e altri {len(chunks) - 3} chunks")
        
        # Calcola la densità di chunking
        if num_pages > 0:
            print_debug_info("Densità di chunking", f"{len(chunks) / num_pages:.2f} chunks/pagina")
        
        processing_time = time.time() - start_time
        print_debug_info("Tempo totale elaborazione", f"{processing_time:.2f} secondi")
        
        return {
            'file_path': pdf_path,
            'file_name': file_name,
            'num_pages': num_pages,
            'text_length': total_text_length,
            'num_chunks': len(chunks),
            'extraction_time': extraction_time,
            'chunking_time': chunking_time,
            'processing_time': processing_time,
            'metadata': result['metadata'],
            'success': True
        }
    
    except Exception as e:
        print_debug_error(f"Errore nell'elaborazione di {file_name}: {str(e)}")
        processing_time = time.time() - start_time
        
        return {
            'file_path': pdf_path,
            'file_name': file_name,
            'error': str(e),
            'extraction_time': extraction_time,
            'chunking_time': chunking_time,
            'processing_time': processing_time,
            'success': False
        }

def main():
    """
    Funzione principale.
    """
    print_debug_header("TEST DI INGESTIONE COMPLETA")
    print_debug_info("Data e ora", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    # FASE 0: Inizializzazione
    print_debug_subheader("FASE 0: Inizializzazione")
    
    print_debug_info("Directory PDF", PDF_DIR)
    print_debug_info("Directory output", OUTPUT_DIR)
    print_debug_info("Chunk size", CHUNK_SIZE)
    print_debug_info("Chunk overlap", CHUNK_OVERLAP)
    print_debug_info("OCR abilitato", "Sì" if OCR_ENABLED else "No")
    
    # FASE 1: Ricerca dei file PDF
    print_debug_subheader("FASE 1: Ricerca dei file PDF")
    
    # Trova tutti i file PDF
    pdf_files = find_all_pdfs(PDF_DIR)
    
    if not pdf_files:
        print_debug_error(f"Nessun file PDF trovato in {PDF_DIR}")
        return 1
    
    # FASE 2: Elaborazione dei file PDF
    print_debug_subheader("FASE 2: Elaborazione dei file PDF")
    
    # Statistiche per capitolo
    chapters = {}
    
    # Elabora ogni file PDF
    results = []
    total_start_time = time.time()
    success_count = 0
    error_count = 0
    total_pages = 0
    total_chunks = 0
    
    print_debug_info("Inizio elaborazione", f"{len(pdf_files)} file PDF")
    
    # Utilizza tqdm per mostrare una barra di progresso
    for i, pdf_file in enumerate(tqdm(pdf_files, desc="Elaborazione PDF", unit="file")):
        print_debug_progress(i+1, len(pdf_files), f"Elaborazione {os.path.basename(pdf_file)}")
        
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
    
    # FASE 3: Generazione del report
    print_debug_subheader("FASE 3: Generazione del report")
    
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
            'chunk_overlap': CHUNK_OVERLAP,
            'ocr_enabled': OCR_ENABLED
        },
        'results': results
    }
    
    # Salva il report
    output_dir = os.path.join(OUTPUT_DIR, "ingest_reports")
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir, f"ingest_report_{timestamp}.json")
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print_debug_info("Report salvato in", report_path)
    
    # FASE 4: Riepilogo
    print_debug_header("RIEPILOGO INGESTIONE")
    
    print_debug_info("Totale file elaborati", len(pdf_files))
    print_debug_info("File elaborati con successo", f"{success_count} ({success_count/len(pdf_files)*100:.1f}%)")
    print_debug_info("File con errori", f"{error_count} ({error_count/len(pdf_files)*100:.1f}%)")
    print_debug_info("Totale pagine", total_pages)
    print_debug_info("Totale chunks", total_chunks)
    print_debug_info("Tempo totale di elaborazione", f"{total_time:.2f} secondi")
    print_debug_info("Tempo medio per file", f"{(total_time / len(pdf_files) if pdf_files else 0):.2f} secondi")
    print_debug_info("Media chunks per pagina", f"{(total_chunks / total_pages if total_pages else 0):.2f}")
    
    # Stampa le statistiche per capitolo
    print_debug_subheader("STATISTICHE PER CAPITOLO")
    
    for chapter, stats in sorted(chapters.items()):
        print_debug_info(chapter, f"{stats['count']} file, {stats['pages']} pagine, {stats['chunks']} chunks")
        if stats['pages'] > 0:
            print(f"  - Densità: {stats['chunks'] / stats['pages']:.2f} chunks/pagina")
    
    # Stampa gli errori
    if error_count > 0:
        print_debug_subheader("FILE CON ERRORI")
        
        for result in results:
            if not result['success']:
                print_debug_error(f"{result['file_name']}: {result['error']}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

