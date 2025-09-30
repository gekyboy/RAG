#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per l'ingestione semplificata dei file PDF nella cartella 'procedure sistema'.
"""

import os
import sys
import time
import logging
import argparse
import json
from glob import glob

# Configurazione logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ingest_procedura_sistema")

# Prova a importare PyMuPDF
try:
    import fitz
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    logger.warning("PyMuPDF (fitz) non disponibile. La funzionalità di estrazione testo sarà disabilitata.")
    logger.warning("Per abilitarla, installare PyMuPDF: pip install pymupdf")

def find_pdf_files(directory):
    """Trova tutti i file PDF in una directory e le sue sottodirectory."""
    pattern = os.path.join(directory, "**", "*.pdf")
    pdf_files = glob(pattern, recursive=True)
    logger.info(f"Trovati {len(pdf_files)} file PDF in {directory}")
    return pdf_files

def extract_text_from_pdf(pdf_path):
    """Estrae il testo e i metadati da un file PDF."""
    if not HAS_PYMUPDF:
        return {"error": "PyMuPDF non disponibile"}
    
    try:
        # Verifica che il file esista
        if not os.path.exists(pdf_path):
            return {"error": f"File non trovato: {pdf_path}"}
        
        # Apri il documento PDF
        doc = fitz.open(pdf_path)
        
        # Estrai i metadati
        metadata = {
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
            "subject": doc.metadata.get("subject", ""),
            "keywords": doc.metadata.get("keywords", ""),
            "page_count": len(doc),
            "file_size": os.path.getsize(pdf_path),
            "filename": os.path.basename(pdf_path)
        }
        
        # Estrai il codice del documento dal nome del file
        filename = os.path.basename(pdf_path)
        import re
        doc_code_match = re.search(r'(IL|PS|MR|WO)-(\d+)[_-](\d+)', filename)
        if doc_code_match:
            doc_type = doc_code_match.group(1)
            chapter = doc_code_match.group(2)
            doc_number = doc_code_match.group(3)
            
            metadata["doc_type"] = doc_type
            metadata["chapter"] = chapter
            metadata["doc_number"] = doc_number
            metadata["doc_code"] = f"{doc_type}-{chapter}_{doc_number}"
        
        # Cerca la revisione
        rev_match = re.search(r'Rev\.?(\d+)', filename, re.IGNORECASE)
        if rev_match:
            metadata["revision"] = rev_match.group(1)
        
        # Estrai il testo da ogni pagina
        pages = []
        text_content = ""
        
        for page_num, page in enumerate(doc):
            page_text = page.get_text()
            text_content += page_text + "\n\n"
            pages.append({
                "page_num": page_num,
                "text": page_text,
                "width": page.rect.width,
                "height": page.rect.height
            })
        
        return {
            "text": text_content,
            "metadata": metadata,
            "pages": pages
        }
    
    except Exception as e:
        logger.error(f"Errore nell'estrazione del testo da {pdf_path}: {e}")
        return {"error": str(e), "file": pdf_path}

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Elabora i file PDF nella cartella 'procedure sistema'.")
    parser.add_argument("--output_dir", type=str, default="data",
                        help="Directory di output per i dati elaborati (default: data)")
    parser.add_argument("--extract_text", action="store_true",
                        help="Estrai il testo dai PDF")
    parser.add_argument("--limit", type=int, default=None,
                        help="Limite di file da elaborare (default: nessun limite)")
    
    args = parser.parse_args()
    
    # Crea la directory di output
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Directory dei PDF
    pdf_dir = "procedure sistema"
    
    # 1. Trova i file PDF
    pdf_files = find_pdf_files(pdf_dir)
    
    # Limita il numero di file se specificato
    if args.limit:
        pdf_files = pdf_files[:args.limit]
        logger.info(f"Limitato a {len(pdf_files)} file")
    
    # Salva la lista dei file PDF trovati
    output_file = os.path.join(args.output_dir, "pdf_files.txt")
    with open(output_file, "w", encoding="utf-8") as f:
        for pdf_file in pdf_files:
            f.write(f"{pdf_file}\n")
    
    logger.info(f"Lista dei file PDF salvata in {output_file}")
    
    # Estrai informazioni dai nomi dei file
    doc_types = {}
    for pdf_file in pdf_files:
        filename = os.path.basename(pdf_file)
        if "PS-" in filename:
            doc_type = "PS"
        elif "IL-" in filename:
            doc_type = "IL"
        elif "MR-" in filename:
            doc_type = "MR"
        elif "WO_" in filename or "-WO_" in filename:
            doc_type = "WO"
        else:
            doc_type = "Altro"
        
        doc_types[doc_type] = doc_types.get(doc_type, 0) + 1
    
    logger.info(f"Statistiche dei tipi di documento:")
    for doc_type, count in doc_types.items():
        logger.info(f"  {doc_type}: {count} file")
    
    # Estrai il testo dai PDF se richiesto
    if args.extract_text:
        if not HAS_PYMUPDF:
            logger.error("PyMuPDF non disponibile. Impossibile estrarre il testo.")
            return
        
        logger.info("Estrazione del testo dai PDF...")
        pdf_texts_dir = os.path.join(args.output_dir, "pdf_texts")
        os.makedirs(pdf_texts_dir, exist_ok=True)
        
        for i, pdf_file in enumerate(pdf_files):
            logger.info(f"Elaborazione del PDF {i+1}/{len(pdf_files)}: {pdf_file}")
            try:
                result = extract_text_from_pdf(pdf_file)
                
                if "error" in result:
                    logger.error(f"Errore nell'estrazione del testo da {pdf_file}: {result['error']}")
                    continue
                
                # Crea un nome di file basato sul codice documento o sul nome del file
                if "doc_code" in result["metadata"]:
                    doc_code = result["metadata"]["doc_code"]
                    if "revision" in result["metadata"]:
                        doc_code += f"_Rev{result['metadata']['revision']}"
                    output_json = os.path.join(pdf_texts_dir, f"{doc_code}.json")
                else:
                    base_name = os.path.splitext(os.path.basename(pdf_file))[0]
                    output_json = os.path.join(pdf_texts_dir, f"{base_name}.json")
                
                # Salva il risultato come JSON
                with open(output_json, "w", encoding="utf-8") as f:
                    json.dump(result, f, ensure_ascii=False, indent=2)
                
            except Exception as e:
                logger.error(f"Errore nell'elaborazione di {pdf_file}: {e}")
        
        logger.info(f"Testo estratto da {len(pdf_files)} file PDF e salvato in {pdf_texts_dir}")
    
    logger.info("Processo completato con successo!")

if __name__ == "__main__":
    main()
