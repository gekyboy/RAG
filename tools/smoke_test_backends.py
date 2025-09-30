#!/usr/bin/env python3
"""
Smoke test per i backend vettoriali: Chroma, FAISS (Flat e HNSW), Qdrant
- Testa la creazione di indici, inserimento e ricerca
- Usa dati reali dal corpus
- Verifica coerenza dimensioni, conteggi e persistenza
"""

import os
import sys
import json
import time
import uuid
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
TEST_SIZE = 10  # Numero di documenti per i test
SMOKE_DIR = Path("smoke_test")
CHROMA_DIR = SMOKE_DIR / "chroma"
FAISS_DIR = SMOKE_DIR / "faiss"

# Crea directory se non esistono
SMOKE_DIR.mkdir(exist_ok=True)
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
    
    # Calcola embeddings per tutti i documenti in una volta
    embeddings_array = embedder.encode_docs(texts)
    
    # Gli embedding sono già normalizzati dalla funzione encode_docs
    print(f"Dati caricati: {len(ids)} documenti, dimensione vettori: {embeddings_array.shape[1]}")
    return ids, texts, metadatas, embeddings_array

def test_chroma() -> Tuple[bool, Dict]:
    """Testa ChromaDB."""
    if not CHROMA_AVAILABLE:
        return False, {"error": "ChromaDB non disponibile"}
    
    print("\n=== TEST CHROMA ===")
    collection_name = "smoke_test_collection"
    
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
        t0 = time.perf_counter()
        collection.add(
            ids=ids,
            documents=texts,
            metadatas=flat_metadatas,
            embeddings=embeddings.tolist()
        )
        t_upsert = time.perf_counter() - t0
        
        # Query
        t0 = time.perf_counter()
        query_results = collection.query(
            query_embeddings=[embeddings[0].tolist()],
            n_results=1
        )
        t_query = time.perf_counter() - t0
        
        # Verifica risultati
        result_ids = query_results.get("ids", [[]])[0]
        result_scores = query_results.get("distances", [[]])[0]
        
        # Calcola dimensione su disco
        size_mb = sum(f.stat().st_size for f in CHROMA_DIR.glob('**/*') if f.is_file()) / (1024 * 1024)
        
        results = {
            "status": "OK",
            "vec_dim": vec_dim,
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb,
            "top1_id": result_ids[0] if result_ids else None,
            "top1_score": result_scores[0] if result_scores else None
        }
        
        print(f"CHROMA_SMOKE=OK")
        print(f"  vec_dim: {vec_dim}")
        print(f"  n_vectors: {len(ids)}")
        print(f"  size_disk_mb: {size_mb:.2f}")
        print(f"  top1_id: {results['top1_id']}")
        print(f"  top1_score: {results['top1_score']}")
        
        return True, results
    
    except Exception as e:
        print(f"CHROMA_SMOKE=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def test_faiss_flat() -> Tuple[bool, Dict]:
    """Testa FAISS Flat."""
    if not FAISS_AVAILABLE:
        return False, {"error": "FAISS non disponibile"}
    
    print("\n=== TEST FAISS FLAT ===")
    index_path = FAISS_DIR / "smoke_test_flat.index"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Crea indice
        index = faiss.IndexFlatIP(vec_dim)  # Inner product (vettori normalizzati = cosine)
        
        # Aggiungi documenti
        t0 = time.perf_counter()
        index.add(embeddings)
        t_upsert = time.perf_counter() - t0
        
        # Query
        t0 = time.perf_counter()
        D, I = index.search(embeddings[0:1], 1)
        t_query = time.perf_counter() - t0
        
        # Salva indice
        faiss.write_index(index, str(index_path))
        
        # Ricarica indice
        loaded_index = faiss.read_index(str(index_path))
        D2, I2 = loaded_index.search(embeddings[0:1], 1)
        
        # Verifica coerenza
        reload_consistent = (I[0, 0] == I2[0, 0])
        
        # Calcola dimensione su disco
        size_mb = index_path.stat().st_size / (1024 * 1024)
        
        results = {
            "status": "OK",
            "vec_dim": vec_dim,
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb,
            "top1_idx": int(I[0, 0]),
            "top1_score": float(D[0, 0]),
            "reload_consistent": reload_consistent
        }
        
        print(f"FAISS_FLAT_SMOKE=OK")
        print(f"  vec_dim: {vec_dim}")
        print(f"  n_vectors: {len(ids)}")
        print(f"  size_disk_mb: {size_mb:.2f}")
        print(f"  top1_idx: {results['top1_idx']} (id: {ids[results['top1_idx']] if results['top1_idx'] < len(ids) else 'N/A'})")
        print(f"  top1_score: {results['top1_score']}")
        print(f"  reload_consistent: {reload_consistent}")
        
        return True, results
    
    except Exception as e:
        print(f"FAISS_FLAT_SMOKE=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def test_faiss_hnsw() -> Tuple[bool, Dict]:
    """Testa FAISS HNSW."""
    if not FAISS_AVAILABLE:
        return False, {"error": "FAISS non disponibile"}
    
    print("\n=== TEST FAISS HNSW ===")
    index_path = FAISS_DIR / "smoke_test_hnsw.index"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Crea indice HNSW
        index = faiss.IndexHNSWFlat(vec_dim, 32)  # M=32
        index.hnsw.efConstruction = 200
        index.hnsw.efSearch = 64
        
        # Aggiungi documenti
        t0 = time.perf_counter()
        index.add(embeddings)
        t_upsert = time.perf_counter() - t0
        
        # Query
        t0 = time.perf_counter()
        D, I = index.search(embeddings[0:1], 1)
        t_query = time.perf_counter() - t0
        
        # Salva indice
        faiss.write_index(index, str(index_path))
        
        # Ricarica indice
        loaded_index = faiss.read_index(str(index_path))
        D2, I2 = loaded_index.search(embeddings[0:1], 1)
        
        # Verifica coerenza
        reload_consistent = (I[0, 0] == I2[0, 0])
        
        # Calcola dimensione su disco
        size_mb = index_path.stat().st_size / (1024 * 1024)
        
        results = {
            "status": "OK",
            "vec_dim": vec_dim,
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": size_mb,
            "top1_idx": int(I[0, 0]),
            "top1_score": float(D[0, 0]),
            "reload_consistent": reload_consistent
        }
        
        print(f"FAISS_HNSW_SMOKE=OK")
        print(f"  vec_dim: {vec_dim}")
        print(f"  n_vectors: {len(ids)}")
        print(f"  size_disk_mb: {size_mb:.2f}")
        print(f"  top1_idx: {results['top1_idx']} (id: {ids[results['top1_idx']] if results['top1_idx'] < len(ids) else 'N/A'})")
        print(f"  top1_score: {results['top1_score']}")
        print(f"  reload_consistent: {reload_consistent}")
        
        return True, results
    
    except Exception as e:
        print(f"FAISS_HNSW_SMOKE=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def test_qdrant() -> Tuple[bool, Dict]:
    """Testa Qdrant."""
    if not QDRANT_AVAILABLE:
        return False, {"error": "Qdrant client non disponibile"}
    
    print("\n=== TEST QDRANT ===")
    collection_name = "smoke_test_collection"
    
    try:
        # Carica dati
        ids, texts, metadatas, embeddings = load_test_data()
        vec_dim = embeddings.shape[1]
        
        # Inizializza client
        client = QdrantClient(url="http://localhost", port=6333)
        
        # Verifica healthcheck
        try:
            # Usa il metodo healthz direttamente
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
        t0 = time.perf_counter()
        client.upsert(collection_name=collection_name, points=points)
        t_upsert = time.perf_counter() - t0
        
        # Query
        t0 = time.perf_counter()
        search_results = client.search(
            collection_name=collection_name,
            query_vector=embeddings[0].astype(float).tolist(),
            limit=1
        )
        t_query = time.perf_counter() - t0
        
        # Verifica risultati
        result = search_results[0] if search_results else None
        
        results = {
            "status": "OK",
            "vec_dim": vec_dim,
            "n_vectors": len(ids),
            "t_upsert_s": t_upsert,
            "t_query_s": t_query,
            "size_disk_mb": "N/A",  # Non accessibile direttamente
            "top1_id": str(result.id) if result else None,
            "top1_score": float(result.score) if result else None,
            "doc_id_in_payload": result.payload.get("doc_id") if result and result.payload else None
        }
        
        print(f"QDRANT_SMOKE=OK")
        print(f"  vec_dim: {vec_dim}")
        print(f"  n_vectors: {len(ids)}")
        print(f"  size_disk_mb: N/A (Docker)")
        print(f"  top1_id: {results['top1_id']}")
        print(f"  top1_score: {results['top1_score']}")
        print(f"  doc_id_in_payload: {results['doc_id_in_payload']}")
        
        return True, results
    
    except Exception as e:
        print(f"QDRANT_SMOKE=FAIL")
        print(f"  Errore: {str(e)}")
        return False, {"error": str(e)}

def main():
    """Esegue tutti i test e genera report."""
    print("=== SMOKE TEST BACKEND VETTORIALI ===")
    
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
    chroma_ok, chroma_results = test_chroma()
    results["backends"]["chroma"] = chroma_results
    
    # Test FAISS Flat
    faiss_flat_ok, faiss_flat_results = test_faiss_flat()
    results["backends"]["faiss_flat"] = faiss_flat_results
    
    # Test FAISS HNSW
    faiss_hnsw_ok, faiss_hnsw_results = test_faiss_hnsw()
    results["backends"]["faiss_hnsw"] = faiss_hnsw_results
    
    # Test Qdrant
    qdrant_ok, qdrant_results = test_qdrant()
    results["backends"]["qdrant"] = qdrant_results
    
    # Genera report
    print("\n=== SMOKE_SUMMARY ===")
    print(f"{'Backend':<12} | {'OK/FAIL':<7} | {'vec_dim':<7} | {'n_vectors':<9} | {'size_disk_mb':<12} | {'Note'}")
    print("-" * 80)
    
    def print_row(backend, status, vec_dim, n_vectors, size_disk_mb, note=""):
        print(f"{backend:<12} | {status:<7} | {vec_dim:<7} | {n_vectors:<9} | {size_disk_mb:<12} | {note}")
    
    print_row(
        "chroma", 
        "OK" if chroma_ok else "FAIL",
        chroma_results.get("vec_dim", "N/A"),
        chroma_results.get("n_vectors", "N/A"),
        f"{chroma_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(chroma_results.get('size_disk_mb'), (int, float)) else "N/A",
        chroma_results.get("error", "")
    )
    
    print_row(
        "faiss_flat", 
        "OK" if faiss_flat_ok else "FAIL",
        faiss_flat_results.get("vec_dim", "N/A"),
        faiss_flat_results.get("n_vectors", "N/A"),
        f"{faiss_flat_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(faiss_flat_results.get('size_disk_mb'), (int, float)) else "N/A",
        faiss_flat_results.get("error", "")
    )
    
    print_row(
        "faiss_hnsw", 
        "OK" if faiss_hnsw_ok else "FAIL",
        faiss_hnsw_results.get("vec_dim", "N/A"),
        faiss_hnsw_results.get("n_vectors", "N/A"),
        f"{faiss_hnsw_results.get('size_disk_mb', 'N/A'):.2f}" if isinstance(faiss_hnsw_results.get('size_disk_mb'), (int, float)) else "N/A",
        faiss_hnsw_results.get("error", "")
    )
    
    print_row(
        "qdrant", 
        "OK" if qdrant_ok else "FAIL",
        qdrant_results.get("vec_dim", "N/A"),
        qdrant_results.get("n_vectors", "N/A"),
        qdrant_results.get("size_disk_mb", "N/A"),
        qdrant_results.get("error", "")
    )
    
    # Rendi i risultati serializzabili JSON
    serializable_results = make_json_serializable(results)
    
    # Salva risultati
    with open(SMOKE_DIR / "smoke_results.json", "w") as f:
        json.dump(serializable_results, f, indent=2)
    
    print(f"\nRisultati salvati in {SMOKE_DIR / 'smoke_results.json'}")
    
    # Verifica se tutti i test sono passati
    all_ok = chroma_ok and faiss_flat_ok and faiss_hnsw_ok and qdrant_ok
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
