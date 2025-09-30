#!/usr/bin/env python3
"""
Test semplificato di QA con LLM usando un backend specifico.
"""

import os
import sys
import json
import time
import re
import numpy as np
import requests
from pathlib import Path

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.reranker import Reranker

# Dipendenze opzionali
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
QA_DIR = BENCH_DIR / "qa_simple"
QA_DIR.mkdir(exist_ok=True)

# Parametri
TOP_K = 50
RERANK_TOP_K = 8
CHROMA_COLLECTION = "full_m3_chroma"
LLM_MODEL = "llama3.1:8b-instruct-q4_K_M"

# Sistema prompt
SYSTEM_PROMPT = """
Sei un assistente in italiano. Usa solo i contenuti recuperati. 
Rispondi in modo conciso e cita le fonti come (Titolo, p.X) accanto alle frasi.
Se l'informazione non è presente nei documenti, dì esplicitamente che non è disponibile.
"""

def load_test_questions() -> list:
    """Carica le domande di test dalle regole interne."""
    try:
        rules_file = Path(".cursor/rules/test-retrieval.mdc")
        if not rules_file.exists():
            print(f"ERRORE: File di regole non trovato: {rules_file}")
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

def search_chroma(cfg, query: str, query_embedding: np.ndarray) -> list:
    """Esegue la ricerca in ChromaDB."""
    if not CHROMA_AVAILABLE:
        return []
    
    try:
        # Inizializza client
        settings = Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=str(BENCH_DIR / "chroma"), settings=settings)
        
        # Ottieni collection
        collection = client.get_collection(name=CHROMA_COLLECTION)
        
        # Query
        query_results = collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=TOP_K,
            include=["metadatas", "documents", "distances"]
        )
        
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
        
        return results
    
    except Exception as e:
        print(f"ERRORE durante la ricerca in ChromaDB: {str(e)}")
        return []

def apply_reranking(cfg, query: str, results: list) -> list:
    """Applica il reranking ai risultati."""
    if not results:
        return []
    
    try:
        # Inizializza reranker
        reranker = Reranker(cfg.reranker, cfg.ollama)
        
        # Prepara input per reranker
        texts = [{"text": r["text"]} for r in results]
        
        # Rerank
        reranked = reranker.rerank(query, texts)
        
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
        
        return results
    
    except Exception as e:
        print(f"ERRORE durante il reranking: {str(e)}")
        return results[:RERANK_TOP_K]

def generate_answer(query: str, context_docs: list) -> str:
    """Genera una risposta con l'LLM."""
    try:
        # Prepara il contesto
        context = "\n\n".join([f"[{doc.get('metadata', {}).get('title', 'Documento')}] {doc['text']}" for doc in context_docs])
        
        # Prepara il prompt
        prompt = f"{SYSTEM_PROMPT}\n\nDomanda: {query}\n\nContesto:\n{context}\n\nRisposta:"
        
        # Chiama l'LLM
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
        
        return answer
    
    except Exception as e:
        print(f"ERRORE durante la generazione della risposta: {str(e)}")
        return f"Errore durante la generazione della risposta: {str(e)}"

def check_must_include(answer: str, must_include: list) -> tuple:
    """Verifica se la risposta include tutti i termini richiesti."""
    missing = []
    for term in must_include:
        if term not in answer:
            missing.append(term)
    
    return len(missing) == 0, missing

def main():
    """Esegue il test di QA con LLM usando ChromaDB."""
    print("=== TEST QA SEMPLICE ===")
    
    # Carica configurazione
    cfg = load_config('fast')
    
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
    
    # Esegui pipeline per ogni domanda
    for question in questions:
        query = question["question"]
        qid = question["id"]
        must_include = question.get("must_include", [])
        
        print(f"\n=== DOMANDA: {qid} ===")
        print(f"Query: {query}")
        print(f"Termini da includere: {must_include}")
        
        # Calcola embedding della query
        query_embedding = get_query_embedding(cfg, query)
        
        # Dense search
        print("Esecuzione ricerca densa...")
        dense_results = search_chroma(cfg, query, query_embedding)
        
        if not dense_results:
            print("Nessun risultato trovato nella ricerca densa")
            continue
        
        print(f"Trovati {len(dense_results)} risultati")
        
        # Rerank
        print("Applicazione reranking...")
        reranked_results = apply_reranking(cfg, query, dense_results)
        
        print(f"Top {len(reranked_results)} risultati dopo reranking:")
        for i, result in enumerate(reranked_results[:3]):
            print(f"  {i+1}. {result['metadata'].get('title', 'Documento')} - Score: {result.get('rerank_score', 0.0):.4f}")
        
        # Genera risposta
        print("Generazione risposta...")
        answer = generate_answer(query, reranked_results)
        
        # Salva risposta
        answer_file = QA_DIR / f"{qid}.md"
        with open(answer_file, "w", encoding="utf-8") as f:
            f.write(f"# {query}\n\n{answer}")
        
        print("\n--- RISPOSTA GENERATA ---")
        print(answer)
        print("--- FINE RISPOSTA ---")
        
        # Verifica termini richiesti
        has_all_terms, missing_terms = check_must_include(answer, must_include)
        print(f"\nInclude tutti i termini richiesti: {'Sì' if has_all_terms else 'No'}")
        if not has_all_terms:
            print(f"Termini mancanti: {missing_terms}")
        
        print(f"Risposta salvata in: {answer_file}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
