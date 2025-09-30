#!/usr/bin/env python3
"""
Allineamento metadati per il corpus.
Assicura che tutti i chunk abbiano i metadati necessari per le citazioni.
"""

import os
import sys
import json
import re
from pathlib import Path
from typing import Dict, Any, List, Optional

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
try:
    from rag_local.rag.config import load_config
except ImportError:
    print("ERRORE: Impossibile importare rag_local.rag.config")
    sys.exit(1)

# Costanti
BENCH_DIR = Path("bench")
BENCH_DIR.mkdir(exist_ok=True)
ALIGNED_CORPUS_PATH = BENCH_DIR / "aligned_corpus.jsonl"

def extract_filename_from_path(path: str) -> str:
    """Estrae il nome del file (con estensione) da un percorso."""
    return os.path.basename(path)

def align_chunk_metadata(chunk: Dict[str, Any]) -> Dict[str, Any]:
    """Allinea i metadati di un chunk per assicurarsi che abbia tutti i campi necessari."""
    # Crea una copia del chunk per non modificare l'originale
    aligned_chunk = chunk.copy()
    
    # Assicurati che esista il campo metadata
    if "metadata" not in aligned_chunk:
        aligned_chunk["metadata"] = {}
    
    metadata = aligned_chunk["metadata"]
    
    # Estrai source_file dal path se non presente
    if "source_file" not in metadata and "source" in metadata:
        source_path = metadata["source"]
        source_file = extract_filename_from_path(source_path)
        metadata["source_file"] = source_file
    
    # Se non c'è né source né source_file, usa un valore di fallback
    if "source_file" not in metadata and "source" not in metadata:
        # Prova a estrarre dal doc_id se possibile
        if "doc_id" in metadata:
            doc_id = metadata["doc_id"]
            # Cerca di estrarre un nome file dal doc_id
            match = re.search(r'([A-Za-z0-9_-]+\.[A-Za-z0-9]+)', doc_id)
            if match:
                metadata["source_file"] = match.group(1)
            else:
                metadata["source_file"] = f"unknown_source_{doc_id}.pdf"
        else:
            metadata["source_file"] = "unknown_source.pdf"
    
    # Assicurati che ci sia un campo page
    if "page" not in metadata:
        # Cerca di estrarre dal doc_id se possibile
        if "doc_id" in metadata:
            doc_id = metadata["doc_id"]
            # Cerca numeri che potrebbero essere pagine
            match = re.search(r'_p(\d+)', doc_id)
            if match:
                metadata["page"] = int(match.group(1))
            else:
                metadata["page"] = 0
        else:
            metadata["page"] = 0
    
    # Assicurati che ci sia un campo doc_id
    if "doc_id" not in metadata:
        # Genera un doc_id basato su source_file e page
        source_file = metadata.get("source_file", "unknown")
        page = metadata.get("page", 0)
        metadata["doc_id"] = f"{source_file}_p{page}"
    
    # Assicurati che ci sia un campo title o section
    if "title" not in metadata and "section" not in metadata:
        # Usa source_file come fallback per title
        source_file = metadata.get("source_file", "")
        # Rimuovi estensione
        title = os.path.splitext(source_file)[0]
        # Sostituisci underscore con spazi
        title = title.replace("_", " ")
        metadata["title"] = title
    
    # Aggiorna il chunk con i metadati allineati
    aligned_chunk["metadata"] = metadata
    
    return aligned_chunk

def process_corpus(corpus_path: str) -> List[Dict[str, Any]]:
    """Processa il corpus e allinea i metadati di tutti i chunk."""
    aligned_chunks = []
    
    print(f"Processando corpus: {corpus_path}")
    
    try:
        with open(corpus_path, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                try:
                    chunk = json.loads(line)
                    aligned_chunk = align_chunk_metadata(chunk)
                    aligned_chunks.append(aligned_chunk)
                    
                    # Stampa progresso ogni 100 chunk
                    if (i + 1) % 100 == 0:
                        print(f"Processati {i + 1} chunk...")
                except Exception as e:
                    print(f"Errore nel processare il chunk {i}: {str(e)}")
    except Exception as e:
        print(f"Errore nell'apertura del file corpus: {str(e)}")
        return []
    
    print(f"Processati {len(aligned_chunks)} chunk in totale.")
    return aligned_chunks

def save_aligned_corpus(chunks: List[Dict[str, Any]], output_path: Path) -> bool:
    """Salva il corpus allineato in un file JSONL."""
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        
        print(f"Corpus allineato salvato in: {output_path}")
        return True
    except Exception as e:
        print(f"Errore nel salvare il corpus allineato: {str(e)}")
        return False

def analyze_metadata(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Analizza i metadati del corpus allineato."""
    analysis = {
        "total_chunks": len(chunks),
        "metadata_keys": {},
        "source_files": set(),
        "missing_keys": {
            "source_file": 0,
            "page": 0,
            "doc_id": 0,
            "title_or_section": 0
        }
    }
    
    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        
        # Conta le chiavi dei metadati
        for key in metadata:
            if key not in analysis["metadata_keys"]:
                analysis["metadata_keys"][key] = 0
            analysis["metadata_keys"][key] += 1
        
        # Aggiungi source_file all'insieme
        if "source_file" in metadata:
            analysis["source_files"].add(metadata["source_file"])
        else:
            analysis["missing_keys"]["source_file"] += 1
        
        # Verifica page
        if "page" not in metadata:
            analysis["missing_keys"]["page"] += 1
        
        # Verifica doc_id
        if "doc_id" not in metadata:
            analysis["missing_keys"]["doc_id"] += 1
        
        # Verifica title o section
        if "title" not in metadata and "section" not in metadata:
            analysis["missing_keys"]["title_or_section"] += 1
    
    # Converti set a lista per serializzazione JSON
    analysis["source_files"] = list(analysis["source_files"])
    analysis["unique_source_files"] = len(analysis["source_files"])
    
    return analysis

def main():
    """Allinea i metadati del corpus."""
    print("=== ALLINEAMENTO METADATI ===")
    
    # Carica configurazione
    try:
        cfg = load_config('mid')
        print("Profilo 'mid' caricato correttamente")
    except Exception:
        # Fallback su 'fast' se 'mid' non esiste
        cfg = load_config('fast')
        print("AVVISO: Profilo 'mid' non trovato, fallback su 'fast'")
    
    # Ottieni percorso corpus
    corpus_path = cfg.paths.get("corpus_jsonl")
    if not corpus_path:
        print("ERRORE: Percorso corpus_jsonl non trovato nella configurazione")
        return 1
    
    if not os.path.exists(corpus_path):
        print(f"ERRORE: File corpus {corpus_path} non trovato")
        return 1
    
    # Processa corpus
    aligned_chunks = process_corpus(corpus_path)
    if not aligned_chunks:
        print("ERRORE: Nessun chunk processato")
        return 1
    
    # Analizza metadati
    analysis = analyze_metadata(aligned_chunks)
    
    # Salva analisi
    analysis_path = BENCH_DIR / "metadata_analysis.json"
    with open(analysis_path, 'w', encoding='utf-8') as f:
        json.dump(analysis, f, indent=2, ensure_ascii=False)
    
    print(f"Analisi metadati salvata in: {analysis_path}")
    
    # Stampa statistiche
    print("\n=== STATISTICHE METADATI ===")
    print(f"Totale chunk: {analysis['total_chunks']}")
    print(f"File sorgente unici: {analysis['unique_source_files']}")
    print("\nChiavi metadati presenti:")
    for key, count in analysis["metadata_keys"].items():
        print(f"  {key}: {count} chunk ({count/analysis['total_chunks']*100:.1f}%)")
    
    print("\nChiavi mancanti dopo allineamento:")
    for key, count in analysis["missing_keys"].items():
        if count > 0:
            print(f"  {key}: {count} chunk ({count/analysis['total_chunks']*100:.1f}%)")
    
    # Salva corpus allineato
    if save_aligned_corpus(aligned_chunks, ALIGNED_CORPUS_PATH):
        print(f"\nCorpus allineato salvato con successo in: {ALIGNED_CORPUS_PATH}")
        print(f"Numero di chunk: {len(aligned_chunks)}")
        return 0
    else:
        print("\nERRORE: Impossibile salvare il corpus allineato")
        return 1

if __name__ == "__main__":
    sys.exit(main())
