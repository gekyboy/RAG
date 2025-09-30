#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per la vettorializzazione di documenti PDF.
Estrae il testo, calcola gli embedding e popola il vector store.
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
from rag.core.embedder import Embedder, EmbeddingResult
from rag.vectorstores.chroma_store import ChromaVectorStore
from rag.vectorstores.faiss_store import FaissVectorStore
from rag.vectorstores.qdrant_store import QdrantVectorStore
from rag.ingest.pdf_processor import extract_text_from_pdf, process_pdf_directory
from rag.ingest.chunking import chunk_text
from rag.ingest.semantic_chunking import semantic_chunking
from rag.ingest.hybrid_chunking import hybrid_chunking
from rag.enrichment.metadata import enrich_metadata
from rag.enrichment.ner import extract_entities
from rag.enrichment.knowledge_graph import build_document_graph

logger = logging.getLogger(__name__)

def vectorize_documents(
    config: AppConfig,
    pdf_dir: str,
    output_corpus: Optional[str] = None,
    recreate_collection: bool = False
) -> Dict[str, Any]:
    """
    Vettorializza i documenti PDF.
    
    Args:
        config: Configurazione
        pdf_dir: Directory dei PDF
        output_corpus: File di output per il corpus
        recreate_collection: Se True, ricrea la collezione
        
    Returns:
        Dict[str, Any]: Risultati della vettorializzazione
    """
    # Misura il tempo di elaborazione
    start_time = time.time()
    
    # Estrai il testo dai PDF
    logger.info(f"Estrazione testo da {pdf_dir}")
    
    extraction_start = time.time()
    extraction_result = process_pdf_directory(
        pdf_dir=pdf_dir,
        ocr_enabled=config.ingestion.pdf_processor.ocr_enabled,
        ocr_lang=config.ingestion.pdf_processor.ocr_lang
    )
    extraction_time = time.time() - extraction_start
    
    # Costruisci il grafo di conoscenza
    if config.ingestion.metadata_enrichment.knowledge_graph_enabled:
        logger.info("Costruzione grafo di conoscenza")
        graph = build_document_graph(extraction_result["documents"])
    else:
        graph = None
    
    # Chunking del testo
    logger.info("Chunking del testo")
    
    chunking_start = time.time()
    chunks = []
    
    chunking_strategy = config.ingestion.chunking.plugin
    
    for doc in extraction_result["documents"]:
        try:
            if chunking_strategy == "semantic_chunking":
                # Chunking semantico
                doc_chunks = semantic_chunking(
                    text=doc["text"],
                    metadata=doc["metadata"],
                    llm_model=config.ingestion.chunking.semantic_chunking_llm,
                    min_chunk_size=config.ingestion.chunking.semantic_chunking_min_size,
                    max_chunk_size=config.ingestion.chunking.semantic_chunking_max_size,
                    threshold=config.ingestion.chunking.semantic_chunking_threshold
                )
            elif chunking_strategy == "hybrid_chunking":
                # Chunking ibrido
                doc_chunks = hybrid_chunking(
                    text=doc["text"],
                    metadata=doc["metadata"],
                    llm_model=config.ingestion.chunking.semantic_chunking_llm,
                    chunk_size=config.ingestion.chunking.default_chunk_size,
                    chunk_overlap=config.ingestion.chunking.default_chunk_overlap,
                    min_chunk_size=config.ingestion.chunking.semantic_chunking_min_size,
                    max_chunk_size=config.ingestion.chunking.semantic_chunking_max_size
                )
            else:
                # Chunking predefinito
                doc_chunks = chunk_text(
                    text=doc["text"],
                    metadata=doc["metadata"],
                    chunk_size=config.ingestion.chunking.default_chunk_size,
                    chunk_overlap=config.ingestion.chunking.default_chunk_overlap
                )
            
            chunks.extend(doc_chunks)
        except Exception as e:
            logger.error(f"Errore nel chunking del documento {doc['metadata'].get('source')}: {e}")
    
    chunking_time = time.time() - chunking_start
    
    # Arricchimento dei metadati
    logger.info("Arricchimento metadati")
    
    enrichment_start = time.time()
    
    for i, chunk in enumerate(chunks):
        try:
            # Estrai entità
            entities = extract_entities(
                text=chunk["text"],
                regex_patterns=config.ingestion.metadata_enrichment.ner_regex_patterns,
                llm_model=config.ingestion.metadata_enrichment.ner_llm,
                use_llm=config.ingestion.metadata_enrichment.use_llm_ner
            )
            
            # Arricchisci i metadati
            enriched_metadata = enrich_metadata(
                text=chunk["text"],
                metadata=chunk["metadata"],
                entities=entities,
                knowledge_graph=graph
            )
            
            # Aggiorna i metadati
            chunk["metadata"] = enriched_metadata
            
            # Assicurati che ci sia un ID univoco
            if "id" not in chunk["metadata"]:
                chunk["metadata"]["id"] = f"chunk_{i}"
        except Exception as e:
            logger.error(f"Errore nell'arricchimento dei metadati per il chunk {i}: {e}")
    
    enrichment_time = time.time() - enrichment_start
    
    # Salva il corpus
    if output_corpus:
        logger.info(f"Salvataggio corpus in {output_corpus}")
        
        os.makedirs(os.path.dirname(os.path.abspath(output_corpus)), exist_ok=True)
        
        with open(output_corpus, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    
    # Calcola gli embedding
    logger.info("Calcolo embedding")
    
    embedding_start = time.time()
    
    # Crea l'embedder
    embedder = Embedder(config.embedding, config.ollama)
    
    # Calcola gli embedding
    embedding_results = []
    
    for chunk in chunks:
        try:
            result = embedder.embed_text(chunk["text"], chunk["metadata"])
            embedding_results.append(result)
        except Exception as e:
            logger.error(f"Errore nel calcolo dell'embedding: {e}")
    
    embedding_time = time.time() - embedding_start
    
    # Popola il vector store
    logger.info("Popolamento vector store")
    
    indexing_start = time.time()
    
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
    vector_store.initialize(
        dimension=config.embedding.dimension,
        recreate=recreate_collection
    )
    
    # Aggiungi gli embedding
    vector_store.add_embedding_results(embedding_results)
    
    indexing_time = time.time() - indexing_start
    
    # Tempo totale
    total_time = time.time() - start_time
    
    # Risultati
    return {
        "status": "success",
        "num_documents": len(extraction_result["documents"]),
        "num_chunks": len(chunks),
        "num_embeddings": len(embedding_results),
        "extraction_time": extraction_time,
        "chunking_time": chunking_time,
        "enrichment_time": enrichment_time,
        "embedding_time": embedding_time,
        "indexing_time": indexing_time,
        "total_time": total_time,
        "vector_store": {
            "type": vector_store_type,
            "collection": config.vectorstore.collection_name,
            "size": vector_store.get_size()
        }
    }


def main():
    """Funzione principale."""
    # Parsing degli argomenti
    parser = argparse.ArgumentParser(description="Vettorializzazione di documenti PDF")
    parser.add_argument("--config", "-c", required=True, help="Percorso del file di configurazione")
    parser.add_argument("--pdf-dir", "-p", required=True, help="Directory dei PDF")
    parser.add_argument("--output-corpus", "-o", help="File di output per il corpus")
    parser.add_argument("--recreate", "-r", action="store_true", help="Ricrea la collezione")
    parser.add_argument("--log-level", "-l", default="INFO", help="Livello di logging")
    
    args = parser.parse_args()
    
    # Configura il logging
    setup_logging(log_level=args.log_level)
    
    # Carica la configurazione
    config = load_config(args.config)
    
    # Vettorializza i documenti
    results = vectorize_documents(
        config=config,
        pdf_dir=args.pdf_dir,
        output_corpus=args.output_corpus,
        recreate_collection=args.recreate
    )
    
    # Stampa i risultati
    if results["status"] == "success":
        print("\nVettorializzazione completata con successo:")
        print(f"  Documenti processati: {results['num_documents']}")
        print(f"  Chunk creati: {results['num_chunks']}")
        print(f"  Embedding calcolati: {results['num_embeddings']}")
        print(f"  Tempo totale: {results['total_time']:.2f} secondi")
        print(f"  Vector store: {results['vector_store']['type']}, collezione: {results['vector_store']['collection']}")
        print(f"  Dimensione vector store: {results['vector_store']['size']} elementi")
    else:
        print(f"\nErrore nella vettorializzazione: {results['message']}")


if __name__ == "__main__":
    main()
