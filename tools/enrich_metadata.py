#!/usr/bin/env python3
"""
Script per arricchire i metadati dei documenti nei database vettoriali.
Aggiunge informazioni semantiche estratte dal testo per migliorare la ricerca.
"""

import os
import sys
import json
import time
import logging
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional
import re

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config

# Dipendenze opzionali
try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB non disponibile. Installa: `pip install chromadb`.")

try:
    from qdrant_client import QdrantClient
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    logger.warning("Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

# Costanti
BENCH_DIR = Path("bench_opt")
METADATA_ENRICHED_FILE = BENCH_DIR / "metadata_enriched.json"

# Collezioni/indici
CHROMA_COLLECTION = "bench_mid_m3_chroma"
FAISS_HNSW_INDEX = "bench_mid_m3_faiss_hnsw"
QDRANT_COLLECTION = "bench_mid_m3_qdrant"

def extract_keywords(text: str) -> List[str]:
    """
    Estrae parole chiave dal testo usando un approccio semplice basato su frequenza e posizione.
    
    Args:
        text: Il testo da analizzare
        
    Returns:
        Lista di parole chiave
    """
    # Rimuovi punteggiatura e converti in minuscolo
    text = re.sub(r'[^\w\s]', ' ', text.lower())
    
    # Dividi in parole
    words = text.split()
    
    # Rimuovi stopwords italiane comuni
    stopwords = set([
        'il', 'lo', 'la', 'i', 'gli', 'le', 'un', 'uno', 'una', 
        'e', 'ed', 'a', 'al', 'allo', 'alla', 'ai', 'agli', 'alle', 'da', 'dal', 'dallo', 
        'dalla', 'dai', 'dagli', 'dalle', 'di', 'del', 'dello', 'della', 'dei', 'degli', 
        'delle', 'in', 'nel', 'nello', 'nella', 'nei', 'negli', 'nelle', 'su', 'sul', 
        'sullo', 'sulla', 'sui', 'sugli', 'sulle', 'per', 'tra', 'fra', 'con', 'che', 
        'è', 'sono', 'sei', 'siamo', 'siete', 'essere', 'o', 'ma', 'se', 'perché', 
        'come', 'dove', 'quando', 'quindi', 'allora', 'così', 'questo', 'questa', 
        'questi', 'queste', 'quello', 'quella', 'quelli', 'quelle'
    ])
    
    filtered_words = [w for w in words if w not in stopwords and len(w) > 2]
    
    # Conta frequenza
    word_freq = {}
    for word in filtered_words:
        word_freq[word] = word_freq.get(word, 0) + 1
    
    # Estrai parole più frequenti (max 10)
    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
    keywords = [word for word, _ in sorted_words[:10]]
    
    return keywords

def extract_entities(text: str) -> Dict[str, List[str]]:
    """
    Estrae entità dal testo usando espressioni regolari.
    
    Args:
        text: Il testo da analizzare
        
    Returns:
        Dizionario con entità estratte
    """
    entities = {
        "norme": [],
        "numeri": [],
        "unita_misura": []
    }
    
    # Estrai riferimenti a norme (es. UNI EN ISO 9001)
    norm_pattern = r'\b(?:UNI|ISO|EN|IEC|ASTM|DIN|BS)\s+(?:EN\s+)?(?:ISO\s+)?[0-9]+(?:[-:][0-9]+)*\b'
    norm_matches = re.findall(norm_pattern, text)
    entities["norme"] = list(set(norm_matches))
    
    # Estrai valori numerici con unità di misura
    num_unit_pattern = r'\b(\d+(?:[,.]\d+)?)\s*(mm|cm|m|kg|g|°C|lx|dB|MPa|kPa|N|kN)\b'
    num_unit_matches = re.findall(num_unit_pattern, text)
    
    # Separa numeri e unità di misura
    for num, unit in num_unit_matches:
        if num not in entities["numeri"]:
            entities["numeri"].append(num)
        if unit not in entities["unita_misura"]:
            entities["unita_misura"].append(unit)
    
    return entities

def extract_document_structure(text: str) -> Dict[str, Any]:
    """
    Estrae informazioni sulla struttura del documento.
    
    Args:
        text: Il testo da analizzare
        
    Returns:
        Dizionario con informazioni sulla struttura
    """
    structure = {
        "has_table": False,
        "has_list": False,
        "has_sections": False,
        "has_numbers": False
    }
    
    # Verifica presenza di tabelle
    if re.search(r'\|[-+|]+\|', text) or re.search(r'\b[Tt]abella\b', text):
        structure["has_table"] = True
    
    # Verifica presenza di liste
    if re.search(r'^\s*[-•*]\s+\w+', text, re.MULTILINE) or re.search(r'^\s*\d+\.\s+\w+', text, re.MULTILINE):
        structure["has_list"] = True
    
    # Verifica presenza di sezioni
    if re.search(r'^\s*\d+(?:\.\d+)*\s+[A-Z]', text, re.MULTILINE):
        structure["has_sections"] = True
    
    # Verifica presenza di valori numerici
    if re.search(r'\b\d+(?:[,.]\d+)?\s*(?:[a-zA-Z]{1,3}|%|°C|lx|m²|mm|cm)\b', text):
        structure["has_numbers"] = True
    
    return structure

def enrich_document_metadata(doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Arricchisce i metadati di un documento con informazioni semantiche.
    
    Args:
        doc: Documento con testo e metadati
        
    Returns:
        Documento con metadati arricchiti
    """
    text = doc.get("text", "")
    metadata = doc.get("metadata", {})
    
    # Estrai parole chiave
    keywords = extract_keywords(text)
    
    # Estrai entità
    entities = extract_entities(text)
    
    # Estrai struttura
    structure = extract_document_structure(text)
    
    # Arricchisci metadati
    enriched_metadata = {
        **metadata,
        "keywords": keywords,
        "entities": entities,
        "structure": structure,
        "enriched": True
    }
    
    # Aggiorna documento
    enriched_doc = {
        **doc,
        "metadata": enriched_metadata
    }
    
    return enriched_doc

def load_corpus(corpus_path: str) -> List[Dict[str, Any]]:
    """
    Carica il corpus da un file JSONL.
    
    Args:
        corpus_path: Path del file corpus
        
    Returns:
        Lista di documenti
    """
    documents = []
    
    try:
        with open(corpus_path, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    doc = json.loads(line)
                    documents.append(doc)
                except json.JSONDecodeError:
                    logger.warning(f"Errore nel parsing di una riga del corpus")
    except Exception as e:
        logger.error(f"Errore nel caricamento del corpus: {e}")
    
    logger.info(f"Caricati {len(documents)} documenti dal corpus")
    return documents

def update_chroma_metadata(docs: List[Dict[str, Any]], persist_dir: str) -> bool:
    """
    Aggiorna i metadati in ChromaDB.
    
    Args:
        docs: Lista di documenti con metadati arricchiti
        persist_dir: Directory di persistenza di ChromaDB
        
    Returns:
        True se l'aggiornamento è avvenuto con successo
    """
    if not CHROMA_AVAILABLE:
        logger.error("ChromaDB non disponibile")
        return False
    
    try:
        # Inizializza client
        client = chromadb.PersistentClient(path=persist_dir)
        
        # Ottieni collection
        collection = client.get_collection(name=CHROMA_COLLECTION)
        
        # Aggiorna metadati
        for doc in docs:
            doc_id = doc.get("id")
            metadata = doc.get("metadata", {})
            
            # Appiattisci i metadati per Chroma
            flat_metadata = {}
            for k, v in metadata.items():
                if isinstance(v, dict):
                    for sub_k, sub_v in v.items():
                        if isinstance(sub_v, list):
                            flat_metadata[f"{k}_{sub_k}"] = ", ".join(str(x) for x in sub_v)
                        else:
                            flat_metadata[f"{k}_{sub_k}"] = sub_v
                elif isinstance(v, list):
                    flat_metadata[k] = ", ".join(str(x) for x in v)
                else:
                    flat_metadata[k] = v
            
            # Aggiorna metadati
            collection.update(
                ids=[doc_id],
                metadatas=[flat_metadata]
            )
        
        logger.info(f"Aggiornati metadati di {len(docs)} documenti in ChromaDB")
        return True
    
    except Exception as e:
        logger.error(f"Errore nell'aggiornamento dei metadati in ChromaDB: {e}")
        return False

def update_qdrant_metadata(docs: List[Dict[str, Any]], host: str = "localhost", port: int = 6333) -> bool:
    """
    Aggiorna i metadati in Qdrant.
    
    Args:
        docs: Lista di documenti con metadati arricchiti
        host: Host del server Qdrant
        port: Porta del server Qdrant
        
    Returns:
        True se l'aggiornamento è avvenuto con successo
    """
    if not QDRANT_AVAILABLE:
        logger.error("Qdrant client non disponibile")
        return False
    
    try:
        # Inizializza client
        client = QdrantClient(host=host, port=port)
        
        # Aggiorna metadati
        from uuid import uuid5, NAMESPACE_URL
        
        for doc in docs:
            doc_id = doc.get("id")
            metadata = doc.get("metadata", {})
            
            # Genera UUID deterministico da doc_id
            qid = str(uuid5(NAMESPACE_URL, str(doc_id)))
            
            # Prepara payload
            payload = {
                **metadata,
                "text": doc.get("text", "")
            }
            
            # Converti liste e dizionari in stringhe per evitare problemi di serializzazione
            for k, v in payload.items():
                if isinstance(v, list):
                    payload[k] = ", ".join(str(x) for x in v)
                elif isinstance(v, dict):
                    payload[k] = json.dumps(v)
            
            # Aggiorna payload
            client.set_payload(
                collection_name=QDRANT_COLLECTION,
                payload=payload,
                points=[qid]
            )
        
        logger.info(f"Aggiornati metadati di {len(docs)} documenti in Qdrant")
        return True
    
    except Exception as e:
        logger.error(f"Errore nell'aggiornamento dei metadati in Qdrant: {e}")
        return False

def update_faiss_metadata(docs: List[Dict[str, Any]], index_path: str, metadata_path: str) -> bool:
    """
    Aggiorna i metadati per FAISS.
    
    Args:
        docs: Lista di documenti con metadati arricchiti
        index_path: Path dell'indice FAISS
        metadata_path: Path del file di metadati
        
    Returns:
        True se l'aggiornamento è avvenuto con successo
    """
    try:
        # Carica metadati esistenti
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata_store = json.load(f)
        
        # Crea mappa id -> indice
        id_to_index = {}
        if isinstance(metadata_store, list):
            for i, item in enumerate(metadata_store):
                id_to_index[item.get("id")] = i
        else:
            for i, doc_id in enumerate(metadata_store.get("ids", [])):
                id_to_index[doc_id] = i
        
        # Aggiorna metadati
        for doc in docs:
            doc_id = doc.get("id")
            metadata = doc.get("metadata", {})
            
            if doc_id in id_to_index:
                idx = id_to_index[doc_id]
                
                if isinstance(metadata_store, list):
                    metadata_store[idx]["metadata"] = metadata
                else:
                    metadata_store["metadatas"][idx] = metadata
        
        # Salva metadati aggiornati
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata_store, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Aggiornati metadati di {len(docs)} documenti per FAISS")
        return True
    
    except Exception as e:
        logger.error(f"Errore nell'aggiornamento dei metadati per FAISS: {e}")
        return False

def main():
    """Esegue l'arricchimento dei metadati."""
    parser = argparse.ArgumentParser(description="Arricchimento metadati per database vettoriali")
    parser.add_argument("--config", type=str, default="config.high_chroma.yaml", 
                        help="File di configurazione")
    parser.add_argument("--corpus", type=str, help="Path del file corpus")
    parser.add_argument("--backends", type=str, default="chroma,faiss_hnsw,qdrant",
                        help="Backend da aggiornare (separati da virgola)")
    parser.add_argument("--output-dir", type=str, default="bench_opt",
                        help="Directory di output")
    
    args = parser.parse_args()
    
    # Carica configurazione
    cfg = load_config(args.config)
    
    # Determina path del corpus
    corpus_path = args.corpus or cfg.paths.get("corpus_jsonl")
    if not corpus_path:
        logger.error("Path del corpus non specificato")
        return 1
    
    # Carica corpus
    docs = load_corpus(corpus_path)
    if not docs:
        logger.error("Nessun documento caricato dal corpus")
        return 1
    
    # Arricchisci metadati
    enriched_docs = []
    for doc in docs:
        enriched_doc = enrich_document_metadata(doc)
        enriched_docs.append(enriched_doc)
    
    # Salva metadati arricchiti
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    with open(output_dir / "metadata_enriched.json", 'w', encoding='utf-8') as f:
        json.dump(enriched_docs, f, ensure_ascii=False, indent=2)
    
    logger.info(f"Salvati {len(enriched_docs)} documenti con metadati arricchiti")
    
    # Aggiorna backend
    backends = [b.strip() for b in args.backends.split(",")]
    results = {}
    
    if "chroma" in backends:
        chroma_dir = str(output_dir / "chroma")
        results["chroma"] = update_chroma_metadata(enriched_docs, chroma_dir)
    
    if "faiss_hnsw" in backends:
        faiss_dir = str(output_dir / "faiss")
        faiss_index_path = os.path.join(faiss_dir, f"{FAISS_HNSW_INDEX}.index")
        faiss_metadata_path = os.path.join(faiss_dir, f"{FAISS_HNSW_INDEX}_docmap.json")
        results["faiss_hnsw"] = update_faiss_metadata(enriched_docs, faiss_index_path, faiss_metadata_path)
    
    if "qdrant" in backends:
        results["qdrant"] = update_qdrant_metadata(enriched_docs)
    
    # Verifica risultati
    all_ok = all(results.values())
    
    if all_ok:
        logger.info("Arricchimento metadati completato con successo")
        return 0
    else:
        logger.error("Arricchimento metadati completato con errori")
        for backend, ok in results.items():
            logger.info(f"  {backend}: {'OK' if ok else 'FAIL'}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
