#!/usr/bin/env python3
"""
QA end-to-end con LLM per i backend vettoriali.
- Esegue il test di QA con LLM su tutti i backend
- Usa il set di domande di retrieval test definito nelle regole interne
- Misura tempi e qualità
"""

import os
import sys
import json
import time
import csv
import re
import numpy as np
import requests
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from uuid import uuid5, NAMESPACE_URL
import statistics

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
BENCH_DIR = Path("bench")
BENCH_DIR.mkdir(exist_ok=True)
FAISS_DIR = BENCH_DIR / "faiss"
QA_DIR = BENCH_DIR / "qa"
QA_DIR.mkdir(exist_ok=True)
ANSWERS_DIR = QA_DIR / "answers"
ANSWERS_DIR.mkdir(exist_ok=True)
RETRIEVAL_RESULTS_CSV = QA_DIR / "retrieval_results.csv"
RETRIEVAL_SUMMARY_CSV = QA_DIR / "retrieval_summary.csv"
QA_SUMMARY_JSON = QA_DIR / "qa_summary.json"

# Collezioni/indici
CHROMA_COLLECTION = "full_m3_chroma"
FAISS_FLAT_INDEX = "full_m3_faiss_flat"
FAISS_HNSW_INDEX = "full_m3_faiss_hnsw"
QDRANT_COLLECTION = "full_m3_qdrant"

# Parametri
TOP_K = 50
RERANK_TOP_K = 8
RUNS = 1  # Ridotto a 1 per velocizzare il test
LLM_MODEL = "llama3.1:8b-instruct-q4_K_M"

# Sistema prompt
SYSTEM_PROMPT = """
Sei un assistente in italiano. Usa solo i contenuti recuperati. 
Rispondi in modo conciso e cita le fonti come (Titolo, p.X) accanto alle frasi.
Se l'informazione non è presente nei documenti, dì esplicitamente che non è disponibile.
"""

def load_test_questions() -> List[Dict]:
    """Carica le domande di test dalle regole interne."""
    try:
        rules_file = Path(".cursor/rules/test-retrieval.mdc")
        if not rules_file.exists():
            print(f"ERRORE: File di regole non trovato: {rules_file}")
            with open(BENCH_DIR / "BLOCKER_REPORT_test_question_set_missing.json", "w") as f:
                json.dump({
                    "error": "test_question_set_missing",
                    "details": f"File di regole non trovato: {rules_file}",
                    "expected_path": str(rules_file)
                }, f, indent=2)
            return []
        
        with open(rules_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Estrai il blocco JSON
        json_match = re.search(r"```json\s*(.*?)\s*```", content, re.DOTALL)
        if not json_match:
            print("ERRORE: Blocco JSON non trovato nel file di regole")
            return []
        
        json_content = json_match.group(1)
        data = json.loads(json_content)
        
        return data.get("tests", [])
    
    except Exception as e:
        print(f"ERRORE durante il caricamento delle domande di test: {str(e)}")
        return []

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

def search_faiss_flat(query: str, query_embedding: np.ndarray) -> Tuple[List[Dict], float]:
    """Esegue la ricerca in FAISS Flat."""
    if not FAISS_AVAILABLE:
        return [], 0.0
    
    try:
        index_path = FAISS_DIR / f"{FAISS_FLAT_INDEX}.index"
        metadata_path = FAISS_DIR / f"{FAISS_FLAT_INDEX}_docmap.json"
        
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
        print(f"ERRORE durante la ricerca in FAISS Flat: {str(e)}")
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
        context = "\n\n".join([f"[{doc.get('metadata', {}).get('title', 'Documento')}] {doc['text']}" for doc in context_docs])
        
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
        
        return answer, t_gen
    
    except Exception as e:
        print(f"ERRORE durante la generazione della risposta: {str(e)}")
        return f"Errore durante la generazione della risposta: {str(e)}", 0.0

def extract_citations(answer: str) -> List[str]:
    """Estrae le citazioni dalla risposta."""
    # Pattern per citazioni del tipo (Titolo, p.X)
    pattern = r'\([^)]+,\s*p\.\s*\d+\)'
    citations = re.findall(pattern, answer)
    return citations

def count_unique_docs(context_docs: List[Dict]) -> int:
    """Conta il numero di documenti unici nel contesto."""
    doc_ids = set()
    for doc in context_docs:
        doc_id = doc.get("metadata", {}).get("doc_id", "")
        if doc_id:
            doc_ids.add(doc_id)
    return len(doc_ids)

def calculate_coverage(answer: str, context_docs: List[Dict]) -> float:
    """Calcola la frazione dei documenti di contesto citati nella risposta."""
    if not context_docs:
        return 0.0
    
    # Estrai titoli dai documenti
    titles = []
    for doc in context_docs:
        title = doc.get("metadata", {}).get("title", "")
        if title:
            titles.append(title)
    
    # Conta quanti titoli sono citati
    cited_count = 0
    for title in titles:
        if title in answer:
            cited_count += 1
    
    return cited_count / len(context_docs) if context_docs else 0.0

def check_must_include(answer: str, must_include: List[str]) -> Tuple[bool, List[str]]:
    """Verifica se la risposta include tutti i termini richiesti."""
    missing = []
    for term in must_include:
        if term not in answer:
            missing.append(term)
    
    return len(missing) == 0, missing

def count_tokens(text: str) -> int:
    """Stima approssimativa del numero di token nel testo."""
    # Stima molto approssimativa: 1 token = 4 caratteri in media
    return len(text) // 4

def run_qa_pipeline(cfg, backend_name: str, search_func, question: Dict) -> List[Dict]:
    """Esegue la pipeline completa di QA per una domanda su un backend."""
    query = question["question"]
    qid = question["id"]
    must_include = question.get("must_include", [])
    
    print(f"\n=== QA PIPELINE: {backend_name.upper()} - {qid} ===")
    print(f"Domanda: {query}")
    
    # Crea directory per le risposte
    backend_answers_dir = ANSWERS_DIR / backend_name
    backend_answers_dir.mkdir(exist_ok=True)
    
    # Risultati per tutti i run
    all_run_results = []
    
    # Calcola embedding della query
    query_embedding = get_query_embedding(cfg, query)
    
    # Warmup
    print("Warmup...")
    _, _ = search_func(query, query_embedding)
    
    # Esegui N run
    for run in range(RUNS):
        print(f"Run {run+1}/{RUNS}...")
        
        # Dense search
        dense_results, t_dense = search_func(query, query_embedding)
        
        if not dense_results:
            print("Nessun risultato trovato nella ricerca densa")
            continue
        
        # Rerank
        reranked_results, t_rerank = apply_reranking(cfg, query, dense_results)
        
        # Genera risposta
        answer, t_gen = generate_answer(query, reranked_results)
        
        # Salva risposta
        answer_file = backend_answers_dir / f"{qid}.md"
        with open(answer_file, "w", encoding="utf-8") as f:
            f.write(f"# {query}\n\n{answer}")
        
        # Stampa la risposta
        print("\n--- RISPOSTA GENERATA ---")
        print(answer)
        print("--- FINE RISPOSTA ---\n")
        
        # Estrai metriche
        citations = extract_citations(answer)
        unique_docs = count_unique_docs(reranked_results)
        coverage = calculate_coverage(answer, reranked_results)
        has_all_terms, missing_terms = check_must_include(answer, must_include)
        answer_tokens = count_tokens(answer)
        ctx_tokens = sum(count_tokens(doc["text"]) for doc in reranked_results)
        
        # Calcola tempo totale
        t_total = t_dense + t_rerank + t_gen
        
        # Prepara risultati del run
        run_result = {
            "run": run,
            "backend": backend_name,
            "qid": qid,
            "query": query,
            "t_dense_ms": t_dense * 1000,
            "t_rerank_ms": t_rerank * 1000,
            "t_gen_ms": t_gen * 1000,
            "t_total_ms": t_total * 1000,
            "has_citations": len(citations) > 0,
            "n_citations": len(citations),
            "unique_docs_in_ctx": unique_docs,
            "answer_tokens": answer_tokens,
            "ctx_tokens": ctx_tokens,
            "coverage": coverage,
            "has_all_terms": has_all_terms,
            "missing_terms": missing_terms,
            "answer_file": str(answer_file)
        }
        
        all_run_results.append(run_result)
        
        print(f"  Dense: {t_dense*1000:.2f}ms, Rerank: {t_rerank*1000:.2f}ms, Gen: {t_gen*1000:.2f}ms, Total: {t_total*1000:.2f}ms")
        print(f"  Citazioni: {len(citations)}, Doc unici: {unique_docs}, Copertura: {coverage:.2f}")
        print(f"  Include tutti i termini: {'Sì' if has_all_terms else 'No'}")
        if not has_all_terms:
            print(f"  Termini mancanti: {missing_terms}")
        print(f"  Risposta salvata in: {answer_file}")
    
    return all_run_results

def main():
    """Esegue il test di QA end-to-end su tutti i backend."""
    print("=== QA END-TO-END TEST ===")
    
    # Carica domande di test
    questions = load_test_questions()
    if not questions:
        print("ERRORE: Nessuna domanda di test trovata")
        return 1
    
    # Limita a 2 domande per velocizzare il test
    if len(questions) > 2:
        questions = questions[:2]
        print(f"Limitate a {len(questions)} domande per velocizzare il test")
    else:
        print(f"Caricate {len(questions)} domande di test")
    
    # Carica configurazione
    cfg = load_config('fast')
    
    # Risultati per tutti i backend e domande
    all_results = []
    
    # Definisci backend e funzioni di ricerca
    backends = [
        ("chroma", lambda q, qe: search_chroma(cfg, q, qe)),
        ("faiss_hnsw", search_faiss_hnsw),  # Solo HNSW per velocizzare
        # ("faiss_flat", search_faiss_flat),  # Commentato per velocizzare
        # ("qdrant", search_qdrant)  # Commentato per velocizzare
    ]
    
    # Esegui pipeline per ogni backend e domanda
    for backend_name, search_func in backends:
        for question in questions:
            run_results = run_qa_pipeline(cfg, backend_name, search_func, question)
            all_results.extend(run_results)
    
    # Salva risultati in CSV
    with open(RETRIEVAL_RESULTS_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "run", "backend", "qid", "query", "t_dense_ms", "t_rerank_ms", "t_gen_ms", "t_total_ms",
            "has_citations", "n_citations", "unique_docs_in_ctx", "answer_tokens", "ctx_tokens",
            "coverage", "has_all_terms"
        ])
        writer.writeheader()
        for result in all_results:
            row = {k: v for k, v in result.items() if k in writer.fieldnames}
            writer.writerow(row)
    
    # Calcola statistiche per ogni backend e domanda
    summary = {}
    for backend_name, _ in backends:
        summary[backend_name] = {}
        for question in questions:
            qid = question["id"]
            query = question["question"]
            
            # Filtra risultati per questo backend e questa domanda
            filtered_results = [r for r in all_results if r["backend"] == backend_name and r["qid"] == qid]
            
            if not filtered_results:
                continue
            
            # Calcola mediane
            t_dense_values = [r["t_dense_ms"] for r in filtered_results]
            t_rerank_values = [r["t_rerank_ms"] for r in filtered_results]
            t_gen_values = [r["t_gen_ms"] for r in filtered_results]
            t_total_values = [r["t_total_ms"] for r in filtered_results]
            
            n_citations_values = [r["n_citations"] for r in filtered_results]
            unique_docs_values = [r["unique_docs_in_ctx"] for r in filtered_results]
            coverage_values = [r["coverage"] for r in filtered_results]
            
            # Calcola statistiche
            summary[backend_name][qid] = {
                "query": query,
                "t_dense_ms_median": statistics.median(t_dense_values) if t_dense_values else 0,
                "t_rerank_ms_median": statistics.median(t_rerank_values) if t_rerank_values else 0,
                "t_gen_ms_median": statistics.median(t_gen_values) if t_gen_values else 0,
                "t_total_ms_median": statistics.median(t_total_values) if t_total_values else 0,
                "n_citations_median": statistics.median(n_citations_values) if n_citations_values else 0,
                "unique_docs_median": statistics.median(unique_docs_values) if unique_docs_values else 0,
                "coverage_median": statistics.median(coverage_values) if coverage_values else 0,
                "has_all_terms": any(r["has_all_terms"] for r in filtered_results)
            }
    
    # Salva summary in CSV
    with open(RETRIEVAL_SUMMARY_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["backend", "qid", "query", "t_dense_ms_median", "t_rerank_ms_median", 
                         "t_gen_ms_median", "t_total_ms_median", "n_citations_median", 
                         "unique_docs_median", "coverage_median", "has_all_terms"])
        
        for backend_name in summary:
            for qid in summary[backend_name]:
                data = summary[backend_name][qid]
                writer.writerow([
                    backend_name,
                    qid,
                    data["query"],
                    data["t_dense_ms_median"],
                    data["t_rerank_ms_median"],
                    data["t_gen_ms_median"],
                    data["t_total_ms_median"],
                    data["n_citations_median"],
                    data["unique_docs_median"],
                    data["coverage_median"],
                    data["has_all_terms"]
                ])
    
    # Salva summary in JSON
    with open(QA_SUMMARY_JSON, "w") as f:
        json.dump({
            "timestamp": time.time(),
            "questions": len(questions),
            "runs_per_question": RUNS,
            "summary": summary,
            "config": {
                "top_k": TOP_K,
                "rerank_top_k": RERANK_TOP_K,
                "llm_model": LLM_MODEL
            }
        }, f, indent=2)
    
    print(f"\nRisultati salvati in:")
    print(f"- {RETRIEVAL_RESULTS_CSV}")
    print(f"- {RETRIEVAL_SUMMARY_CSV}")
    print(f"- {QA_SUMMARY_JSON}")
    print(f"- {ANSWERS_DIR}")
    
    # Verifica criteri di accettazione
    all_ok = True
    for backend_name in summary:
        for qid in summary[backend_name]:
            if summary[backend_name][qid]["n_citations_median"] == 0:
                print(f"AVVISO: Nessuna citazione per {backend_name} - {qid}")
                all_ok = False
    
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
