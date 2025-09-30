#!/usr/bin/env python3
"""
Esecuzione QA con citazioni per i backend vettoriali.
"""

import os
import sys
import json
import time
import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
import re

# Configurazione logging
logger = logging.getLogger(__name__)

# Import locale
try:
    from .vector_stores import VectorStore
except ImportError:
    # Quando eseguito direttamente
    from vector_stores import VectorStore

def run_qa_pipeline(
    store: VectorStore,
    embedder,
    reranker,
    generator,
    query: str,
    must_include: List[str] = None,
    top_k_dense: int = 50,
    top_k_rerank: int = 8
) -> Dict:
    """
    Esegue una query QA completa con citazioni.
    
    Args:
        store: Backend vettoriale
        embedder: Embedder per calcolare i vettori di query
        reranker: Reranker per riordinare i risultati
        generator: LLM per generare la risposta
        query: Query da eseguire
        must_include: Lista di termini che devono essere presenti nella risposta
        top_k_dense: Numero di risultati da restituire nella ricerca densa
        top_k_rerank: Numero di risultati da restituire dopo il reranking
    
    Returns:
        Dizionario con i risultati della query
    """
    # Inizializza risultato
    result = {
        "query": query,
        "backend": store.name,
        "must_include": must_include or [],
        "must_include_hit": {},
        "all_terms_present": False,
        "citations": [],
        "answer": "",
        "contexts": [],
        "sources": []
    }
    
    try:
        # Calcola embedding della query
        t0_dense = time.perf_counter()
        query_vector = embedder.encode_query(query)
        
        # Normalizza il vettore di query
        norm = np.linalg.norm(query_vector)
        if norm > 0:
            query_vector = query_vector / norm
        
        # Dense search
        t_dense, dense_hits = store.search(query_vector, top_k=top_k_dense)
        t1_dense = time.perf_counter()
        
        # Reranking
        t0_rerank = time.perf_counter()
        reranked_hits = reranker.rerank(query, dense_hits, top_k=top_k_rerank)
        t1_rerank = time.perf_counter()
        
        # Prepara contesto per il generatore
        contexts = []
        sources = []
        
        for hit in reranked_hits:
            metadata = hit["metadata"]
            pdf_file = metadata.get("pdf_file", metadata.get("source", ""))
            page = metadata.get("page", "")
            
            # Aggiungi citazione
            citation = f"({pdf_file}, p. {page})"
            if citation not in sources:
                sources.append(citation)
            
            # Aggiungi contesto
            contexts.append({
                "text": hit["text"],
                "metadata": metadata,
                "score": hit["score"]
            })
        
        # Genera risposta
        t0_gen = time.perf_counter()
        
        # Prepara prompt con contesto
        context_text = "\n\n".join([f"Contesto {i+1}:\n{ctx['text']}" for i, ctx in enumerate(contexts)])
        
        # System prompt con obbligo di citazione
        system_prompt = """Sei un assistente tecnico. Rispondi in italiano.
Usa solo i contenuti dei documenti indicizzati.

OBBLIGO DI CITAZIONE:
- Cita SEMPRE le fonti nel formato (NOMEFILE.pdf, p.X–Y).
- NOMEFILE deve essere il nome completo del PDF con estensione.
- Le pagine devono corrispondere alle porzioni effettivamente utilizzate.

REGOLE:
- Niente allucinazioni: se un'informazione non è presente nei documenti, dillo chiaramente.
- Sii conciso, ma esaustivo rispetto alla domanda.
- Se la domanda richiede confronto o elenco, usa punti elenco brevi."""
        
        # Genera risposta
        answer = generator.generate(query, context_text, system_prompt=system_prompt)
        t1_gen = time.perf_counter()
        
        # Estrai citazioni dalla risposta
        citations = extract_citations(answer)
        
        # Verifica must_include
        if must_include:
            must_include_hit = {}
            for term in must_include:
                must_include_hit[term] = term.lower() in answer.lower()
            all_terms_present = all(must_include_hit.values())
        else:
            must_include_hit = {}
            all_terms_present = True
        
        # Calcola tempi
        t_dense_ms = t_dense * 1000
        t_rerank_ms = (t1_rerank - t0_rerank) * 1000
        t_gen_ms = (t1_gen - t0_gen) * 1000
        t_total_ms = (t1_gen - t0_dense) * 1000
        
        # Compila risultato
        result.update({
            "t_dense_ms": t_dense_ms,
            "t_rerank_ms": t_rerank_ms,
            "t_generate_ms": t_gen_ms,
            "t_total_ms": t_total_ms,
            "answer": answer,
            "citations": citations,
            "contexts": contexts[:3],  # Primi 3 contesti
            "sources": sources,
            "must_include_hit": must_include_hit,
            "all_terms_present": all_terms_present,
            "missing_terms": [term for term, hit in must_include_hit.items() if not hit]
        })
        
    except Exception as e:
        logger.error(f"Errore durante l'esecuzione della query QA: {e}")
        result["error"] = str(e)
    
    return result

def extract_citations(text: str) -> List[Dict]:
    """
    Estrae le citazioni dal testo nel formato (NOMEFILE.pdf, p.X) o (NOMEFILE.pdf, pp.X-Y).
    
    Args:
        text: Testo da cui estrarre le citazioni
    
    Returns:
        Lista di citazioni estratte
    """
    citations = []
    
    # Pattern per citazioni (NOMEFILE.pdf, p.X) o (NOMEFILE.pdf, pp.X-Y)
    pattern = r'\(([^,]+\.pdf),\s*p(?:p)?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?\)'
    
    matches = re.finditer(pattern, text, re.IGNORECASE)
    for match in matches:
        file_name = match.group(1)
        page_start = match.group(2)
        page_end = match.group(3)
        
        if page_end:
            pages = f"{page_start}–{page_end}"
        else:
            pages = page_start
        
        citation = {
            "file": file_name,
            "pages": pages
        }
        
        # Evita duplicati
        if citation not in citations:
            citations.append(citation)
    
    return citations

def save_qa_results(results: Dict, output_dir: str = "bench_opt"):
    """
    Salva i risultati del QA in file JSON e Markdown.
    
    Args:
        results: Dizionario con i risultati del QA
        output_dir: Directory di output
    """
    output_dir = Path(output_dir)
    qa_dir = output_dir / "qa"
    qa_dir.mkdir(exist_ok=True)
    
    answers_dir = qa_dir / "answers"
    answers_dir.mkdir(exist_ok=True)
    
    backend_dir = answers_dir / results["backend"]
    backend_dir.mkdir(exist_ok=True)
    
    # Estrai test_id dalla query o usa un timestamp
    test_id = results.get("test_id", str(int(time.time())))
    
    # Salva risposta in Markdown
    md_file = backend_dir / f"{test_id}.md"
    with open(md_file, "w", encoding="utf-8") as f:
        f.write(f"# Query: {results['query']}\n\n")
        f.write(f"## Risposta ({results['backend']})\n\n")
        f.write(f"{results['answer']}\n\n")
        
        f.write("## Citazioni\n\n")
        for citation in results["citations"]:
            f.write(f"- {citation['file']}, p. {citation['pages']}\n")
        
        f.write("\n## Must Include\n\n")
        for term, hit in results.get("must_include_hit", {}).items():
            f.write(f"- {term}: {'✅' if hit else '❌'}\n")
        
        f.write(f"\nTutti i termini presenti: {'✅' if results.get('all_terms_present', False) else '❌'}\n")
        
        f.write("\n## Tempi\n\n")
        f.write(f"- Dense search: {results.get('t_dense_ms', 0):.2f} ms\n")
        f.write(f"- Reranking: {results.get('t_rerank_ms', 0):.2f} ms\n")
        f.write(f"- Generazione: {results.get('t_generate_ms', 0):.2f} ms\n")
        f.write(f"- Totale: {results.get('t_total_ms', 0):.2f} ms\n")
    
    # Salva risultati in JSON
    json_file = backend_dir / f"{test_id}.json"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Risultati QA salvati in {md_file} e {json_file}")

def run_qa_tests(
    store: VectorStore,
    embedder,
    reranker,
    generator,
    tests: List[Dict],
    output_dir: str = "bench_opt"
) -> List[Dict]:
    """
    Esegue una serie di test QA.
    
    Args:
        store: Backend vettoriale
        embedder: Embedder per calcolare i vettori di query
        reranker: Reranker per riordinare i risultati
        generator: LLM per generare la risposta
        tests: Lista di test da eseguire
        output_dir: Directory di output
    
    Returns:
        Lista di risultati dei test
    """
    results = []
    
    try:
        # Inizializza store
        store.initialize()
        store._is_initialized = True
        
        # Esegui test
        for i, test in enumerate(tests):
            test_id = test.get("id", f"test_{i}")
            query = test["question"]
            must_include = test.get("must_include", [])
            
            logger.info(f"Test {i+1}/{len(tests)} ({test_id}): '{query}'")
            
            # Esegui query
            result = run_qa_pipeline(
                store=store,
                embedder=embedder,
                reranker=reranker,
                generator=generator,
                query=query,
                must_include=must_include
            )
            
            # Aggiungi test_id
            result["test_id"] = test_id
            
            # Salva risultato
            save_qa_results(result, output_dir=output_dir)
            
            # Log risultato
            missing_terms = result.get("missing_terms", [])
            if missing_terms:
                logger.warning(f"Termini mancanti: {', '.join(missing_terms)}")
            
            logger.info(f"Test completato: {'✅' if result.get('all_terms_present', False) else '❌'}")
            
            results.append(result)
    
    finally:
        # Chiudi store
        if store._is_initialized:
            store.close()
    
    return results

def save_qa_summary(results: List[Dict], output_dir: str = "bench_opt"):
    """
    Salva un riepilogo dei risultati QA in CSV.
    
    Args:
        results: Lista di risultati QA
        output_dir: Directory di output
    """
    output_dir = Path(output_dir)
    qa_dir = output_dir / "qa"
    qa_dir.mkdir(exist_ok=True)
    
    # Salva summary in CSV
    summary_file = qa_dir / "qa_summary.csv"
    with open(summary_file, "w", encoding="utf-8") as f:
        f.write("backend,test_id,query,all_terms_present,n_citations,t_dense_ms,t_rerank_ms,t_generate_ms,t_total_ms\n")
        
        for result in results:
            backend = result["backend"]
            test_id = result.get("test_id", "")
            query = result["query"].replace('"', '""')  # Escape double quotes for CSV
            all_terms_present = "1" if result.get("all_terms_present", False) else "0"
            n_citations = len(result.get("citations", []))
            t_dense_ms = result.get("t_dense_ms", 0)
            t_rerank_ms = result.get("t_rerank_ms", 0)
            t_generate_ms = result.get("t_generate_ms", 0)
            t_total_ms = result.get("t_total_ms", 0)
            
            f.write(f'{backend},"{test_id}","{query}",{all_terms_present},{n_citations},{t_dense_ms:.2f},{t_rerank_ms:.2f},{t_generate_ms:.2f},{t_total_ms:.2f}\n')
    
    logger.info(f"Riepilogo QA salvato in {summary_file}")

def load_tests(tests_file: str) -> List[Dict]:
    """
    Carica i test da un file JSON.
    
    Args:
        tests_file: Path del file JSON con i test
    
    Returns:
        Lista di test
    """
    with open(tests_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    if "tests" in data:
        return data["tests"]
    else:
        return data
