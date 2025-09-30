#!/usr/bin/env python3
"""
Smoke & schema check per i backend vettoriali.
Verifica che i backend siano correttamente configurati e che gli schemi dei metadati siano coerenti.
"""

import os
import sys
import json
import time
import logging
import argparse
import numpy as np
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

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import SearchParams
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    logger.warning("Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB non disponibile. Installa: `pip install chromadb`.")

# Costanti
REQUIRED_METADATA_FIELDS = ["doc_id", "source", "title", "page", "section"]
BENCH_DIR = Path("bench_opt")
SMOKE_VALIDATION_FILE = BENCH_DIR / "smoke_validation.json"

# Collezioni/indici
CHROMA_COLLECTION = "bench_mid_m3_chroma"
FAISS_FLAT_INDEX = "bench_mid_m3_faiss_flat"
FAISS_HNSW_INDEX = "bench_mid_m3_faiss_hnsw"
QDRANT_COLLECTION = "bench_mid_m3_qdrant"

def generate_random_query_vector(dim: int = 768) -> np.ndarray:
    """
    Genera un vettore di query casuale normalizzato.
    
    Args:
        dim: Dimensione del vettore (default: 768 per bge-m3)
    
    Returns:
        Vettore normalizzato di dimensione (1, dim)
    """
    vector = np.random.randn(1, dim).astype(np.float32)
    norm = np.linalg.norm(vector)
    if norm > 0:
        vector = vector / norm
    return vector

def check_chroma(persist_dir: str = None) -> Dict[str, Any]:
    """
    Verifica che ChromaDB sia correttamente configurato.
    
    Args:
        persist_dir: Directory di persistenza ChromaDB
    
    Returns:
        Dizionario con risultati del test
    """
    if not CHROMA_AVAILABLE:
        return {"status": "FAIL", "error": "ChromaDB non disponibile"}
    
    result = {
        "backend": "chroma",
        "status": "FAIL",
        "collection": CHROMA_COLLECTION,
        "errors": [],
        "metadata_schema": {},
        "query_time_ms": None
    }
    
    try:
        # Inizializza client
        persist_dir = persist_dir or str(BENCH_DIR / "chroma")
        client = chromadb.PersistentClient(path=persist_dir)
        
        # Verifica esistenza collection
        try:
            collection = client.get_collection(name=CHROMA_COLLECTION)
            result["collection_exists"] = True
        except Exception as e:
            result["collection_exists"] = False
            result["errors"].append(f"Collection non trovata: {str(e)}")
            return result
        
        # Verifica parametri HNSW
        try:
            collection_metadata = collection.metadata
            result["hnsw_params"] = {
                "space": collection_metadata.get("hnsw:space"),
                "M": collection_metadata.get("hnsw:M"),
                "construction_ef": collection_metadata.get("hnsw:construction_ef"),
                "search_ef": collection_metadata.get("hnsw:search_ef")
            }
        except Exception as e:
            result["errors"].append(f"Errore nel recupero dei parametri HNSW: {str(e)}")
        
        # Verifica schema metadati
        try:
            # Recupera un elemento per verificare lo schema
            peek = collection.peek(limit=1)
            if peek and peek["metadatas"] and len(peek["metadatas"]) > 0:
                metadata = peek["metadatas"][0]
                result["metadata_schema"] = {k: type(v).__name__ for k, v in metadata.items()}
                
                # Verifica campi obbligatori
                missing_fields = [field for field in REQUIRED_METADATA_FIELDS if field not in metadata]
                if missing_fields:
                    result["errors"].append(f"Campi metadati mancanti: {', '.join(missing_fields)}")
            else:
                result["errors"].append("Nessun documento trovato nella collection")
        except Exception as e:
            result["errors"].append(f"Errore nel recupero dello schema metadati: {str(e)}")
        
        # Esegui query di test
        try:
            vector = generate_random_query_vector()
            t0 = time.perf_counter()
            query_results = collection.query(
                query_embeddings=vector.tolist(),
                n_results=5
            )
            t_query = time.perf_counter() - t0
            result["query_time_ms"] = t_query * 1000
            
            # Verifica risultati
            if query_results and query_results["documents"] and len(query_results["documents"][0]) > 0:
                result["query_results_count"] = len(query_results["documents"][0])
                result["query_ok"] = True
            else:
                result["query_results_count"] = 0
                result["query_ok"] = False
                result["errors"].append("Nessun risultato dalla query di test")
        except Exception as e:
            result["errors"].append(f"Errore nella query di test: {str(e)}")
        
        # Verifica finale
        if not result["errors"]:
            result["status"] = "OK"
        
    except Exception as e:
        result["errors"].append(f"Errore generale: {str(e)}")
    
    return result

def check_faiss(index_type: str = "hnsw", persist_dir: str = None) -> Dict[str, Any]:
    """
    Verifica che FAISS sia correttamente configurato.
    
    Args:
        index_type: Tipo di indice (hnsw o flat)
        persist_dir: Directory di persistenza FAISS
    
    Returns:
        Dizionario con risultati del test
    """
    if not FAISS_AVAILABLE:
        return {"status": "FAIL", "error": "FAISS non disponibile"}
    
    index_name = FAISS_HNSW_INDEX if index_type == "hnsw" else FAISS_FLAT_INDEX
    backend_name = f"faiss_{index_type}"
    
    result = {
        "backend": backend_name,
        "status": "FAIL",
        "index": index_name,
        "errors": [],
        "metadata_schema": {},
        "query_time_ms": None
    }
    
    try:
        # Inizializza paths
        persist_dir = persist_dir or str(BENCH_DIR / "faiss")
        index_path = os.path.join(persist_dir, f"{index_name}.index")
        metadata_path = os.path.join(persist_dir, f"{index_name}_docmap.json")
        
        # Verifica esistenza file
        if not os.path.exists(index_path):
            result["errors"].append(f"File indice non trovato: {index_path}")
            return result
        
        if not os.path.exists(metadata_path):
            result["errors"].append(f"File metadati non trovato: {metadata_path}")
            return result
        
        result["index_exists"] = True
        result["metadata_exists"] = True
        
        # Carica indice
        try:
            index = faiss.read_index(index_path)
            result["index_type"] = type(index).__name__
            result["vector_dim"] = index.d
            result["vector_count"] = index.ntotal
            
            # Verifica parametri HNSW se applicabile
            if hasattr(index, "hnsw"):
                try:
                    result["hnsw_params"] = {}
                    if hasattr(index.hnsw, "M"):
                        result["hnsw_params"]["M"] = index.hnsw.M
                    if hasattr(index.hnsw, "efConstruction"):
                        result["hnsw_params"]["efConstruction"] = index.hnsw.efConstruction
                    if hasattr(index.hnsw, "efSearch"):
                        result["hnsw_params"]["efSearch"] = index.hnsw.efSearch
                except Exception as e:
                    result["errors"].append(f"Errore nel recupero dei parametri HNSW: {str(e)}")
        except Exception as e:
            result["errors"].append(f"Errore nel caricamento dell'indice: {str(e)}")
            return result
        
        # Carica metadati
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata_store = json.load(f)
            
            # Verifica formato metadati
            if isinstance(metadata_store, list) and len(metadata_store) > 0:
                # Formato lista di documenti
                first_doc = metadata_store[0]
                result["metadata_schema"] = {
                    "id": type(first_doc.get("id")).__name__,
                    "text": type(first_doc.get("text")).__name__,
                    "metadata": {k: type(v).__name__ for k, v in first_doc.get("metadata", {}).items()}
                }
                
                # Verifica campi obbligatori
                metadata = first_doc.get("metadata", {})
                missing_fields = [field for field in REQUIRED_METADATA_FIELDS if field not in metadata]
                if missing_fields:
                    result["errors"].append(f"Campi metadati mancanti: {', '.join(missing_fields)}")
            elif isinstance(metadata_store, dict):
                # Formato dizionario con chiavi separate
                if "metadatas" in metadata_store and len(metadata_store["metadatas"]) > 0:
                    first_meta = metadata_store["metadatas"][0]
                    result["metadata_schema"] = {k: type(v).__name__ for k, v in first_meta.items()}
                    
                    # Verifica campi obbligatori
                    missing_fields = [field for field in REQUIRED_METADATA_FIELDS if field not in first_meta]
                    if missing_fields:
                        result["errors"].append(f"Campi metadati mancanti: {', '.join(missing_fields)}")
                else:
                    result["errors"].append("Formato metadati non valido o vuoto")
            else:
                result["errors"].append("Formato metadati non riconosciuto")
        except Exception as e:
            result["errors"].append(f"Errore nel caricamento dei metadati: {str(e)}")
        
        # Esegui query di test
        try:
            vector = generate_random_query_vector(dim=index.d)
            t0 = time.perf_counter()
            D, I = index.search(vector, 5)
            t_query = time.perf_counter() - t0
            result["query_time_ms"] = t_query * 1000
            
            # Verifica risultati
            if len(I) > 0 and len(I[0]) > 0:
                result["query_results_count"] = len(I[0])
                result["query_ok"] = True
            else:
                result["query_results_count"] = 0
                result["query_ok"] = False
                result["errors"].append("Nessun risultato dalla query di test")
        except Exception as e:
            result["errors"].append(f"Errore nella query di test: {str(e)}")
        
        # Verifica finale
        if not result["errors"]:
            result["status"] = "OK"
        
    except Exception as e:
        result["errors"].append(f"Errore generale: {str(e)}")
    
    return result

def check_qdrant(host: str = "localhost", port: int = 6333) -> Dict[str, Any]:
    """
    Verifica che Qdrant sia correttamente configurato.
    
    Args:
        host: Host Qdrant
        port: Porta Qdrant
    
    Returns:
        Dizionario con risultati del test
    """
    if not QDRANT_AVAILABLE:
        return {"status": "FAIL", "error": "Qdrant client non disponibile"}
    
    result = {
        "backend": "qdrant",
        "status": "FAIL",
        "collection": QDRANT_COLLECTION,
        "errors": [],
        "metadata_schema": {},
        "query_time_ms": None
    }
    
    try:
        # Inizializza client
        client = QdrantClient(host=host, port=port)
        
        # Verifica esistenza collection
        try:
            collections = client.get_collections().collections
            collection_names = [c.name for c in collections]
            if QDRANT_COLLECTION not in collection_names:
                result["collection_exists"] = False
                result["errors"].append(f"Collection non trovata: {QDRANT_COLLECTION}")
                return result
            
            result["collection_exists"] = True
            
            # Recupera informazioni collection
            collection_info = client.get_collection(collection_name=QDRANT_COLLECTION)
            result["vector_dim"] = collection_info.config.params.vectors.size
            result["vector_count"] = collection_info.vectors_count
            
            # Verifica parametri HNSW
            if collection_info.config.hnsw_config:
                result["hnsw_params"] = {
                    "m": collection_info.config.hnsw_config.m,
                    "ef_construct": collection_info.config.hnsw_config.ef_construct,
                    "distance": collection_info.config.params.vectors.distance
                }
        except Exception as e:
            result["errors"].append(f"Errore nel recupero delle informazioni della collection: {str(e)}")
            return result
        
        # Verifica schema metadati
        try:
            # Recupera un elemento per verificare lo schema
            points = client.scroll(
                collection_name=QDRANT_COLLECTION,
                limit=1,
                with_payload=True,
                with_vectors=False
            )[0]
            
            if points and len(points) > 0:
                payload = points[0].payload
                result["metadata_schema"] = {k: type(v).__name__ for k, v in payload.items()}
                
                # Verifica campi obbligatori
                missing_fields = [field for field in REQUIRED_METADATA_FIELDS if field not in payload]
                if missing_fields:
                    result["errors"].append(f"Campi metadati mancanti: {', '.join(missing_fields)}")
            else:
                result["errors"].append("Nessun documento trovato nella collection")
        except Exception as e:
            result["errors"].append(f"Errore nel recupero dello schema metadati: {str(e)}")
        
        # Esegui query di test
        try:
            vector = generate_random_query_vector(dim=result["vector_dim"])
            t0 = time.perf_counter()
            search_results = client.search(
                collection_name=QDRANT_COLLECTION,
                query_vector=vector[0].tolist(),
                limit=5,
                search_params=SearchParams(hnsw_ef=64)
            )
            t_query = time.perf_counter() - t0
            result["query_time_ms"] = t_query * 1000
            
            # Verifica risultati
            if search_results and len(search_results) > 0:
                result["query_results_count"] = len(search_results)
                result["query_ok"] = True
            else:
                result["query_results_count"] = 0
                result["query_ok"] = False
                result["errors"].append("Nessun risultato dalla query di test")
        except Exception as e:
            result["errors"].append(f"Errore nella query di test: {str(e)}")
        
        # Verifica finale
        if not result["errors"]:
            result["status"] = "OK"
        
    except Exception as e:
        result["errors"].append(f"Errore generale: {str(e)}")
    
    return result

def main():
    """Esegue tutti i controlli smoke."""
    parser = argparse.ArgumentParser(description="Smoke & schema check per backend vettoriali")
    parser.add_argument("--persist-root", type=str, default="bench_opt", help="Directory root per i dati persistenti")
    parser.add_argument("--backends", type=str, default="chroma,faiss_flat,faiss_hnsw,qdrant", 
                        help="Backend da verificare (separati da virgola)")
    
    args = parser.parse_args()
    
    # Aggiorna costanti globali se necessario
    global BENCH_DIR, SMOKE_VALIDATION_FILE
    if args.persist_root:
        BENCH_DIR = Path(args.persist_root)
        SMOKE_VALIDATION_FILE = BENCH_DIR / "smoke_validation.json"
    
    logger.info("=== SMOKE & SCHEMA CHECK ===")
    logger.info(f"Backend: {args.backends}")
    
    results = {
        "timestamp": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "backends": {}
    }
    
    backends = [b.strip() for b in args.backends.split(",")]
    
    # Chroma
    if "chroma" in backends:
        logger.info("Verifica ChromaDB...")
        chroma_result = check_chroma(persist_dir=str(BENCH_DIR / "chroma"))
        results["backends"]["chroma"] = chroma_result
        logger.info(f"ChromaDB: {chroma_result['status']}")
        if chroma_result["status"] == "FAIL":
            for error in chroma_result["errors"]:
                logger.error(f"  - {error}")
    
    # FAISS Flat
    if "faiss_flat" in backends:
        logger.info("Verifica FAISS Flat...")
        faiss_flat_result = check_faiss(index_type="flat", persist_dir=str(BENCH_DIR / "faiss"))
        results["backends"]["faiss_flat"] = faiss_flat_result
        logger.info(f"FAISS Flat: {faiss_flat_result['status']}")
        if faiss_flat_result["status"] == "FAIL":
            for error in faiss_flat_result["errors"]:
                logger.error(f"  - {error}")
    
    # FAISS HNSW
    if "faiss_hnsw" in backends:
        logger.info("Verifica FAISS HNSW...")
        faiss_hnsw_result = check_faiss(index_type="hnsw", persist_dir=str(BENCH_DIR / "faiss"))
        results["backends"]["faiss_hnsw"] = faiss_hnsw_result
        logger.info(f"FAISS HNSW: {faiss_hnsw_result['status']}")
        if faiss_hnsw_result["status"] == "FAIL":
            for error in faiss_hnsw_result["errors"]:
                logger.error(f"  - {error}")
    
    # Qdrant
    if "qdrant" in backends:
        logger.info("Verifica Qdrant...")
        qdrant_result = check_qdrant()
        results["backends"]["qdrant"] = qdrant_result
        logger.info(f"Qdrant: {qdrant_result['status']}")
        if qdrant_result["status"] == "FAIL":
            for error in qdrant_result["errors"]:
                logger.error(f"  - {error}")
    
    # Salva risultati
    with open(SMOKE_VALIDATION_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    
    logger.info(f"Risultati salvati in {SMOKE_VALIDATION_FILE}")
    
    # Verifica finale
    all_ok = all(result["status"] == "OK" for result in results["backends"].values())
    logger.info(f"Stato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())