#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per il benchmark delle prestazioni del sistema RAG.
Misura le prestazioni di vettorializzazione, ricerca e generazione.
"""

import os
import sys
import time
import json
import argparse
import logging
from typing import List, Dict, Any, Optional, Union, Tuple
from datetime import datetime

# Aggiungi il percorso del progetto al path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag.core.logger import setup_logging
from rag.core.config import load_config, AppConfig
from rag.core.embedder import Embedder
from rag.vectorstores.chroma_store import ChromaVectorStore
from rag.vectorstores.faiss_store import FaissVectorStore
from rag.vectorstores.qdrant_store import QdrantVectorStore
from rag.ingest.pdf_processor import extract_text_from_pdf
from rag.retrieval.hybrid_search import create_hybrid_searcher, SearchResult
from rag.retrieval.reranker import create_reranker
from rag.generation.llm import create_llm_manager
from rag.generation.prompt import create_prompt_manager
from rag.generation.validator import create_validator

logger = logging.getLogger(__name__)

def benchmark_vectorization(
    config: AppConfig,
    pdf_dir: str,
    num_files: int = 5
) -> Dict[str, Any]:
    """
    Benchmark della vettorializzazione.
    
    Args:
        config: Configurazione
        pdf_dir: Directory dei PDF
        num_files: Numero di file da processare
        
    Returns:
        Dict[str, Any]: Risultati del benchmark
    """
    logger.info(f"Benchmark vettorializzazione: {num_files} file")
    
    # Trova i file PDF
    pdf_files = []
    for root, _, files in os.walk(pdf_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                pdf_files.append(os.path.join(root, file))
    
    # Limita il numero di file
    pdf_files = pdf_files[:num_files]
    
    if not pdf_files:
        logger.error(f"Nessun file PDF trovato in {pdf_dir}")
        return {
            "status": "error",
            "message": f"Nessun file PDF trovato in {pdf_dir}"
        }
    
    # Crea l'embedder
    embedder = Embedder(config.embedding, config.ollama)
    
    # Misura il tempo di estrazione del testo
    start_time = time.time()
    
    texts = []
    for pdf_file in pdf_files:
        try:
            result = extract_text_from_pdf(pdf_file)
            texts.append({
                "text": result["text"],
                "metadata": {
                    "source": pdf_file,
                    **result["metadata"]
                }
            })
        except Exception as e:
            logger.error(f"Errore nell'estrazione del testo da {pdf_file}: {e}")
    
    extraction_time = time.time() - start_time
    
    # Misura il tempo di calcolo degli embedding
    start_time = time.time()
    
    embeddings = []
    for text_data in texts:
        try:
            result = embedder.embed_text(text_data["text"], text_data["metadata"])
            embeddings.append(result)
        except Exception as e:
            logger.error(f"Errore nel calcolo dell'embedding: {e}")
    
    embedding_time = time.time() - start_time
    
    # Misura il tempo di indicizzazione
    vector_stores = {
        "chroma": ChromaVectorStore(config.vectorstore),
        "faiss": FaissVectorStore(config.vectorstore),
        "qdrant": QdrantVectorStore(config.vectorstore)
    }
    
    indexing_times = {}
    
    for name, store in vector_stores.items():
        try:
            # Inizializza il vector store
            store.initialize(config.embedding.dimension)
            
            # Misura il tempo di indicizzazione
            start_time = time.time()
            
            store.add_embedding_results(embeddings)
            
            indexing_times[name] = time.time() - start_time
            
            logger.info(f"Vector store {name}: {len(embeddings)} vettori indicizzati in {indexing_times[name]:.2f} secondi")
        except Exception as e:
            logger.error(f"Errore nell'indicizzazione con {name}: {e}")
            indexing_times[name] = -1
    
    # Risultati
    return {
        "status": "success",
        "num_files": len(pdf_files),
        "num_texts": len(texts),
        "num_embeddings": len(embeddings),
        "extraction_time": extraction_time,
        "extraction_time_per_file": extraction_time / len(pdf_files) if pdf_files else 0,
        "embedding_time": embedding_time,
        "embedding_time_per_text": embedding_time / len(texts) if texts else 0,
        "indexing_times": indexing_times
    }


def benchmark_retrieval(
    config: AppConfig,
    queries: List[str],
    vector_store: Any
) -> Dict[str, Any]:
    """
    Benchmark del retrieval.
    
    Args:
        config: Configurazione
        queries: Lista di query
        vector_store: Vector store
        
    Returns:
        Dict[str, Any]: Risultati del benchmark
    """
    logger.info(f"Benchmark retrieval: {len(queries)} query")
    
    # Crea l'embedder
    embedder = Embedder(config.embedding, config.ollama)
    
    # Crea il searcher
    searcher = create_hybrid_searcher(
        embedder=embedder,
        vector_store=vector_store,
        documents=[],  # Non utilizziamo la ricerca sparse
        sparse_algorithm=config.retrieval.sparse_params.get("algorithm", "bm25"),
        alpha=config.retrieval.hybrid_alpha,
        sparse_enabled=config.retrieval.hybrid_search_enabled
    )
    
    # Crea il reranker
    reranker = create_reranker(
        strategy=config.retrieval.rerank_params.get("strategy", "weighted"),
        model=config.retrieval.rerank_params.get("semantic_model", "llama3:8b")
    )
    
    # Misura il tempo di ricerca
    search_times = []
    rerank_times = []
    results_counts = []
    
    for query in queries:
        try:
            # Misura il tempo di ricerca
            start_time = time.time()
            
            results = searcher.search(
                query=query,
                k_dense=config.retrieval.top_k_dense,
                k_sparse=config.retrieval.top_k_sparse,
                k_hybrid=config.retrieval.top_k_rerank
            )
            
            search_time = time.time() - start_time
            search_times.append(search_time)
            
            # Misura il tempo di reranking
            start_time = time.time()
            
            reranked_results = reranker.rerank(query, results, config.retrieval.top_k_rerank)
            
            rerank_time = time.time() - start_time
            rerank_times.append(rerank_time)
            
            # Conta i risultati
            results_counts.append(len(reranked_results))
            
            logger.info(f"Query: {query}")
            logger.info(f"  Ricerca: {search_time:.2f} secondi, {len(results)} risultati")
            logger.info(f"  Reranking: {rerank_time:.2f} secondi, {len(reranked_results)} risultati")
        except Exception as e:
            logger.error(f"Errore nella ricerca per la query '{query}': {e}")
    
    # Risultati
    return {
        "status": "success",
        "num_queries": len(queries),
        "search_times": search_times,
        "search_time_avg": sum(search_times) / len(search_times) if search_times else 0,
        "search_time_min": min(search_times) if search_times else 0,
        "search_time_max": max(search_times) if search_times else 0,
        "rerank_times": rerank_times,
        "rerank_time_avg": sum(rerank_times) / len(rerank_times) if rerank_times else 0,
        "rerank_time_min": min(rerank_times) if rerank_times else 0,
        "rerank_time_max": max(rerank_times) if rerank_times else 0,
        "results_counts": results_counts,
        "results_count_avg": sum(results_counts) / len(results_counts) if results_counts else 0
    }


def benchmark_generation(
    config: AppConfig,
    queries: List[str],
    contexts: List[List[Dict[str, Any]]]
) -> Dict[str, Any]:
    """
    Benchmark della generazione.
    
    Args:
        config: Configurazione
        queries: Lista di query
        contexts: Lista di contesti per ogni query
        
    Returns:
        Dict[str, Any]: Risultati del benchmark
    """
    logger.info(f"Benchmark generazione: {len(queries)} query")
    
    # Crea il gestore LLM
    llm_manager = create_llm_manager(
        model=config.generation.model,
        temperature=config.generation.temperature,
        max_tokens=config.generation.max_tokens
    )
    
    # Crea il gestore di prompt
    prompt_manager = create_prompt_manager(
        templates_dir=config.paths.templates_dir,
        default_template=config.generation.prompt_template
    )
    
    # Crea il validatore
    validator = create_validator(
        strategy="term",
        min_score=config.generation.validation_params.get("min_similarity", 0.7)
    )
    
    # Misura il tempo di generazione
    generation_times = []
    validation_times = []
    token_counts = []
    
    for i, query in enumerate(queries):
        try:
            # Ottieni i contesti per questa query
            query_contexts = contexts[i] if i < len(contexts) else []
            
            # Converti i contesti in risultati
            results = []
            for j, context in enumerate(query_contexts):
                results.append(SearchResult(
                    id=str(j),
                    text=context.get("text", ""),
                    metadata=context.get("metadata", {}),
                    score=context.get("score", 0.9),
                    source="dense",
                    dense_score=context.get("score", 0.9),
                    sparse_score=0.0
                ))
            
            # Ottieni il prompt
            prompt = prompt_manager.get_prompt(
                query=query,
                results=results
            )
            
            # Misura il tempo di generazione
            start_time = time.time()
            
            response = llm_manager.generate(
                prompt=prompt,
                model=config.generation.model,
                temperature=config.generation.temperature,
                max_tokens=config.generation.max_tokens
            )
            
            generation_time = time.time() - start_time
            generation_times.append(generation_time)
            
            # Misura il tempo di validazione
            start_time = time.time()
            
            validation = validator.validate(
                response=response.text,
                query=query,
                contexts=query_contexts
            )
            
            validation_time = time.time() - start_time
            validation_times.append(validation_time)
            
            # Conta i token
            token_counts.append({
                "input": response.tokens_input,
                "output": response.tokens_output,
                "total": response.tokens_input + response.tokens_output
            })
            
            logger.info(f"Query: {query}")
            logger.info(f"  Generazione: {generation_time:.2f} secondi, {response.tokens_output} token")
            logger.info(f"  Validazione: {validation_time:.2f} secondi, valida: {validation.valid}")
        except Exception as e:
            logger.error(f"Errore nella generazione per la query '{query}': {e}")
    
    # Risultati
    return {
        "status": "success",
        "num_queries": len(queries),
        "generation_times": generation_times,
        "generation_time_avg": sum(generation_times) / len(generation_times) if generation_times else 0,
        "generation_time_min": min(generation_times) if generation_times else 0,
        "generation_time_max": max(generation_times) if generation_times else 0,
        "validation_times": validation_times,
        "validation_time_avg": sum(validation_times) / len(validation_times) if validation_times else 0,
        "token_counts": token_counts,
        "token_input_avg": sum(t["input"] for t in token_counts) / len(token_counts) if token_counts else 0,
        "token_output_avg": sum(t["output"] for t in token_counts) / len(token_counts) if token_counts else 0,
        "token_total_avg": sum(t["total"] for t in token_counts) / len(token_counts) if token_counts else 0
    }


def run_benchmark(
    config_path: str,
    pdf_dir: str,
    queries_file: str,
    output_file: Optional[str] = None,
    num_files: int = 5
) -> Dict[str, Any]:
    """
    Esegue il benchmark completo.
    
    Args:
        config_path: Percorso del file di configurazione
        pdf_dir: Directory dei PDF
        queries_file: File JSON con le query di test
        output_file: File di output per i risultati
        num_files: Numero di file da processare
        
    Returns:
        Dict[str, Any]: Risultati del benchmark
    """
    # Carica la configurazione
    config = load_config(config_path)
    
    # Carica le query
    with open(queries_file, "r", encoding="utf-8") as f:
        queries_data = json.load(f)
    
    queries = []
    contexts = []
    
    # Estrai le query e i contesti
    if "tests" in queries_data:
        for test in queries_data["tests"]:
            queries.append(test["question"])
            contexts.append([])  # Non abbiamo contesti predefiniti
    else:
        queries = queries_data.get("queries", [])
        contexts = queries_data.get("contexts", [[]] * len(queries))
    
    # Esegui i benchmark
    results = {
        "timestamp": datetime.now().isoformat(),
        "config": config_path,
        "pdf_dir": pdf_dir,
        "queries_file": queries_file,
        "num_files": num_files
    }
    
    # Benchmark vettorializzazione
    vectorization_results = benchmark_vectorization(config, pdf_dir, num_files)
    results["vectorization"] = vectorization_results
    
    # Crea il vector store
    vector_store_type = config.vectorstore.type
    if vector_store_type == "chroma":
        vector_store = ChromaVectorStore(config.vectorstore)
    elif vector_store_type == "faiss":
        vector_store = FaissVectorStore(config.vectorstore)
    elif vector_store_type == "qdrant":
        vector_store = QdrantVectorStore(config.vectorstore)
    else:
        logger.error(f"Tipo di vector store non supportato: {vector_store_type}")
        return {
            "status": "error",
            "message": f"Tipo di vector store non supportato: {vector_store_type}"
        }
    
    # Inizializza il vector store
    vector_store.initialize(config.embedding.dimension)
    
    # Benchmark retrieval
    retrieval_results = benchmark_retrieval(config, queries, vector_store)
    results["retrieval"] = retrieval_results
    
    # Benchmark generazione
    generation_results = benchmark_generation(config, queries, contexts)
    results["generation"] = generation_results
    
    # Salva i risultati
    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Risultati salvati in {output_file}")
    
    return results


def main():
    """Funzione principale."""
    # Parsing degli argomenti
    parser = argparse.ArgumentParser(description="Benchmark del sistema RAG")
    parser.add_argument("--config", "-c", required=True, help="Percorso del file di configurazione")
    parser.add_argument("--pdf-dir", "-p", required=True, help="Directory dei PDF")
    parser.add_argument("--queries", "-q", required=True, help="File JSON con le query di test")
    parser.add_argument("--output", "-o", help="File di output per i risultati")
    parser.add_argument("--num-files", "-n", type=int, default=5, help="Numero di file da processare")
    parser.add_argument("--log-level", "-l", default="INFO", help="Livello di logging")
    
    args = parser.parse_args()
    
    # Configura il logging
    setup_logging(log_level=args.log_level)
    
    # Esegui il benchmark
    results = run_benchmark(
        config_path=args.config,
        pdf_dir=args.pdf_dir,
        queries_file=args.queries,
        output_file=args.output,
        num_files=args.num_files
    )
    
    # Stampa i risultati
    if results["vectorization"]["status"] == "success":
        print("\nRisultati vettorializzazione:")
        print(f"  File processati: {results['vectorization']['num_files']}")
        print(f"  Tempo estrazione: {results['vectorization']['extraction_time']:.2f} secondi")
        print(f"  Tempo embedding: {results['vectorization']['embedding_time']:.2f} secondi")
        print("  Tempi indicizzazione:")
        for name, time_value in results["vectorization"]["indexing_times"].items():
            print(f"    {name}: {time_value:.2f} secondi")
    
    if results["retrieval"]["status"] == "success":
        print("\nRisultati retrieval:")
        print(f"  Query: {results['retrieval']['num_queries']}")
        print(f"  Tempo ricerca medio: {results['retrieval']['search_time_avg']:.2f} secondi")
        print(f"  Tempo reranking medio: {results['retrieval']['rerank_time_avg']:.2f} secondi")
        print(f"  Risultati medi: {results['retrieval']['results_count_avg']:.2f}")
    
    if results["generation"]["status"] == "success":
        print("\nRisultati generazione:")
        print(f"  Query: {results['generation']['num_queries']}")
        print(f"  Tempo generazione medio: {results['generation']['generation_time_avg']:.2f} secondi")
        print(f"  Tempo validazione medio: {results['generation']['validation_time_avg']:.2f} secondi")
        print(f"  Token input medi: {results['generation']['token_input_avg']:.2f}")
        print(f"  Token output medi: {results['generation']['token_output_avg']:.2f}")


if __name__ == "__main__":
    main()
