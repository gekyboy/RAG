#!/usr/bin/env python3
"""
Script per ottimizzare la vettorializzazione dei documenti PDF usando ChromaDB.
- Risolve problemi di nomenclatura dei file
- Applica ottimizzazioni di chunking e embedding
- Arricchisce i metadati per migliorare il retrieval
"""

import os
import sys
import json
import time
import logging
import argparse
import numpy as np
import re
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.pdf_ingest import build_corpus

# Dipendenze opzionali
try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("AVVISO: ChromaDB non disponibile. Installa: `pip install chromadb`.")

def normalize_filename(filename: str) -> str:
    """Normalizza i nomi dei file per coerenza nei metadati."""
    # Sostituisce trattini con underscore per i file IL-08-XX
    normalized = re.sub(r'(IL)-(\d+)-(\d+)', r'\1_\2_\3', filename)
    return normalized

def extract_norms(text: str) -> List[str]:
    """Estrae i riferimenti a norme UNI EN ISO dal testo."""
    norm_pattern = r'\b(?:UNI|EN|ISO)\s*(?:\d+(?:-\d+)?:?\d*)\b'
    matches = re.findall(norm_pattern, text)
    return list(set(matches))  # Rimuove duplicati

def extract_keywords(text: str) -> List[str]:
    """Estrae parole chiave significative dal testo."""
    # Implementazione semplificata - in produzione usare NLP
    common_tech_terms = [
        "saldatura", "controllo", "visivo", "penetranti", "qualità",
        "procedura", "norma", "standard", "tolleranza", "luminosità",
        "lux", "temperatura", "misura", "valore", "limite", "laboratorio",
        "analisi", "codice", "parlante", "conformità", "magazzino",
        "fornitori", "valutazione", "punteggio", "certificazione", 
        "dimensioni", "fori", "asole", "file", "taglio", "software"
    ]
    
    found_terms = []
    for term in common_tech_terms:
        if term.lower() in text.lower():
            found_terms.append(term)
    
    return found_terms

def enrich_metadata(metadata: Dict[str, Any], text: str) -> Dict[str, Any]:
    """Arricchisce i metadati con informazioni estratte dal testo."""
    enriched = metadata.copy()
    
    # Normalizza il nome del file sorgente
    if "source" in enriched:
        file_name = os.path.basename(enriched["source"])
        enriched["source_normalized"] = normalize_filename(file_name)
    
    # Estrai norme citate
    norms = extract_norms(text)
    if norms:
        enriched["referenced_standards"] = norms
    
    # Estrai parole chiave
    keywords = extract_keywords(text)
    if keywords:
        enriched["keywords"] = keywords
    
    # Identifica il tipo di documento
    if "source" in enriched:
        doc_source = enriched["source"].lower()
        if "il-" in doc_source or "il_" in doc_source:
            enriched["document_type"] = "istruzione_lavoro"
        elif "ps-" in doc_source or "ps_" in doc_source:
            enriched["document_type"] = "procedura_sistema"
        else:
            enriched["document_type"] = "documento_generico"
    
    return enriched

def load_corpus_data(pdf_dir: str, corpus_jsonl_path: str, reindex: bool = False) -> Tuple[List[str], List[str], List[Dict]]:
    """
    Carica o crea il corpus dei documenti con metadati ottimizzati.
    """
    corpus_path = Path(corpus_jsonl_path)
    
    if corpus_path.exists() and not reindex:
        logger.info(f"Caricamento corpus da cache: {corpus_path}")
        ids = []
        texts = []
        metadatas = []
        with open(corpus_path, 'r', encoding='utf-8') as f:
            for line in f:
                doc = json.loads(line)
                ids.append(doc["id"])
                texts.append(doc["text"])
                metadatas.append(doc["metadata"])
        logger.info(f"Corpus caricato: {len(ids)} documenti")
        return ids, texts, metadatas
    else:
        logger.info(f"Creazione corpus ottimizzato da PDF in {pdf_dir}...")
        corpus_start_time = time.perf_counter()
        
        # Configurazione per build_corpus
        ingest_cfg = {
            "chunk_size": 800,  # Chunk più grandi per più contesto
            "chunk_overlap": 250,  # Overlap aumentato per continuità
            "ocr_scanned_pdfs": True,
            "parent_child": {
                "enabled": True
            }
        }
        
        splitter_cfg = {
            "mode": "smart",
            "params": {
                "chunk_size_base": 800,
                "overlap_default": 250,
                "overlap_if_table_or_numbers": 300,
                "overlap_if_plain": 150
            },
            "smart_patterns": {
                "table_pattern": "\\|[-+|]+\\|",
                "number_pattern": "\\b\\d+(?:[,.](\\d+))?\\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\\b",
                "heading_pattern": "^\\s*(?:\\d+(?:\\.\\d+)*\\s+)?[A-Z][\\w\\s]+\\s*$",
                "norm_pattern": "\\b(?:UNI|EN|ISO)\\s*(?:\\d+(?:-\\d+)?:?\\d*)\\b"
            }
        }
        
        metadata_cfg = {
            "enabled": True
        }
        
        # Aggiungi le configurazioni specifiche nel dizionario ingest_cfg
        ingest_cfg["splitter"] = splitter_cfg
        ingest_cfg["metadata"] = metadata_cfg
        
        corpus_docs = build_corpus(
            pdf_dir=pdf_dir,
            corpus_jsonl=str(corpus_path),
            ingest_cfg=ingest_cfg,
            use_ocr=True
        )
        corpus_end_time = time.perf_counter()
        logger.info(f"Corpus creato: {len(corpus_docs)} chunk in {corpus_end_time - corpus_start_time:.2f}s")
        
        # Arricchisci i metadati
        logger.info("Arricchimento dei metadati...")
        ids = []
        texts = []
        metadatas = []
        
        for doc in corpus_docs:
            # Arricchisci i metadati
            enriched_metadata = enrich_metadata(doc["metadata"], doc["text"])
            
            # Assicurati che i metadati contengano i campi richiesti
            if "source" not in enriched_metadata and "source_file" in enriched_metadata:
                enriched_metadata["source"] = os.path.basename(enriched_metadata["source_file"])
            
            if "page" not in enriched_metadata and "page_number" in enriched_metadata:
                enriched_metadata["page"] = str(enriched_metadata["page_number"])
            
            if "doc_id" not in enriched_metadata:
                enriched_metadata["doc_id"] = doc["id"]
            
            ids.append(doc["id"])
            texts.append(doc["text"])
            metadatas.append(enriched_metadata)
        
        # Salva il corpus arricchito
        with open(corpus_path, 'w', encoding='utf-8') as f:
            for i, doc_id in enumerate(ids):
                doc = {
                    "id": doc_id,
                    "text": texts[i],
                    "metadata": metadatas[i]
                }
                f.write(json.dumps(doc, ensure_ascii=False) + "\n")
        
        logger.info(f"Corpus arricchito salvato: {len(ids)} documenti")
        return ids, texts, metadatas

def compute_embeddings(embedder: Embedder, texts: List[str], 
                       cache_file: Optional[str] = None, 
                       normalize: bool = True) -> np.ndarray:
    """
    Calcola gli embedding ottimizzati per i testi forniti.
    """
    if cache_file and os.path.exists(cache_file):
        logger.info(f"Caricamento embeddings da cache: {cache_file}")
        embeddings = np.load(cache_file)
        if len(embeddings) != len(texts):
            logger.warning(f"ATTENZIONE: Numero di embedding ({len(embeddings)}) diverso dal numero di documenti ({len(texts)})")
            min_len = min(len(embeddings), len(texts))
            embeddings = embeddings[:min_len]
        return embeddings
    
    logger.info(f"Calcolo embeddings ottimizzati per {len(texts)} documenti...")
    t0 = time.perf_counter()
    
    batch_size = 64  # Batch size ottimizzato
    all_embeddings = []
    
    # Per semplicità, processo sequenziale
    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i + batch_size]
        logger.info(f"Batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}...")
        
        # Calcola embeddings
        batch_embeddings = embedder.encode_docs(batch_texts)
        
        # Normalizza (L2 norm)
        if normalize:
            norms = np.linalg.norm(batch_embeddings, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            batch_embeddings = batch_embeddings / norms
        
        all_embeddings.append(batch_embeddings)
    
    # Concatena tutti gli embedding
    embeddings = np.vstack(all_embeddings) if all_embeddings else np.array([])
    
    t_embed = time.perf_counter() - t0
    logger.info(f"Embeddings calcolati in {t_embed:.2f}s. Dimensione: {embeddings.shape}")
    
    # Salva in cache se specificato
    if cache_file:
        os.makedirs(os.path.dirname(os.path.abspath(cache_file)), exist_ok=True)
        logger.info(f"Salvataggio embeddings in cache: {cache_file}")
        np.save(cache_file, embeddings)
    
    return embeddings

def vectorize_chroma(output_dir: str, collection_name: str, ids: List[str], texts: List[str], 
                    metadatas: List[Dict], embeddings: np.ndarray, 
                    hnsw_m: int = 64, hnsw_efc: int = 300, hnsw_efs: int = 100) -> None:
    """Vettorializza usando ChromaDB con parametri ottimizzati."""
    if not CHROMA_AVAILABLE:
        logger.error("ChromaDB non disponibile")
        return
    
    logger.info(f"Inizializzazione ChromaDB ottimizzato in {output_dir}")
    os.makedirs(output_dir, exist_ok=True)
    
    # Inizializza client con telemetry disabilitata
    settings = Settings(anonymized_telemetry=False)
    client = chromadb.PersistentClient(path=output_dir, settings=settings)
    
    # Elimina collezione se esiste
    try:
        client.delete_collection(name=collection_name)
        logger.info(f"Collection ChromaDB '{collection_name}' eliminata")
    except:
        pass
    
    # Crea collezione con parametri HNSW ottimizzati
    collection = client.create_collection(
        name=collection_name,
        metadata={
            "hnsw:space": "cosine",
            "hnsw:M": hnsw_m,
            "hnsw:construction_ef": hnsw_efc,
            "hnsw:search_ef": hnsw_efs
        }
    )
    logger.info(f"Collection ChromaDB '{collection_name}' creata con parametri HNSW ottimizzati: M={hnsw_m}, efConstruction={hnsw_efc}, efSearch={hnsw_efs}")
    
    # Prepara i metadati
    flattened_metadatas = []
    for meta in metadatas:
        flat_meta = {}
        for key, value in meta.items():
            # Se è un dizionario, appiattiscilo con prefisso
            if isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    if sub_value is not None:  # Skip None values
                        if isinstance(sub_value, (str, int, float, bool)):
                            flat_meta[f"{key}_{sub_key}"] = sub_value
                        else:
                            flat_meta[f"{key}_{sub_key}"] = str(sub_value)
            # Se è una lista, converti in stringa JSON
            elif isinstance(value, list):
                flat_meta[key] = json.dumps(value)
            # ChromaDB accetta solo tipi primitivi (str, int, float, bool) - None NON è supportato
            elif isinstance(value, (str, int, float, bool)):
                flat_meta[key] = value
            elif value is not None:  # Skip None values
                # Converti altri tipi in stringa
                flat_meta[key] = str(value)
        flattened_metadatas.append(flat_meta)
    
    # Converti embedding in liste
    embeddings_list = embeddings.tolist()
    
    # Inserisci in batch
    batch_size = 100  # Batch size ottimizzato per ChromaDB
    t0 = time.perf_counter()
    
    for i in range(0, len(ids), batch_size):
        end_idx = min(i + batch_size, len(ids))
        collection.add(
            ids=ids[i:end_idx],
            documents=texts[i:end_idx],
            metadatas=flattened_metadatas[i:end_idx],
            embeddings=embeddings_list[i:end_idx]
        )
        logger.info(f"Aggiunti {end_idx - i} documenti a ChromaDB ({i+1}-{end_idx} di {len(ids)})")
    
    t_upsert = time.perf_counter() - t0
    logger.info(f"Inserimento ChromaDB completato in {t_upsert:.2f}s ({len(ids)/t_upsert:.1f} doc/s)")

def main():
    """Funzione principale per l'ottimizzazione della vettorializzazione."""
    parser = argparse.ArgumentParser(
        description="Ottimizzazione della vettorializzazione per il sistema RAG."
    )
    parser.add_argument(
        "--pdf-dir", 
        default="data/pdfs", 
        help="Directory contenente i file PDF (default: %(default)s)"
    )
    parser.add_argument(
        "--corpus-jsonl", 
        default="data/corpus.smart.quality.optimized.jsonl", 
        help="Path del file corpus JSONL (default: %(default)s)"
    )
    parser.add_argument(
        "--config", 
        default="rag_local/config.high_chroma_optimized.yaml", 
        help="File di configurazione (default: %(default)s)"
    )
    parser.add_argument(
        "--persist-dir", 
        default="bench_opt/chroma_optimized", 
        help="Directory di persistenza (default: %(default)s)"
    )
    parser.add_argument(
        "--cache-embeddings", 
        action="store_true",
        help="Salva/carica embeddings da file cache"
    )
    parser.add_argument(
        "--reindex", 
        action="store_true",
        help="Rigenera corpus da PDF ignorando cache"
    )
    parser.add_argument(
        "--log-level", 
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Livello di logging (default: %(default)s)"
    )
    
    args = parser.parse_args()
    
    # Configura logging
    logging.getLogger().setLevel(getattr(logging, args.log_level))
    
    # Crea directory di persistenza se non esiste
    os.makedirs(args.persist_dir, exist_ok=True)
    
    try:
        # Step 1: Carica o crea corpus ottimizzato
        logger.info(f"=== STEP 1: Caricamento corpus ottimizzato da {args.pdf_dir} ===")
        ids, texts, metadatas = load_corpus_data(args.pdf_dir, args.corpus_jsonl, args.reindex)
        logger.info(f"Corpus caricato: {len(ids)} documenti")
        
        # Step 2: Calcola embeddings ottimizzati
        logger.info(f"=== STEP 2: Calcolo embeddings ottimizzati ===")
        config = load_config(args.config)
        
        # Inizializza embedder
        embedder = Embedder(config.embedding, config.ollama)
        
        # Calcola o carica embeddings
        cache_file = None
        if args.cache_embeddings:
            cache_file = os.path.join(args.persist_dir, f"{os.path.basename(args.corpus_jsonl)}.embeddings.npy")
        
        embeddings = compute_embeddings(
            embedder=embedder, 
            texts=texts, 
            cache_file=cache_file,
            normalize=True
        )
        
        # Step 3: Vettorializza con ChromaDB ottimizzato
        logger.info(f"=== STEP 3: Vettorializzazione con ChromaDB ottimizzato ===")
        collection_name = config.index["collection_name"]
        hnsw_params = config.index["chroma_params"]["hnsw"]
        
        vectorize_chroma(
            output_dir=args.persist_dir,
            collection_name=collection_name,
            ids=ids,
            texts=texts,
            metadatas=metadatas,
            embeddings=embeddings,
            hnsw_m=hnsw_params["M"],
            hnsw_efc=hnsw_params["construction_ef"],
            hnsw_efs=hnsw_params["search_ef"]
        )
        
        logger.info("=== Ottimizzazione completata con successo ===")
        logger.info(f"Prossimi passi: Esegui il RAG con la configurazione ottimizzata: {args.config}")
        
    except Exception as e:
        logger.error(f"Errore durante l'ottimizzazione: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
