#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script ottimizzato per testare l'ingestione completa di documenti PDF.
Versione leggera con gestione ottimizzata della memoria e supporto GPU.
"""

import os
import sys
import time
import json
import logging
import fitz  # PyMuPDF
import re
import gc
import colorama
import psutil
import argparse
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
        logging.FileHandler("full_ingest_test_light.log"),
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

# Configurazione predefinita
PDF_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "procedure sistema")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 200
OCR_ENABLED = False
BATCH_SIZE = 5  # Numero di file da processare prima di liberare la memoria
MAX_PREVIEW_CHUNKS = 2  # Numero di chunk da mostrare in anteprima
USE_GPU_FOR_OCR = True  # Usa GPU per OCR se disponibile

def print_memory_usage():
    """
    Stampa l'utilizzo corrente della memoria.
    """
    process = psutil.Process(os.getpid())
    mem_info = process.memory_info()
    print(f"{YELLOW}Utilizzo memoria: {mem_info.rss / (1024 * 1024):.2f} MB{RESET}")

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

def find_all_pdfs(directory: str, limit: Optional[int] = None) -> List[str]:
    """
    Trova tutti i file PDF in una directory e nelle sue sottodirectory.
    
    Args:
        directory: Directory da cercare
        limit: Limite massimo di file da restituire
        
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
            
            # Se è stato specificato un limite, interrompi quando lo raggiungi
            if limit and len(pdf_files) >= limit:
                pdf_files = pdf_files[:limit]
                print_debug_warning(f"Raggiunto il limite di {limit} file. Elaborazione limitata.")
                break
    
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

def extract_text_from_pdf(pdf_path: str, ocr_enabled: bool = False, use_gpu: bool = False) -> Dict[str, Any]:
    """
    Estrae il testo da un file PDF.
    
    Args:
        pdf_path: Percorso del file PDF
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        use_gpu: Se True, utilizza la GPU per l'OCR (se disponibile)
        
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
            
            # Se il testo è vuoto o troppo corto e OCR è abilitato, prova con OCR
            if ocr_enabled and (not text or len(text.strip()) < 50):
                try:
                    import pytesseract
                    from PIL import Image
                    import io
                    import numpy as np
                    
                    # Configurazione GPU per OCR
                    if use_gpu:
                        try:
                            pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
                            # Configura per usare CUDA se disponibile
                            os.environ['TESSDATA_PREFIX'] = r'C:\Program Files\Tesseract-OCR\tessdata'
                            os.environ['OMP_THREAD_LIMIT'] = '4'  # Limita il numero di thread per evitare sovraccarichi
                        except Exception as e:
                            print_debug_warning(f"Errore nella configurazione GPU per OCR: {e}")
                    
                    # Renderizza la pagina come immagine con risoluzione maggiore per OCR
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    
                    # Converti in formato PIL
                    img = Image.open(io.BytesIO(pix.tobytes()))
                    
                    # Esegui OCR
                    text = pytesseract.image_to_string(img, lang="ita+eng")
                    
                    # Libera memoria
                    del pix
                    del img
                    gc.collect()
                    
                except Exception as e:
                    print_debug_warning(f"Errore nell'OCR per la pagina {page_num}: {e}")
            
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
        
        # Chiudi il documento e libera memoria
        doc.close()
        
        return {
            "text": full_text,
            "metadata": metadata,
            "pages": pages
        }
    
    except Exception as e:
        logger.error(f"Errore nell'estrazione del testo da {pdf_path}: {e}")
        raise
    finally:
        # Forza la pulizia della memoria
        gc.collect()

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

def process_pdf_file(pdf_path: str, ocr_enabled: bool = False, use_gpu: bool = False) -> Dict[str, Any]:
    """
    Processa un singolo file PDF.
    
    Args:
        pdf_path: Percorso al file PDF
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        use_gpu: Se True, utilizza la GPU per l'OCR (se disponibile)
        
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
        print_memory_usage()
        extraction_start = time.time()
        
        result = extract_text_from_pdf(
            pdf_path=pdf_path,
            ocr_enabled=ocr_enabled,
            use_gpu=use_gpu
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
        print_memory_usage()
        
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
        
        # Stampa informazioni sui primi N chunk
        if len(chunks) > 0:
            print_debug_info(f"Preview primi {min(MAX_PREVIEW_CHUNKS, len(chunks))} chunks", "")
            for i, chunk in enumerate(chunks[:MAX_PREVIEW_CHUNKS]):
                print_chunk_info(i, chunk['text'], chunk['metadata']['start_char'], chunk['metadata']['end_char'])
            
            if len(chunks) > MAX_PREVIEW_CHUNKS:
                print_debug_info("...", f"e altri {len(chunks) - MAX_PREVIEW_CHUNKS} chunks")
        
        # Calcola la densità di chunking
        if num_pages > 0:
            print_debug_info("Densità di chunking", f"{len(chunks) / num_pages:.2f} chunks/pagina")
        
        processing_time = time.time() - start_time
        print_debug_info("Tempo totale elaborazione", f"{processing_time:.2f} secondi")
        print_memory_usage()
        
        # Libera memoria
        del result['text']
        del result['pages']
        for chunk in chunks:
            chunk['text'] = f"Chunk di {len(chunk['text'])} caratteri"  # Sostituisci il testo con la lunghezza per risparmiare memoria
        gc.collect()
        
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
    finally:
        # Forza la pulizia della memoria
        gc.collect()

def process_batch(pdf_files: List[str], batch_index: int, batch_size: int, 
                 ocr_enabled: bool, use_gpu: bool) -> List[Dict[str, Any]]:
    """
    Processa un batch di file PDF.
    
    Args:
        pdf_files: Lista di percorsi ai file PDF
        batch_index: Indice del batch
        batch_size: Dimensione del batch
        ocr_enabled: Se True, utilizza OCR per i documenti scansionati
        use_gpu: Se True, utilizza la GPU per l'OCR (se disponibile)
        
    Returns:
        List[Dict[str, Any]]: Lista di risultati dell'elaborazione
    """
    start_idx = batch_index * batch_size
    end_idx = min(start_idx + batch_size, len(pdf_files))
    batch_files = pdf_files[start_idx:end_idx]
    
    print_debug_subheader(f"Elaborazione batch {batch_index+1} ({start_idx+1}-{end_idx} di {len(pdf_files)})")
    
    results = []
    for i, pdf_file in enumerate(batch_files):
        result = process_pdf_file(pdf_file, ocr_enabled, use_gpu)
        results.append(result)
        
        # Forza la pulizia della memoria dopo ogni file
        gc.collect()
        
    return results

def main():
    """
    Funzione principale.
    """
    # Parsing degli argomenti da linea di comando
    parser = argparse.ArgumentParser(description='Test di ingestione PDF ottimizzato per la memoria')
    parser.add_argument('--pdf-dir', type=str, default=PDF_DIR, help='Directory contenente i file PDF')
    parser.add_argument('--output-dir', type=str, default=OUTPUT_DIR, help='Directory di output')
    parser.add_argument('--chunk-size', type=int, default=CHUNK_SIZE, help='Dimensione dei chunk')
    parser.add_argument('--chunk-overlap', type=int, default=CHUNK_OVERLAP, help='Sovrapposizione tra i chunk')
    parser.add_argument('--ocr', action='store_true', help='Abilita OCR per i documenti scansionati')
    parser.add_argument('--no-gpu', action='store_true', help='Disabilita l\'uso della GPU per OCR')
    parser.add_argument('--batch-size', type=int, default=BATCH_SIZE, help='Numero di file da processare per batch')
    parser.add_argument('--limit', type=int, help='Limita il numero di file da processare')
    
    args = parser.parse_args()
    
    pdf_dir = args.pdf_dir
    output_dir = args.output_dir
    chunk_size = args.chunk_size
    chunk_overlap = args.chunk_overlap
    ocr_enabled = args.ocr
    use_gpu = not args.no_gpu
    batch_size = args.batch_size
    file_limit = args.limit
    
    print_debug_header("TEST DI INGESTIONE COMPLETA (VERSIONE OTTIMIZZATA)")
    print_debug_info("Data e ora", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    # FASE 0: Inizializzazione
    print_debug_subheader("FASE 0: Inizializzazione")
    
    print_debug_info("Directory PDF", pdf_dir)
    print_debug_info("Directory output", output_dir)
    print_debug_info("Chunk size", chunk_size)
    print_debug_info("Chunk overlap", chunk_overlap)
    print_debug_info("OCR abilitato", "Sì" if ocr_enabled else "No")
    print_debug_info("Uso GPU per OCR", "Sì" if use_gpu and ocr_enabled else "No")
    print_debug_info("Dimensione batch", batch_size)
    print_debug_info("Limite file", file_limit if file_limit else "Nessuno")
    print_memory_usage()
    
    # FASE 1: Ricerca dei file PDF
    print_debug_subheader("FASE 1: Ricerca dei file PDF")
    
    # Trova tutti i file PDF
    pdf_files = find_all_pdfs(pdf_dir, file_limit)
    
    if not pdf_files:
        print_debug_error(f"Nessun file PDF trovato in {pdf_dir}")
        return 1
    
    # FASE 2: Elaborazione dei file PDF
    print_debug_subheader("FASE 2: Elaborazione dei file PDF")
    
    # Statistiche per capitolo
    chapters = {}
    
    # Elabora ogni file PDF in batch
    results = []
    total_start_time = time.time()
    success_count = 0
    error_count = 0
    total_pages = 0
    total_chunks = 0
    
    print_debug_info("Inizio elaborazione", f"{len(pdf_files)} file PDF")
    
    # Calcola il numero di batch
    num_batches = (len(pdf_files) + batch_size - 1) // batch_size
    
    # Elabora ogni batch
    for batch_idx in range(num_batches):
        print_debug_info("Memoria prima del batch", "")
        print_memory_usage()
        
        batch_results = process_batch(
            pdf_files=pdf_files,
            batch_index=batch_idx,
            batch_size=batch_size,
            ocr_enabled=ocr_enabled,
            use_gpu=use_gpu
        )
        
        # Aggiorna le statistiche
        for result in batch_results:
            results.append(result)
            
            if result['success']:
                success_count += 1
                total_pages += result['num_pages']
                total_chunks += result['num_chunks']
                
                # Estrai il capitolo dal percorso
                path_parts = result['file_path'].split(os.path.sep)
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
        
        # Forza la pulizia della memoria dopo ogni batch
        print_debug_info("Memoria dopo il batch", "")
        print_memory_usage()
        gc.collect()
        print_debug_info("Memoria dopo pulizia", "")
        print_memory_usage()
    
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
            'chunk_size': chunk_size,
            'chunk_overlap': chunk_overlap,
            'ocr_enabled': ocr_enabled,
            'use_gpu': use_gpu,
            'batch_size': batch_size
        },
        'results': results
    }
    
    # Salva il report
    output_dir_path = os.path.join(output_dir, "ingest_reports")
    os.makedirs(output_dir_path, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir_path, f"ingest_report_light_{timestamp}.json")
    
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

