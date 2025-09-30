#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per eseguire test di validazione sul sistema RAG.
"""

import os
import sys
import json
import logging
import argparse
from typing import List, Dict, Any, Optional
import time

# Configurazione logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("run_validation_tests")

# Aggiungi la directory principale al path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.insert(0, parent_dir)

# Prova a importare i moduli necessari
try:
    # Prima prova con i moduli direttamente
    from core.config import load_config
    from core.embedder import Embedder
    from retrieval.hybrid_search import create_hybrid_searcher
    from vectorstores.chroma_store import ChromaVectorStore
    from vectorstores.faiss_store import FAISSVectorStore
    from vectorstores.qdrant_store import QdrantVectorStore
    from generation.llm import create_llm_manager
    from generation.prompt import create_prompt_manager
    from generation.validator import validate_response
except ImportError:
    try:
        # Prova con il namespace rag
        from rag.core.config import load_config
        from rag.core.embedder import Embedder
        from rag.retrieval.hybrid_search import create_hybrid_searcher
        from rag.vectorstores.chroma_store import ChromaVectorStore
        from rag.vectorstores.faiss_store import FAISSVectorStore
        from rag.vectorstores.qdrant_store import QdrantVectorStore
        from rag.generation.llm import create_llm_manager
        from rag.generation.prompt import create_prompt_manager
        from rag.generation.validator import validate_response
    except ImportError:
        logger.error("Impossibile importare i moduli necessari per i test.")
        sys.exit(1)

def load_test_suite(test_file: str) -> Dict[str, Any]:
    """
    Carica una suite di test da un file JSON.
    
    Args:
        test_file: Percorso del file JSON
        
    Returns:
        Dict[str, Any]: Suite di test
    """
    try:
        with open(test_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except Exception as e:
        logger.error(f"Errore nel caricamento della suite di test: {e}")
        return {"tests": []}

def run_test(test: Dict[str, Any], retriever: Any, llm_manager: Any, prompt_manager: Any) -> Dict[str, Any]:
    """
    Esegue un test di validazione.
    
    Args:
        test: Test da eseguire
        retriever: Oggetto per il retrieval
        llm_manager: Manager LLM
        prompt_manager: Manager dei prompt
        
    Returns:
        Dict[str, Any]: Risultato del test
    """
    test_id = test.get("id", "unknown")
    question = test.get("question", "")
    must_include = test.get("must_include", [])
    
    logger.info(f"Esecuzione del test {test_id}: {question}")
    
    start_time = time.time()
    
    # Esegui il retrieval
    try:
        retrieval_results = retriever.search(query=question, top_k=5)
    except Exception as e:
        logger.error(f"Errore nel retrieval: {e}")
        return {
            "id": test_id,
            "status": "error",
            "error": f"Errore nel retrieval: {str(e)}",
            "elapsed_time": time.time() - start_time
        }
    
    # Genera il prompt
    prompt = prompt_manager.get_prompt(query=question, results=retrieval_results)
    
    # Genera la risposta
    try:
        response = llm_manager.generate(prompt)
    except Exception as e:
        logger.error(f"Errore nella generazione della risposta: {e}")
        return {
            "id": test_id,
            "status": "error",
            "error": f"Errore nella generazione della risposta: {str(e)}",
            "retrieval_count": len(retrieval_results),
            "elapsed_time": time.time() - start_time
        }
    
    # Valida la risposta
    is_valid = True
    missing_terms = []
    
    if must_include:
        for term in must_include:
            if term.lower() not in response.text.lower():
                is_valid = False
                missing_terms.append(term)
    
    status = "success" if is_valid else "failed"
    
    # Prepara il risultato
    result = {
        "id": test_id,
        "status": status,
        "question": question,
        "response": response.text,
        "validation": {
            "is_valid": is_valid,
            "missing_terms": missing_terms,
            "must_include": must_include
        },
        "retrieval_count": len(retrieval_results),
        "elapsed_time": time.time() - start_time
    }
    
    logger.info(f"Test {test_id} completato: {status}")
    
    return result

def run_validation_tests(config, test_suite: Dict[str, Any], output_dir: str) -> Dict[str, Any]:
    """
    Esegue una serie di test di validazione.
    
    Args:
        config: Configurazione
        test_suite: Suite di test
        output_dir: Directory di output
        
    Returns:
        Dict[str, Any]: Risultati dei test
    """
    tests = test_suite.get("tests", [])
    
    if not tests:
        logger.error("Nessun test trovato nella suite.")
        return {"results": []}
    
    logger.info(f"Esecuzione di {len(tests)} test di validazione...")
    
    # Crea l'embedder
    try:
        embedder = Embedder(config.embedding, config.ollama)
    except Exception as e:
        logger.error(f"Errore nella creazione dell'embedder: {e}")
        return {"results": [], "error": f"Errore nella creazione dell'embedder: {str(e)}"}
    
    # Crea il vector store
    vector_store = None
    vs_type = config.vectorstore.type
    
    if vs_type == "chroma":
        # Directory del vector store
        vs_dir = os.path.join("data", "vector_stores", config.profile, "chroma")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"results": [], "error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = ChromaVectorStore({
            "persist_directory": vs_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized"
        })
        
    elif vs_type == "faiss":
        vs_dir = os.path.join("data", "vector_stores", config.profile, "faiss")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"results": [], "error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = FAISSVectorStore({
            "index_path": os.path.join(vs_dir, "index.faiss"),
            "metadatas_path": os.path.join(vs_dir, "metadatas.json")
        })
        
    elif vs_type == "qdrant":
        vs_dir = os.path.join("data", "vector_stores", config.profile, "qdrant")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"results": [], "error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = QdrantVectorStore({
            "path": vs_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized"
        })
        
    else:
        logger.error(f"Tipo di vector store non supportato: {vs_type}")
        return {"results": [], "error": f"Tipo di vector store non supportato: {vs_type}"}
    
    # Inizializza il vector store
    vector_store.initialize(config.embedding.dimension)
    
    # Crea il retriever
    retriever = create_hybrid_searcher(
        embedder=embedder,
        vector_store=vector_store,
        top_k_dense=config.retrieval.top_k_dense,
        top_k_sparse=config.retrieval.top_k_sparse,
        top_k_rerank=config.retrieval.top_k_rerank,
        hybrid_alpha=config.retrieval.hybrid_alpha
    )
    
    # Crea il gestore LLM
    llm_manager = create_llm_manager(model_name=config.generation.model)
    
    # Crea il gestore dei prompt
    prompt_manager = create_prompt_manager()
    
    # Esegui i test
    results = []
    
    for test in tests:
        result = run_test(
            test=test,
            retriever=retriever,
            llm_manager=llm_manager,
            prompt_manager=prompt_manager
        )
        
        results.append(result)
    
    # Calcola le statistiche
    success_count = sum(1 for result in results if result["status"] == "success")
    failed_count = sum(1 for result in results if result["status"] == "failed")
    error_count = sum(1 for result in results if result["status"] == "error")
    
    success_rate = success_count / len(results) if results else 0
    
    stats = {
        "total": len(results),
        "success": success_count,
        "failed": failed_count,
        "error": error_count,
        "success_rate": success_rate
    }
    
    # Prepara il report completo
    report = {
        "config": config.profile,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stats": stats,
        "results": results
    }
    
    # Salva il report
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, f"validation_report_{time.strftime('%Y%m%d_%H%M%S')}.json")
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"Report salvato in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio del report: {e}")
    
    # Log delle statistiche
    logger.info(f"Test completati: {stats['total']}")
    logger.info(f"Successo: {stats['success']} ({stats['success_rate']:.2%})")
    logger.info(f"Falliti: {stats['failed']}")
    logger.info(f"Errori: {stats['error']}")
    
    return report

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Esegui test di validazione sul sistema RAG.")
    parser.add_argument("--config", type=str, default="high",
                        help="Tipo di configurazione (high, medium, small)")
    parser.add_argument("--test_suite", type=str, required=True,
                        help="Percorso del file JSON contenente i test")
    parser.add_argument("--output_dir", type=str, default="data/validation",
                        help="Directory di output per i risultati")
    
    args = parser.parse_args()
    
    # Carica la configurazione
    config_path = os.path.join("configs", f"{args.config}.yaml")
    if not os.path.exists(config_path):
        logger.error(f"File di configurazione non trovato: {config_path}")
        sys.exit(1)
    
    try:
        config = load_config(config_path)
        logger.info(f"Configurazione caricata: {config_path}")
    except Exception as e:
        logger.error(f"Errore nel caricamento della configurazione: {e}")
        sys.exit(1)
    
    # Carica la suite di test
    test_suite = load_test_suite(args.test_suite)
    
    # Esegui i test
    start_time = time.time()
    report = run_validation_tests(
        config=config,
        test_suite=test_suite,
        output_dir=args.output_dir
    )
    elapsed_time = time.time() - start_time
    
    logger.info(f"Processo completato in {elapsed_time:.2f} secondi.")

if __name__ == "__main__":
    main()










