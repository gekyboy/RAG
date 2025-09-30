#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per eseguire una query sul sistema RAG.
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
logger = logging.getLogger("run_query")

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
    from chat.archiver import save_response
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
        from rag.chat.archiver import save_response
    except ImportError:
        logger.error("Impossibile importare i moduli necessari.")
        sys.exit(1)

def run_query(config, query: str, archive: bool = True) -> Dict[str, Any]:
    """
    Esegue una query sul sistema RAG.
    
    Args:
        config: Configurazione
        query: Query da eseguire
        archive: Se archiviare la risposta
        
    Returns:
        Dict[str, Any]: Risultato della query
    """
    logger.info(f"Esecuzione della query: {query}")
    
    start_time = time.time()
    
    # Crea l'embedder
    try:
        embedder = Embedder(config.embedding, config.ollama)
    except Exception as e:
        logger.error(f"Errore nella creazione dell'embedder: {e}")
        return {"error": f"Errore nella creazione dell'embedder: {str(e)}"}
    
    # Crea il vector store
    vector_store = None
    vs_type = config.vectorstore.type
    
    if vs_type == "chroma":
        # Directory del vector store
        vs_dir = os.path.join("data", "vector_stores", config.profile, "chroma")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = ChromaVectorStore({
            "persist_directory": vs_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized"
        })
        
    elif vs_type == "faiss":
        vs_dir = os.path.join("data", "vector_stores", config.profile, "faiss")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = FAISSVectorStore({
            "index_path": os.path.join(vs_dir, "index.faiss"),
            "metadatas_path": os.path.join(vs_dir, "metadatas.json")
        })
        
    elif vs_type == "qdrant":
        vs_dir = os.path.join("data", "vector_stores", config.profile, "qdrant")
        
        if not os.path.exists(vs_dir):
            logger.error(f"Directory del vector store non trovata: {vs_dir}")
            return {"error": f"Directory del vector store non trovata: {vs_dir}"}
        
        vector_store = QdrantVectorStore({
            "path": vs_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized"
        })
        
    else:
        logger.error(f"Tipo di vector store non supportato: {vs_type}")
        return {"error": f"Tipo di vector store non supportato: {vs_type}"}
    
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
    
    # Esegui il retrieval
    try:
        retrieval_results = retriever.search(query=query, top_k=5)
    except Exception as e:
        logger.error(f"Errore nel retrieval: {e}")
        return {"error": f"Errore nel retrieval: {str(e)}"}
    
    # Crea il gestore LLM
    llm_manager = create_llm_manager(model_name=config.generation.model)
    
    # Crea il gestore dei prompt
    prompt_manager = create_prompt_manager()
    
    # Genera il prompt
    prompt = prompt_manager.get_prompt(query=query, results=retrieval_results)
    
    # Genera la risposta
    try:
        response = llm_manager.generate(prompt)
    except Exception as e:
        logger.error(f"Errore nella generazione della risposta: {e}")
        return {"error": f"Errore nella generazione della risposta: {str(e)}"}
    
    # Prepara il risultato
    result = {
        "question": query,
        "answer": response.text,
        "contexts": [
            {
                "id": result.get("id", ""),
                "score": result.get("score", 0),
                "text": result.get("text", ""),
                "metadata": result.get("metadata", {})
            }
            for result in retrieval_results
        ],
        "elapsed_time": time.time() - start_time
    }
    
    # Archivia la risposta
    if archive and hasattr(config, "chat") and config.chat.archive_enabled:
        try:
            archive_dir = config.chat.archive_directory or "chat_results"
            os.makedirs(archive_dir, exist_ok=True)
            
            save_response(
                question=query,
                answer=response.text,
                contexts=result["contexts"],
                profile=config.profile,
                archive_dir=archive_dir
            )
            
            logger.info(f"Risposta archiviata in {archive_dir}")
        except Exception as e:
            logger.warning(f"Errore nell'archiviazione della risposta: {e}")
    
    return result

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Esegui una query sul sistema RAG.")
    parser.add_argument("--config", type=str, default="high",
                        help="Tipo di configurazione (high, medium, small)")
    parser.add_argument("--query", type=str, required=True,
                        help="Query da eseguire")
    parser.add_argument("--no-archive", action="store_true",
                        help="Non archiviare la risposta")
    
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
    
    # Esegui la query
    result = run_query(
        config=config,
        query=args.query,
        archive=not args.no_archive
    )
    
    # Stampa la risposta
    if "error" in result:
        print(f"Errore: {result['error']}")
    else:
        print("\n===== RISPOSTA =====")
        print(result["answer"])
        print("\n===== CONTESTI =====")
        for i, context in enumerate(result["contexts"]):
            print(f"\n[{i+1}] Score: {context['score']:.3f}")
            print(f"Fonte: {context['metadata'].get('source', 'sconosciuta')}")
            print(f"Testo: {context['text'][:200]}...")
        
        print(f"\nTempo di esecuzione: {result['elapsed_time']:.2f} secondi")

if __name__ == "__main__":
    main()










