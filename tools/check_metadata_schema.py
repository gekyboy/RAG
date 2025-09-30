#!/usr/bin/env python3
"""
Verifica l'allineamento dello schema dei metadati tra i diversi backend vettoriali.
Schema uniforme richiesto: {source, title, page, section, doc_id}
"""

import os
import sys
import json
import time
import numpy as np
import requests
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid5, NAMESPACE_URL

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    print("AVVISO: FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
    from qdrant_client.http.models import Distance, VectorParams, HnswConfigDiff
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    print("AVVISO: Qdrant client non disponibile. Installa: `pip install qdrant-client`.")

try:
    import chromadb
    from chromadb.config import Settings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    print("AVVISO: ChromaDB non disponibile. Installa: `pip install chromadb`.")

# Costanti
TEST_SIZE = 3  # Numero di documenti per i test
SCHEMA_DIR = Path("schema_test")
CHROMA_DIR = SCHEMA_DIR / "chroma"
FAISS_DIR = SCHEMA_DIR / "faiss"
REQUIRED_KEYS = ["source", "title", "page", "section", "doc_id"]

# Crea directory se non esistono
SCHEMA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)
FAISS_DIR.mkdir(exist_ok=True)

def normalize_vector(vector: np.ndarray) -> np.ndarray:
    """Normalizza un vettore (L2)."""
    norm = np.linalg.norm(vector)
    if norm > 0:
        return vector / norm
    return vector

def load_test_data() -> Tuple[List[str], List[str], List[Dict], List[np.ndarray]]:
    """Carica i primi TEST_SIZE documenti dal corpus e calcola gli embedding."""
    print(f"Caricamento dati di test ({TEST_SIZE} documenti)...")
    
    # Carica configurazione e corpus
    cfg = load_config('fast')
    corpus_path = cfg.paths.get("corpus_jsonl")
    
    # Carica i primi TEST_SIZE documenti
    ids = []
    texts = []
    metadatas = []
    
    with open(corpus_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            if i >= TEST_SIZE:
                break
            
            doc = json.loads(line)
            doc_id = doc.get("id", f"doc_{i}")
            text = doc.get("text", "")
            metadata = {
                "source": doc.get("source", ""),
                "title": doc.get("title", ""),
                "page": doc.get("page", 0),
                "section": doc.get("section", ""),
                "doc_id": doc_id
            }
            
            ids.append(doc_id)
            texts.append(text)
            metadatas.append(metadata)
    
    # Calcola embedding
    embedder = Embedder(cfg.embedding, cfg.ollama)
    embeddings_array = embedder.encode_docs(texts)
    
    print(f"Dati caricati: {len(ids)} documenti, dimensione vettori: {embeddings_array.shape[1]}")
    return ids, texts, metadatas, embeddings_array

def check_chroma() -> Tuple[bool, Dict]:
    """Verifica lo schema dei metadati in ChromaDB."""
    if not CHROMA_AVAILABLE:
        return False, {"error": "ChromaDB non disponibile"}
    
    print("\n=== SCHEMA CHROMA ===")
    collection_name = "schema_test_collection"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Appiattisci i metadati per Chroma
        flat_metadatas = []
        for meta in metadatas:
            flat_meta = {}
            for k, v in meta.items():
                if isinstance(v, dict):
                    for sub_k, sub_v in v.items():
                        flat_meta[f"{k}_{sub_k}"] = sub_v
                else:
                    flat_meta[k] = v
            flat_metadatas.append(flat_meta)
        
        # Inizializza client
        settings = Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(CHROMA_DIR), settings=settings)
        
        # Elimina collection se esiste
        existing = {c.name for c in client.list_collections()}
        if collection_name in existing:
            client.delete_collection(collection_name)
        
        # Crea collection
        collection = client.create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        # Aggiungi documenti
        collection.add(
            ids=ids,
            documents=texts,
            metadatas=flat_metadatas,
            embeddings=embeddings.tolist()
        )
        
        # Query
        query_results = collection.query(
            query_embeddings=[embeddings[0].tolist()],
            n_results=3,
            include=["metadatas", "documents", "distances"]
        )
        
        # Verifica schema metadati
        result_metadatas = query_results.get("metadatas", [[]])[0]
        result_ids = query_results.get("ids", [[]])[0]
        
        # Verifica presenza chiavi richieste
        missing_keys = []
        for key in REQUIRED_KEYS:
            if not all(key in meta for meta in result_metadatas):
                missing_keys.append(key)
        
        # Stampa risultati
        print(f"Top-3 risultati:")
        for i, (result_id, meta) in enumerate(zip(result_ids, result_metadatas)):
            print(f"  {i+1}. ID: {result_id}")
            print(f"     Metadati: {meta}")
        
        status = "OK" if not missing_keys else "FAIL"
        print(f"CHROMA_SCHEMA={status}")
        if missing_keys:
            print(f"  Chiavi mancanti: {missing_keys}")
        
        return not bool(missing_keys), {
            "status": status,
            "missing_keys": missing_keys,
            "sample_metadata": result_metadatas[0] if result_metadatas else {}
        }
    
    except Exception as e:
        print(f"CHROMA_SCHEMA=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def check_faiss() -> Tuple[bool, Dict]:
    """Verifica lo schema dei metadati in FAISS."""
    if not FAISS_AVAILABLE:
        return False, {"error": "FAISS non disponibile"}
    
    print("\n=== SCHEMA FAISS ===")
    index_path = FAISS_DIR / "schema_test.index"
    metadata_path = FAISS_DIR / "schema_test_metadata.json"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Crea indice
        index = faiss.IndexFlatIP(vec_dim)
        index.add(embeddings)
        
        # Salva metadati separatamente
        metadata_store = {
            "ids": ids,
            "texts": texts,
            "metadatas": metadatas
        }
        with open(metadata_path, "w") as f:
            json.dump(metadata_store, f)
        
        # Salva indice
        faiss.write_index(index, str(index_path))
        
        # Query
        D, I = index.search(embeddings[0:1], 3)
        
        # Carica metadati
        with open(metadata_path, "r") as f:
            loaded_metadata = json.load(f)
        
        # Verifica schema metadati
        result_metadatas = [loaded_metadata["metadatas"][int(i)] for i in I[0] if 0 <= int(i) < len(loaded_metadata["metadatas"])]
        result_ids = [loaded_metadata["ids"][int(i)] for i in I[0] if 0 <= int(i) < len(loaded_metadata["ids"])]
        
        # Verifica presenza chiavi richieste
        missing_keys = []
        for key in REQUIRED_KEYS:
            if not all(key in meta for meta in result_metadatas):
                missing_keys.append(key)
        
        # Stampa risultati
        print(f"Top-3 risultati:")
        for i, (result_id, meta) in enumerate(zip(result_ids, result_metadatas)):
            print(f"  {i+1}. ID: {result_id}")
            print(f"     Metadati: {meta}")
        
        status = "OK" if not missing_keys else "FAIL"
        print(f"FAISS_SCHEMA={status}")
        if missing_keys:
            print(f"  Chiavi mancanti: {missing_keys}")
        
        return not bool(missing_keys), {
            "status": status,
            "missing_keys": missing_keys,
            "sample_metadata": result_metadatas[0] if result_metadatas else {}
        }
    
    except Exception as e:
        print(f"FAISS_SCHEMA=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def check_qdrant() -> Tuple[bool, Dict]:
    """Verifica lo schema dei metadati in Qdrant."""
    if not QDRANT_AVAILABLE:
        return False, {"error": "Qdrant client non disponibile"}
    
    print("\n=== SCHEMA QDRANT ===")
    collection_name = "schema_test_collection"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Inizializza client
        client = QdrantClient(url="http://localhost", port=6333)
        
        # Verifica healthcheck
        try:
            response = requests.get("http://localhost:6333/healthz")
            if response.status_code != 200 or "healthz check passed" not in response.text:
                raise ValueError(f"Qdrant healthcheck fallito: {response.text}")
        except Exception as e:
            raise ValueError(f"Errore durante healthcheck Qdrant: {str(e)}")
        
        # Elimina collection se esiste
        try:
            client.delete_collection(collection_name=collection_name)
        except Exception:
            pass
        
        # Crea collection
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=vec_dim,
                distance=Distance.COSINE,
                hnsw_config=HnswConfigDiff(
                    m=16,
                    ef_construct=200,
                )
            )
        )
        
        # Prepara punti con UUID deterministici
        points = []
        for i, doc_id in enumerate(ids):
            # Crea UUID deterministico da doc_id
            qid = str(uuid5(NAMESPACE_URL, str(doc_id)))
            
            payload = {"text": texts[i]}
            payload.update(metadatas[i])
            
            points.append({
                "id": qid,
                "vector": embeddings[i].astype(float).tolist(),
                "payload": payload
            })
        
        # Aggiungi documenti
        client.upsert(collection_name=collection_name, points=points)
        
        # Query
        search_results = client.search(
            collection_name=collection_name,
            query_vector=embeddings[0].astype(float).tolist(),
            limit=3
        )
        
        # Verifica schema metadati
        result_metadatas = [r.payload for r in search_results if r.payload]
        result_ids = [str(r.id) for r in search_results]
        
        # Verifica presenza chiavi richieste
        missing_keys = []
        for key in REQUIRED_KEYS:
            if not all(key in meta for meta in result_metadatas):
                missing_keys.append(key)
        
        # Stampa risultati
        print(f"Top-3 risultati:")
        for i, (result_id, meta) in enumerate(zip(result_ids, result_metadatas)):
            print(f"  {i+1}. ID: {result_id}")
            print(f"     Metadati: {meta}")
        
        status = "OK" if not missing_keys else "FAIL"
        print(f"QDRANT_SCHEMA={status}")
        if missing_keys:
            print(f"  Chiavi mancanti: {missing_keys}")
        
        return not bool(missing_keys), {
            "status": status,
            "missing_keys": missing_keys,
            "sample_metadata": result_metadatas[0] if result_metadatas else {}
        }
    
    except Exception as e:
        print(f"QDRANT_SCHEMA=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def main():
    """Esegue tutti i test e genera report."""
    print("=== VERIFICA SCHEMA METADATI ===")
    
    results = {
        "timestamp": time.time(),
        "backends": {}
    }
    
    # Funzione per rendere serializzabile il dizionario
    def make_json_serializable(obj):
        if isinstance(obj, dict):
            return {k: make_json_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [make_json_serializable(item) for item in obj]
        elif isinstance(obj, (bool, int, float, str, type(None))):
            return obj
        else:
            return str(obj)
    
    # Test Chroma
    chroma_ok, chroma_results = check_chroma()
    results["backends"]["chroma"] = chroma_results
    
    # Test FAISS
    faiss_ok, faiss_results = check_faiss()
    results["backends"]["faiss"] = faiss_results
    
    # Test Qdrant
    qdrant_ok, qdrant_results = check_qdrant()
    results["backends"]["qdrant"] = qdrant_results
    
    # Genera report
    print("\n=== SCHEMA_SUMMARY ===")
    print(f"{'Backend':<12} | {'OK/FAIL':<7} | {'Chiavi mancanti'}")
    print("-" * 60)
    
    def print_row(backend, status, missing_keys):
        print(f"{backend:<12} | {status:<7} | {', '.join(missing_keys) if missing_keys else 'Nessuna'}")
    
    print_row(
        "chroma", 
        "OK" if chroma_ok else "FAIL",
        chroma_results.get("missing_keys", [])
    )
    
    print_row(
        "faiss", 
        "OK" if faiss_ok else "FAIL",
        faiss_results.get("missing_keys", [])
    )
    
    print_row(
        "qdrant", 
        "OK" if qdrant_ok else "FAIL",
        qdrant_results.get("missing_keys", [])
    )
    
    # Rendi i risultati serializzabili JSON
    serializable_results = make_json_serializable(results)
    
    # Salva risultati
    with open(SCHEMA_DIR / "schema_results.json", "w") as f:
        json.dump(serializable_results, f, indent=2)
    
    print(f"\nRisultati salvati in {SCHEMA_DIR / 'schema_results.json'}")
    
    # Verifica se tutti i test sono passati
    all_ok = chroma_ok and faiss_ok and qdrant_ok
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
