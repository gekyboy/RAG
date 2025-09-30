#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per testare l'ingestione completa di tutti i documenti nella cartella 'procedure sistema'.
Utilizza il nuovo sistema di configurazione globale.
"""

import os
import sys
import time
import json
import logging
import colorama
from datetime import datetime
from typing import List, Dict, Any, Optional
from tqdm import tqdm

# Inizializza colorama per output colorato su Windows
colorama.init()

# Aggiungi la directory del progetto al path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

# Importa la configurazione globale e i moduli necessari
sys.path.append(parent_dir)
from global_config import get_global_config
from core.config import load_config
from ingest.pdf_processor import extract_text_from_pdf, process_pdf_directory
from ingest.chunking import split_text_into_chunks

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("full_ingest_test.log"),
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

def process_pdf_file(pdf_path: str, config: Any) -> Dict[str, Any]:
    """
    Processa un singolo file PDF.
    
    Args:
        pdf_path: Percorso al file PDF
        config: Configurazione
        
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
            ocr_enabled=config.ingest.pdf_ocr_enabled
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
        print_debug_info("Configurazione chunking", f"size={config.ingest.chunk_size}, overlap={config.ingest.chunk_overlap}")
        
        chunking_start = time.time()
        chunks = split_text_into_chunks(
            text=result['text'],
            chunk_size=config.ingest.chunk_size,
            chunk_overlap=config.ingest.chunk_overlap,
            min_chunk_size=config.ingest.min_chunk_size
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
    
    # Ottieni la configurazione globale
    global_config = get_global_config()
    print_debug_info("Directory base", global_config.base_dir)
    print_debug_info("Directory PDF", global_config.pdf_dir)
    
    # Carica la configurazione
    try:
        config_path = global_config.get_config_path("high")
        print_debug_info("Caricamento configurazione", config_path)
        config = load_config(config_path)
        print_debug_info("Profilo configurazione", config.profile)
        print_debug_info("Chunk size", config.ingest.chunk_size)
        print_debug_info("Chunk overlap", config.ingest.chunk_overlap)
        print_debug_info("OCR abilitato", "Sì" if config.ingest.pdf_ocr_enabled else "No")
    except Exception as e:
        print_debug_error(f"Errore nel caricamento della configurazione: {str(e)}")
        return 1
    
    # FASE 1: Ricerca dei file PDF
    print_debug_subheader("FASE 1: Ricerca dei file PDF")
    
    # Trova tutti i file PDF
    pdf_dir = global_config.pdf_dir
    pdf_files = find_all_pdfs(pdf_dir)
    
    if not pdf_files:
        print_debug_error(f"Nessun file PDF trovato in {pdf_dir}")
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
        
        result = process_pdf_file(pdf_file, config)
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
            'chunk_size': config.ingest.chunk_size,
            'chunk_overlap': config.ingest.chunk_overlap,
            'ocr_enabled': config.ingest.pdf_ocr_enabled
        },
        'results': results
    }
    
    # Salva il report
    output_dir = os.path.join(global_config.output_dir, "ingest_reports")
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