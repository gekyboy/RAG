#!/usr/bin/env python3
"""
QA con citazioni per tutti i backend.
Esegue le domande di test su tutti i backend e genera risposte con citazioni.
"""

import os
import sys
import json
import time
import re
import csv
import numpy as np
import requests
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional, Set
from uuid import uuid5, NAMESPACE_URL

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.reranker import Reranker

# Dipendenze opzionali
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    print("AVVISO: FAISS non disponibile. Installa: `pip install faiss-cpu` (o `faiss-gpu`).")

try:
    from qdrant_client import QdrantClient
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
BENCH_DIR = Path("bench")
BENCH_DIR.mkdir(exist_ok=True)
FAISS_DIR = BENCH_DIR / "faiss"
QA_DIR = BENCH_DIR / "qa"
QA_DIR.mkdir(exist_ok=True)
RETRIEVAL_RESULTS_CSV = QA_DIR / "retrieval_results.csv"
RETRIEVAL_SUMMARY_CSV = QA_DIR / "retrieval_summary.csv"
QA_EVAL_JSON = QA_DIR / "qa_eval.json"

# Crea directory per ogni backend
CHROMA_QA_DIR = BENCH_DIR / "qa_chroma"
CHROMA_QA_DIR.mkdir(exist_ok=True)
FAISS_QA_DIR = BENCH_DIR / "qa_faiss"
FAISS_QA_DIR.mkdir(exist_ok=True)
QDRANT_QA_DIR = BENCH_DIR / "qa_qdrant"
QDRANT_QA_DIR.mkdir(exist_ok=True)

# Collezioni/indici
CHROMA_COLLECTION = "bench_full_m3_chroma"
FAISS_HNSW_INDEX = "full_m3_faiss_hnsw"
QDRANT_COLLECTION = "full_m3_qdrant"

# Parametri
TOP_K = 50
RERANK_TOP_K = 8
LLM_MODEL = "llama3.1:8b-instruct-q4_K_M"

# Sistema prompt
SYSTEM_PROMPT = """
Sei un assistente tecnico. Usa SOLO informazioni presenti nei documenti forniti. 
Cita SEMPRE le fonti nel formato (NOME_FILE_PDF_COMPLETO, p.X) usando metadata.source_file e metadata.page.
Se non trovi la pagina usa p.? ma non omettere il nome file. 
Non inventare. Se l'informazione non è presente, dillo esplicitamente.
Rispondi in italiano, conciso e preciso.
"""

def load_qa_suite() -> Dict[str, Any]:
    """Carica la suite di domande QA."""
    qa_suite_path = Path("tests") / "qa_il_suite.json"
    if not qa_suite_path.exists():
        print(f"ERRORE: Suite di domande QA non trovata: {qa_suite_path}")
        return {}
    
    with open(qa_suite_path, "r", encoding="utf-8") as f:
        return json.load(f)

def get_query_embedding(cfg, query: str) -> np.ndarray:
    """Calcola l'embedding per una query."""
    embedder = Embedder(cfg.embedding, cfg.ollama)
    return embedder.encode_query(query)

def search_chroma(cfg, query: str, query_embedding: np.ndarray) -> Tuple[List[Dict], float]:
    """Esegue la ricerca in ChromaDB."""
    if not CHROMA_AVAILABLE:
        return [], 0.0
    
    try:
        # Inizializza client
        settings = Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(BENCH_DIR / "chroma"), settings=settings)
        
        # Ottieni collection
        collection = client.get_collection(name=CHROMA_COLLECTION)
        
        # Query
        t0 = time.perf_counter()
        query_results = collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=TOP_K,
            include=["metadatas", "documents", "distances"]
        )
        t_dense = time.perf_counter() - t0
        
        # Estrai risultati
        result_ids = query_results.get("ids", [[]])[0]
        result_texts = query_results.get("documents", [[]])[0]
        result_scores = query_results.get("distances", [[]])[0]
        result_metadatas = query_results.get("metadatas", [[]])[0]
        
        # Prepara risultati
        results = []
        for i, (doc_id, text, score, metadata) in enumerate(zip(result_ids, result_texts, result_scores, result_metadatas)):
            results.append({
                "id": doc_id,
                "text": text,
                "score": score,
                "metadata": metadata
            })
        
        return results, t_dense
    
    except Exception as e:
        print(f"ERRORE durante la ricerca in ChromaDB: {str(e)}")
        return [], 0.0

def search_faiss_hnsw(query: str, query_embedding: np.ndarray) -> Tuple[List[Dict], float]:
    """Esegue la ricerca in FAISS HNSW."""
    if not FAISS_AVAILABLE:
        return [], 0.0
    
    try:
        index_path = FAISS_DIR / f"{FAISS_HNSW_INDEX}.index"
        metadata_path = FAISS_DIR / f"{FAISS_HNSW_INDEX}_docmap.json"
        
        # Carica indice
        index = faiss.read_index(str(index_path))
        
        # Carica metadati
        with open(metadata_path, "r") as f:
            metadata_store = json.load(f)
        
        ids = metadata_store["ids"]
        texts = metadata_store["texts"]
        metadatas = metadata_store["metadatas"]
        
        # Query
        t0 = time.perf_counter()
        D, I = index.search(query_embedding.reshape(1, -1), TOP_K)
        t_dense = time.perf_counter() - t0
        
        # Prepara risultati
        results = []
        for i, (idx, score) in enumerate(zip(I[0], D[0])):
            if 0 <= idx < len(ids):
                results.append({
                    "id": ids[idx],
                    "text": texts[idx],
                    "score": float(score),
                    "metadata": metadatas[idx]
                })
        
        return results, t_dense
    
    except Exception as e:
        print(f"ERRORE durante la ricerca in FAISS HNSW: {str(e)}")
        return [], 0.0

def search_qdrant(query: str, query_embedding: np.ndarray) -> Tuple[List[Dict], float]:
    """Esegue la ricerca in Qdrant."""
    if not QDRANT_AVAILABLE:
        return [], 0.0
    
    try:
        # Inizializza client
        client = QdrantClient(url="http://localhost", port=6333)
        
        # Verifica healthcheck
        try:
            response = requests.get("http://localhost:6333/healthz")
            if response.status_code != 200 or "healthz check passed" not in response.text:
                raise ValueError(f"Qdrant healthcheck fallito: {response.text}")
        except Exception as e:
            raise ValueError(f"Errore durante healthcheck Qdrant: {str(e)}")
        
        # Query
        t0 = time.perf_counter()
        search_results = client.search(
            collection_name=QDRANT_COLLECTION,
            query_vector=query_embedding.astype(float).tolist(),
            limit=TOP_K
        )
        t_dense = time.perf_counter() - t0
        
        # Prepara risultati
        results = []
        for r in search_results:
            payload = r.payload or {}
            text = payload.pop("text", "")
            results.append({
                "id": str(r.id),
                "text": text,
                "score": float(r.score),
                "metadata": payload
            })
        
        return results, t_dense
    
    except Exception as e:
        print(f"ERRORE durante la ricerca in Qdrant: {str(e)}")
        return [], 0.0

def apply_reranking(cfg, query: str, results: List[Dict]) -> Tuple[List[Dict], float]:
    """Applica il reranking ai risultati."""
    if not results:
        return [], 0.0
    
    try:
        # Inizializza reranker
        reranker = Reranker(cfg.reranker, cfg.ollama)
        
        # Prepara input per reranker
        texts = [{"text": r["text"]} for r in results]
        
        # Rerank
        t0 = time.perf_counter()
        reranked = reranker.rerank(query, texts)
        t_rerank = time.perf_counter() - t0
        
        # Aggiorna scores
        for i, result in enumerate(results):
            if i < len(reranked):
                if isinstance(reranked[i], dict):
                    result["rerank_score"] = reranked[i].get("score_rerank", 0.0)
                else:
                    result["rerank_score"] = float(reranked[i])
        
        # Ordina per rerank_score
        results.sort(key=lambda x: x.get("rerank_score", 0.0), reverse=True)
        
        # Limita a RERANK_TOP_K
        results = results[:RERANK_TOP_K]
        
        return results, t_rerank
    
    except Exception as e:
        print(f"ERRORE durante il reranking: {str(e)}")
        return results[:RERANK_TOP_K], 0.0

def generate_answer(query: str, context_docs: List[Dict]) -> Tuple[str, float]:
    """Genera una risposta con l'LLM."""
    try:
        # Prepara il contesto
        context = "\n\n".join([f"[{doc.get('metadata', {}).get('source_file', 'Documento')} p.{doc.get('metadata', {}).get('page', '?')}] {doc['text']}" for doc in context_docs])
        
        # Prepara il prompt
        prompt = f"{SYSTEM_PROMPT}\n\nDomanda: {query}\n\nContesto:\n{context}\n\nRisposta:"
        
        # Chiama l'LLM
        t0 = time.perf_counter()
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": LLM_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "num_predict": 1024
                }
            },
            timeout=60
        )
        
        response.raise_for_status()
        result = response.json()
        answer = result.get("response", "")
        t_gen = time.perf_counter() - t0
        
        # Aggiungi sezione di citazioni usate
        citations = extract_citations(answer)
        if citations:
            answer += "\n\nCitazioni usate: " + "; ".join(citations)
        
        return answer, t_gen
    
    except Exception as e:
        print(f"ERRORE durante la generazione della risposta: {str(e)}")
        return f"Errore durante la generazione della risposta: {str(e)}", 0.0

def extract_citations(answer: str) -> List[str]:
    """Estrae le citazioni dalla risposta."""
    # Pattern per citazioni del tipo (NOME_FILE.pdf, p.X)
    pattern = r'\([^,)]+\.pdf,\s*p\.[0-9?]+\)'
    citations = re.findall(pattern, answer)
    # Rimuovi duplicati mantenendo l'ordine
    unique_citations = []
    for citation in citations:
        if citation not in unique_citations:
            unique_citations.append(citation)
    return unique_citations

def check_must_include(answer: str, must_include: List[str]) -> Tuple[bool, List[str]]:
    """Verifica se la risposta include tutti i termini richiesti."""
    missing = []
    for term in must_include:
        if term not in answer:
            missing.append(term)
    
    return len(missing) == 0, missing

def check_must_cite_pdfs(answer: str, must_cite_pdfs: List[str]) -> Tuple[bool, List[str]]:
    """Verifica se la risposta cita i PDF richiesti."""
    citations = extract_citations(answer)
    if not citations:
        return False, must_cite_pdfs
    
    # Estrai i nomi dei file dalle citazioni
    cited_files = []
    for citation in citations:
        match = re.search(r'\(([^,)]+\.pdf)', citation)
        if match:
            cited_files.append(match.group(1))
    
    # Verifica se almeno un pattern di must_cite_pdfs è soddisfatto
    matched = False
    for pattern in must_cite_pdfs:
        for cited_file in cited_files:
            if re.search(pattern, cited_file, re.IGNORECASE):
                matched = True
                break
        if matched:
            break
    
    if not matched:
        return False, must_cite_pdfs
    
    return True, []

def run_qa_pipeline(cfg, backend_name: str, search_func, question_data: Dict) -> Dict:
    """Esegue la pipeline completa di QA per una domanda su un backend."""
    qid = question_data["id"]
    query = question_data["question"]
    must_include = question_data.get("must_include", [])
    must_cite_pdfs = question_data.get("must_cite_pdfs", [])
    
    print(f"\n=== QA PIPELINE: {backend_name.upper()} - {qid} ===")
    print(f"Domanda: {query}")
    
    # Crea directory per le risposte
    output_dir = None
    if backend_name == "chroma":
        output_dir = CHROMA_QA_DIR
    elif backend_name == "faiss":
        output_dir = FAISS_QA_DIR
    elif backend_name == "qdrant":
        output_dir = QDRANT_QA_DIR
    
    if output_dir:
        output_dir.mkdir(exist_ok=True)
    
    # Calcola embedding della query
    query_embedding = get_query_embedding(cfg, query)
    
    # Warmup
    print("Warmup...")
    _, _ = search_func(query, query_embedding)
    
    # Dense search
    print("Ricerca densa...")
    dense_results, t_dense = search_func(query, query_embedding)
    
    if not dense_results:
        print("Nessun risultato trovato nella ricerca densa")
        return {
            "status": "FAIL",
            "error": "Nessun risultato trovato nella ricerca densa",
            "backend": backend_name,
            "qid": qid,
            "query": query,
            "t_dense_ms": 0,
            "t_rerank_ms": 0,
            "t_gen_ms": 0,
            "t_total_ms": 0,
            "has_all_terms": False,
            "missing_terms": must_include,
            "has_required_citations": False,
            "missing_citations": must_cite_pdfs
        }
    
    print(f"Trovati {len(dense_results)} risultati")
    
    # Rerank
    print("Reranking...")
    reranked_results, t_rerank = apply_reranking(cfg, query, dense_results)
    
    print(f"Top {len(reranked_results)} risultati dopo reranking:")
    for i, result in enumerate(reranked_results[:3]):
        source_file = result["metadata"].get("source_file", "Documento")
        page = result["metadata"].get("page", "?")
        print(f"  {i+1}. {source_file} p.{page} - Score: {result.get('rerank_score', 0.0):.4f}")
    
    # Genera risposta
    print("Generazione risposta...")
    answer, t_gen = generate_answer(query, reranked_results)
    
    # Salva risposta
    answer_file = output_dir / f"{qid}.md"
    with open(answer_file, "w", encoding="utf-8") as f:
        f.write(f"# {query}\n\n{answer}")
    
    print(f"Risposta salvata in: {answer_file}")
    
    # Verifica termini richiesti
    has_all_terms, missing_terms = check_must_include(answer, must_include)
    print(f"Include tutti i termini richiesti: {'Sì' if has_all_terms else 'No'}")
    if not has_all_terms:
        print(f"Termini mancanti: {missing_terms}")
    
    # Verifica citazioni richieste
    has_required_citations, missing_citations = check_must_cite_pdfs(answer, must_cite_pdfs)
    print(f"Include le citazioni richieste: {'Sì' if has_required_citations else 'No'}")
    if not has_required_citations:
        print(f"Citazioni mancanti: {missing_citations}")
    
    # Calcola tempo totale
    t_total = t_dense + t_rerank + t_gen
    
    # Estrai citazioni
    citations = extract_citations(answer)
    print(f"Citazioni trovate: {len(citations)}")
    
    # Prepara risultato
    result = {
        "status": "PASS" if has_all_terms and has_required_citations else "FAIL",
        "backend": backend_name,
        "qid": qid,
        "query": query,
        "t_dense_ms": t_dense * 1000,
        "t_rerank_ms": t_rerank * 1000,
        "t_gen_ms": t_gen * 1000,
        "t_total_ms": t_total * 1000,
        "has_all_terms": has_all_terms,
        "missing_terms": missing_terms,
        "has_required_citations": has_required_citations,
        "missing_citations": missing_citations,
        "n_citations": len(citations),
        "citations": citations,
        "answer_file": str(answer_file)
    }
    
    return result

def main():
    """Esegue il QA con citazioni su tutti i backend."""
    print("=== QA CON CITAZIONI ===")
    
    # Carica configurazione
    try:
        cfg = load_config('mid')
        print("Profilo 'mid' caricato correttamente")
    except Exception:
        # Fallback su 'fast' se 'mid' non esiste
        cfg = load_config('fast')
        print("AVVISO: Profilo 'mid' non trovato, fallback su 'fast'")
    
    # Carica suite di domande QA
    qa_suite = load_qa_suite()
    if not qa_suite:
        print("ERRORE: Suite di domande QA non caricata")
        return 1
    
    questions = qa_suite.get("tests", [])
    print(f"Caricate {len(questions)} domande di test")
    
    # Definisci backend e funzioni di ricerca
    backends = [
        ("chroma", lambda q, qe: search_chroma(cfg, q, qe)),
        ("faiss", search_faiss_hnsw),
        ("qdrant", search_qdrant)
    ]
    
    # Risultati per tutti i backend e domande
    results = {
        "timestamp": time.time(),
        "global": qa_suite.get("global", {}),
        "results": {}
    }
    
    # Esegui pipeline per ogni backend e domanda
    for backend_name, search_func in backends:
        results["results"][backend_name] = {}
        
        for question in questions:
            qid = question["id"]
            result = run_qa_pipeline(cfg, backend_name, search_func, question)
            results["results"][backend_name][qid] = result
    
    # Salva risultati in JSON
    with open(QA_EVAL_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # Salva risultati in CSV
    with open(RETRIEVAL_RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "backend", "qid", "status", "query", "t_dense_ms", "t_rerank_ms", "t_gen_ms", "t_total_ms",
            "has_all_terms", "has_required_citations", "n_citations"
        ])
        
        for backend_name in results["results"]:
            for qid, result in results["results"][backend_name].items():
                writer.writerow([
                    backend_name,
                    qid,
                    result["status"],
                    result["query"],
                    result["t_dense_ms"],
                    result["t_rerank_ms"],
                    result["t_gen_ms"],
                    result["t_total_ms"],
                    result["has_all_terms"],
                    result["has_required_citations"],
                    result["n_citations"]
                ])
    
    # Genera summary
    summary = {
        "backends": {},
        "questions": {}
    }
    
    for backend_name in results["results"]:
        pass_count = sum(1 for qid, result in results["results"][backend_name].items() if result["status"] == "PASS")
        total_count = len(results["results"][backend_name])
        summary["backends"][backend_name] = {
            "pass_count": pass_count,
            "total_count": total_count,
            "pass_rate": pass_count / total_count if total_count > 0 else 0
        }
    
    for question in questions:
        qid = question["id"]
        summary["questions"][qid] = {
            "pass_count": sum(1 for backend_name in results["results"] if results["results"][backend_name].get(qid, {}).get("status") == "PASS"),
            "total_count": len(backends)
        }
    
    # Salva summary in CSV
    with open(RETRIEVAL_SUMMARY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["backend", "pass_count", "total_count", "pass_rate"])
        
        for backend_name, stats in summary["backends"].items():
            writer.writerow([
                backend_name,
                stats["pass_count"],
                stats["total_count"],
                stats["pass_rate"]
            ])
    
    # Stampa risultati
    print("\n=== RISULTATI QA ===")
    print(f"{'Backend':<10} | {'Pass/Total':<10} | {'Pass Rate':<10}")
    print("-" * 40)
    
    for backend_name, stats in summary["backends"].items():
        print(f"{backend_name:<10} | {stats['pass_count']}/{stats['total_count']:<10} | {stats['pass_rate']*100:.1f}%")
    
    print(f"\nRisultati salvati in:")
    print(f"- {QA_EVAL_JSON}")
    print(f"- {RETRIEVAL_RESULTS_CSV}")
    print(f"- {RETRIEVAL_SUMMARY_CSV}")
    print(f"- {CHROMA_QA_DIR}")
    print(f"- {FAISS_QA_DIR}")
    print(f"- {QDRANT_QA_DIR}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
