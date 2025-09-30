#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per eseguire test manuali di domande e risposte sul sistema RAG.
Utilizza le domande di test definite nel file JSON e mostra i risultati.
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
from rag.retrieval.hybrid_search import create_hybrid_searcher
from rag.retrieval.reranker import create_reranker
from rag.generation.llm import create_llm_manager
from rag.generation.prompt import create_prompt_manager
from rag.generation.validator import create_validator, validate_response
from rag.chat.archiver import archive_response

logger = logging.getLogger(__name__)

def load_test_questions(questions_file: str) -> List[Dict[str, Any]]:
    """
    Carica le domande di test da un file JSON.
    
    Args:
        questions_file: Percorso del file JSON
        
    Returns:
        List[Dict[str, Any]]: Lista di domande di test
    """
    try:
        with open(questions_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        if "tests" in data:
            return data["tests"]
        else:
            return data
    except Exception as e:
        logger.error(f"Errore nel caricamento delle domande di test: {e}")
        return []

def run_qa_test(
    config: AppConfig,
    questions: List[Dict[str, Any]],
    output_dir: Optional[str] = None,
    verbose: bool = False
) -> Dict[str, Any]:
    """
    Esegue test di domande e risposte.
    
    Args:
        config: Configurazione
        questions: Lista di domande di test
        output_dir: Directory di output per i risultati
        verbose: Se True, stampa i risultati dettagliati
        
    Returns:
        Dict[str, Any]: Risultati dei test
    """
    # Crea l'embedder
    embedder = Embedder(config.embedding, config.ollama)
    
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
        strategy=config.generation.validation_params.get("strategy", "term"),
        min_score=config.generation.validation_params.get("min_similarity", 0.7)
    )
    
    # Risultati
    results = {
        "timestamp": datetime.now().isoformat(),
        "config": config.to_dict(),
        "results": []
    }
    
    # Esegui i test
    for i, question in enumerate(questions):
        try:
            # Estrai i dati della domanda
            question_id = question.get("id", f"question_{i}")
            question_text = question.get("question", "")
            must_include = question.get("must_include", [])
            notes = question.get("notes", "")
            
            logger.info(f"Domanda {i+1}/{len(questions)}: {question_text}")
            
            if verbose:
                print(f"\nDomanda {i+1}/{len(questions)}: {question_text}")
                print(f"Note: {notes}")
                print(f"Termini da includere: {', '.join(must_include)}")
            
            # Misura il tempo di elaborazione
            start_time = time.time()
            
            # Recupera i documenti rilevanti
            results_search = searcher.search(
                query=question_text,
                k_dense=config.retrieval.top_k_dense,
                k_sparse=config.retrieval.top_k_sparse,
                k_hybrid=config.retrieval.top_k_rerank
            )
            
            # Riordina i risultati
            results_reranked = reranker.rerank(
                query=question_text,
                results=results_search,
                k=config.retrieval.top_k_rerank
            )
            
            # Ottieni il prompt
            prompt = prompt_manager.get_prompt(
                query=question_text,
                results=results_reranked
            )
            
            # Genera la risposta
            response = llm_manager.generate(
                prompt=prompt,
                model=config.generation.model,
                temperature=config.generation.temperature,
                max_tokens=config.generation.max_tokens
            )
            
            # Valida la risposta
            validation = validate_response(
                response=response.text,
                query=question_text,
                contexts=[{"text": r.text, "metadata": r.metadata} for r in results_reranked],
                must_include=must_include,
                strategy=config.generation.validation_params.get("strategy", "term")
            )
            
            # Tempo totale
            elapsed_time = time.time() - start_time
            
            # Risultato del test
            test_result = {
                "id": question_id,
                "question": question_text,
                "answer": response.text,
                "valid": validation.valid,
                "score": validation.score,
                "missing_terms": validation.missing_terms,
                "elapsed_time": elapsed_time,
                "tokens_input": response.tokens_input,
                "tokens_output": response.tokens_output,
                "contexts": [
                    {
                        "text": r.text,
                        "metadata": r.metadata,
                        "score": r.score
                    }
                    for r in results_reranked[:3]  # Includi solo i primi 3 contesti
                ]
            }
            
            results["results"].append(test_result)
            
            # Salva la risposta nell'archivio
            if output_dir:
                archive_response(
                    question=question_text,
                    answer=response.text,
                    contexts=[{"text": r.text, "metadata": r.metadata, "score": r.score} for r in results_reranked],
                    profile=os.path.basename(config.paths.config_file).replace(".yaml", ""),
                    metadata={
                        "id": question_id,
                        "valid": validation.valid,
                        "score": validation.score,
                        "missing_terms": validation.missing_terms,
                        "elapsed_time": elapsed_time,
                        "tokens_input": response.tokens_input,
                        "tokens_output": response.tokens_output
                    },
                    archive_dir=output_dir
                )
            
            # Stampa i risultati
            if verbose:
                print("\nRisposta:")
                print(response.text)
                print(f"\nValidazione: {'Valida' if validation.valid else 'Non valida'} (score: {validation.score:.2f})")
                if validation.missing_terms:
                    print(f"Termini mancanti: {', '.join(validation.missing_terms)}")
                print(f"Tempo: {elapsed_time:.2f} secondi")
                print(f"Token input: {response.tokens_input}, output: {response.tokens_output}")
                print("\nContesti principali:")
                for j, context in enumerate(test_result["contexts"]):
                    print(f"  {j+1}. {context['metadata'].get('source', 'N/A')} (score: {context['score']:.2f})")
                    if "page" in context["metadata"]:
                        print(f"     Pagina: {context['metadata']['page']}")
                    print(f"     Testo: {context['text'][:100]}...")
            else:
                status = "✅" if validation.valid else "❌"
                print(f"{status} {question_id}: {validation.score:.2f} in {elapsed_time:.2f}s")
        
        except Exception as e:
            logger.error(f"Errore nell'elaborazione della domanda '{question_text}': {e}")
            
            # Risultato di errore
            test_result = {
                "id": question.get("id", f"question_{i}"),
                "question": question.get("question", ""),
                "answer": f"Errore: {str(e)}",
                "valid": False,
                "score": 0.0,
                "missing_terms": question.get("must_include", []),
                "elapsed_time": 0.0,
                "tokens_input": 0,
                "tokens_output": 0,
                "contexts": []
            }
            
            results["results"].append(test_result)
            
            if verbose:
                print(f"\nErrore: {e}")
    
    # Calcola le statistiche
    valid_count = sum(1 for r in results["results"] if r["valid"])
    total_count = len(results["results"])
    avg_score = sum(r["score"] for r in results["results"]) / total_count if total_count > 0 else 0.0
    avg_time = sum(r["elapsed_time"] for r in results["results"]) / total_count if total_count > 0 else 0.0
    
    results["stats"] = {
        "valid_count": valid_count,
        "total_count": total_count,
        "success_rate": valid_count / total_count if total_count > 0 else 0.0,
        "avg_score": avg_score,
        "avg_time": avg_time
    }
    
    # Stampa le statistiche
    print("\nRisultati complessivi:")
    print(f"  Domande valide: {valid_count}/{total_count} ({results['stats']['success_rate']:.2%})")
    print(f"  Punteggio medio: {avg_score:.2f}")
    print(f"  Tempo medio: {avg_time:.2f} secondi")
    
    # Salva i risultati
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        
        output_file = os.path.join(
            output_dir, 
            f"test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Risultati salvati in {output_file}")
    
    return results


def main():
    """Funzione principale."""
    # Parsing degli argomenti
    parser = argparse.ArgumentParser(description="Test di domande e risposte")
    parser.add_argument("--config", "-c", required=True, help="Percorso del file di configurazione")
    parser.add_argument("--questions", "-q", required=True, help="File JSON con le domande di test")
    parser.add_argument("--output-dir", "-o", help="Directory di output per i risultati")
    parser.add_argument("--verbose", "-v", action="store_true", help="Stampa risultati dettagliati")
    parser.add_argument("--log-level", "-l", default="INFO", help="Livello di logging")
    
    args = parser.parse_args()
    
    # Configura il logging
    setup_logging(log_level=args.log_level)
    
    # Carica la configurazione
    config = load_config(args.config)
    
    # Carica le domande di test
    questions = load_test_questions(args.questions)
    
    if not questions:
        logger.error("Nessuna domanda di test trovata")
        return
    
    # Esegui i test
    run_qa_test(
        config=config,
        questions=questions,
        output_dir=args.output_dir,
        verbose=args.verbose
    )


if __name__ == "__main__":
    main()
