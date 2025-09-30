#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per l'elaborazione completa dei file PDF nella cartella 'procedure sistema'.
Esegue: Ingestione, Arricchimento, Vettorializzazione e Indicizzazione.
"""

import os
import sys
import time
import logging
import argparse
from typing import List, Dict, Any, Optional
from glob import glob
from datetime import datetime

# Assicurati che la directory corrente sia nel path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Importa i moduli
print("Importo i moduli necessari...")
from core.logger import setup_logging, get_logger
from core.config import load_config
from core.embedder import Embedder
from ingest.pdf_processor import extract_text_from_pdf, process_pdf_directory
from ingest.chunking import chunk_text
from ingest.hybrid_chunking import hybrid_chunk_text
from enrichment.metadata import enrich_metadata
from enrichment.ner import extract_entities
from enrichment.knowledge_graph import build_document_graph, load_document_graph
from vectorstores.chroma_store import ChromaVectorStore
from vectorstores.faiss_store import FAISSVectorStore
from vectorstores.qdrant_store import QdrantVectorStore

# Configurazione logger
try:
    setup_logging(log_level="INFO")
    logger = get_logger("process_procedure_sistema")
except Exception as e:
    print(f"Errore nella configurazione del logger: {e}")
    logger = logging.getLogger("process_procedure_sistema")
    logging.basicConfig(level=logging.INFO, 
                      format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def find_pdf_files(directory: str) -> List[str]:
    """
    Trova tutti i file PDF in una directory e le sue sottodirectory.
    
    Args:
        directory: Directory da cercare
        
    Returns:
        List[str]: Lista di percorsi di file PDF
    """
    pattern = os.path.join(directory, "**", "*.pdf")
    pdf_files = glob(pattern, recursive=True)
    logger.info(f"Trovati {len(pdf_files)} file PDF in {directory}")
    return pdf_files

def ingest_pdf_files(pdf_files: List[str], ocr_enabled: bool = False) -> List[Dict[str, Any]]:
    """
    Estrae il testo dai file PDF.
    
    Args:
        pdf_files: Lista di percorsi di file PDF
        ocr_enabled: Se abilitare l'OCR
        
    Returns:
        List[Dict[str, Any]]: Lista di documenti elaborati
    """
    logger.info("Iniziando l'ingestione di PDF...")
    start_time = time.time()
    
    documents = []
    for i, pdf_file in enumerate(pdf_files):
        try:
            logger.info(f"Elaborazione del PDF {i+1}/{len(pdf_files)}: {pdf_file}")
            result = extract_text_from_pdf(
                pdf_path=pdf_file,
                ocr_enabled=ocr_enabled
            )
            
            documents.append({
                "text": result["text"],
                "metadata": {
                    "source": pdf_file,
                    **result["metadata"]
                },
                "pages": result["pages"]
            })
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione di {pdf_file}: {e}")
    
    elapsed_time = time.time() - start_time
    logger.info(f"Ingestione completata in {elapsed_time:.2f} secondi. Elaborati {len(documents)} documenti.")
    return documents

def chunk_documents(documents: List[Dict[str, Any]], use_hybrid: bool = True) -> List[Dict[str, Any]]:
    """
    Suddivide i documenti in chunk.
    
    Args:
        documents: Lista di documenti
        use_hybrid: Se utilizzare il chunking ibrido
        
    Returns:
        List[Dict[str, Any]]: Lista di chunk
    """
    logger.info("Iniziando il chunking dei documenti...")
    start_time = time.time()
    
    chunks = []
    for doc in documents:
        try:
            text = doc["text"]
            metadata = doc["metadata"]
            
            if use_hybrid:
                doc_chunks = hybrid_chunk_text(
                    text=text,
                    metadata=metadata,
                    chunk_size=800,
                    chunk_overlap=200
                )
            else:
                doc_chunks = chunk_text(
                    text=text,
                    metadata=metadata,
                    chunk_size=800,
                    chunk_overlap=200
                )
            
            chunks.extend(doc_chunks)
            
        except Exception as e:
            logger.error(f"Errore nel chunking del documento {metadata.get('source')}: {e}")
    
    elapsed_time = time.time() - start_time
    logger.info(f"Chunking completato in {elapsed_time:.2f} secondi. Creati {len(chunks)} chunk.")
    return chunks

def enrich_chunks(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Arricchisce i chunk con metadati e entità.
    
    Args:
        chunks: Lista di chunk
        
    Returns:
        List[Dict[str, Any]]: Lista di chunk arricchiti
    """
    logger.info("Iniziando l'arricchimento dei chunk...")
    start_time = time.time()
    
    enriched_chunks = []
    for i, chunk in enumerate(chunks):
        try:
            if i % 50 == 0:
                logger.info(f"Arricchimento del chunk {i+1}/{len(chunks)}")
            
            # Arricchisci metadati
            enriched_metadata = enrich_metadata(
                text=chunk["text"],
                metadata=chunk["metadata"]
            )
            
            # Estrai entità
            entities = extract_entities(chunk["text"])
            
            # Combina i risultati
            enriched_chunk = {
                "text": chunk["text"],
                "metadata": {
                    **enriched_metadata,
                    "entities": entities
                }
            }
            
            enriched_chunks.append(enriched_chunk)
            
        except Exception as e:
            logger.error(f"Errore nell'arricchimento del chunk {i}: {e}")
            # Includi il chunk originale se l'arricchimento fallisce
            enriched_chunks.append(chunk)
    
    elapsed_time = time.time() - start_time
    logger.info(f"Arricchimento completato in {elapsed_time:.2f} secondi.")
    return enriched_chunks

def build_knowledge_graph(pdf_files: List[str], output_file: str = "data/knowledge_graph.json") -> None:
    """
    Costruisce il grafo di conoscenza dai file PDF.
    
    Args:
        pdf_files: Lista di percorsi di file PDF
        output_file: Percorso del file di output
    """
    logger.info("Costruendo il grafo di conoscenza...")
    start_time = time.time()
    
    try:
        # Assicura che la directory di output esista
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        
        # Costruisci il grafo
        graph = build_document_graph(pdf_files, output_file)
        
        elapsed_time = time.time() - start_time
        logger.info(f"Grafo di conoscenza costruito in {elapsed_time:.2f} secondi. "
                  f"{len(graph.graph.nodes)} nodi, {len(graph.graph.edges)} relazioni.")
    
    except Exception as e:
        logger.error(f"Errore nella costruzione del grafo di conoscenza: {e}")

def vectorize_chunks(chunks: List[Dict[str, Any]], config, output_dir: str) -> None:
    """
    Vettorializza i chunk e li salva nel vector store.
    
    Args:
        chunks: Lista di chunk
        config: Configurazione
        output_dir: Directory di output
    """
    logger.info("Iniziando la vettorializzazione e indicizzazione...")
    start_time = time.time()
    
    try:
        # Crea l'embedder
        embedder = Embedder(config.embedding, config.ollama)
        
        # Crea il vector store in base alla configurazione
        store_config = config.vectorstore
        vector_store = None
        
        if store_config.type == "chroma":
            # Assicura che la directory di output esista
            chroma_dir = os.path.join(output_dir, "chroma_db")
            os.makedirs(chroma_dir, exist_ok=True)
            
            vector_store = ChromaVectorStore({
                "persist_directory": chroma_dir,
                "collection_name": "docs_high_quality",
                **store_config.params
            })
            
        elif store_config.type == "faiss":
            faiss_dir = os.path.join(output_dir, "faiss_index")
            os.makedirs(faiss_dir, exist_ok=True)
            
            vector_store = FAISSVectorStore({
                "index_path": os.path.join(faiss_dir, "index.faiss"),
                "metadatas_path": os.path.join(faiss_dir, "metadatas.json"),
                **store_config.params
            })
            
        elif store_config.type == "qdrant":
            qdrant_dir = os.path.join(output_dir, "qdrant_db")
            os.makedirs(qdrant_dir, exist_ok=True)
            
            vector_store = QdrantVectorStore({
                "path": qdrant_dir,
                "collection_name": "docs_high_quality",
                **store_config.params
            })
        
        if not vector_store:
            raise ValueError(f"Tipo di vector store non supportato: {store_config.type}")
        
        # Inizializza il vector store
        vector_store.initialize(config.embedding.dimension)
        
        # Calcola gli embedding e aggiunge al vector store
        logger.info(f"Aggiungendo {len(chunks)} chunk al vector store...")
        batch_size = 50  # Processa i chunk in batch per efficienza
        
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i+batch_size]
            logger.info(f"Elaborazione del batch {i//batch_size + 1}/{(len(chunks)-1)//batch_size + 1}...")
            
            # Estrai testi e metadati
            texts = [chunk["text"] for chunk in batch]
            metadatas = [chunk["metadata"] for chunk in batch]
            
            # Calcola gli embedding
            embeddings = embedder.embed_documents(texts)
            
            # Aggiungi al vector store
            vector_store.add_documents(texts=texts, embeddings=embeddings, metadatas=metadatas)
        
        # Salva il vector store
        if hasattr(vector_store, 'persist'):
            vector_store.persist()
            
        elapsed_time = time.time() - start_time
        logger.info(f"Vettorializzazione completata in {elapsed_time:.2f} secondi.")
        
    except Exception as e:
        logger.error(f"Errore nella vettorializzazione: {e}")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Elabora i file PDF nella cartella 'procedure sistema'.")
    parser.add_argument("--config", type=str, default="high", choices=["high", "medium", "small"],
                        help="Configurazione da utilizzare (default: high)")
    parser.add_argument("--output_dir", type=str, default="data",
                        help="Directory di output per i dati elaborati (default: data)")
    parser.add_argument("--ocr", action="store_true",
                        help="Abilita l'OCR per i documenti scansionati")
    parser.add_argument("--skip_graph", action="store_true",
                        help="Salta la costruzione del grafo di conoscenza")
    
    args = parser.parse_args()
    
    # Crea la directory di output
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Carica la configurazione
    config_name = f"{args.config}_chroma"
    config_path = os.path.join("configs", f"{config_name}.yaml")
    
    try:
        # Se il file di configurazione non esiste, crea una configurazione di default
        if not os.path.exists(config_path):
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            create_default_config(config_path, args.config)
        
        config = load_config(config_path)
    except Exception as e:
        logger.error(f"Errore nel caricamento della configurazione: {e}")
        logger.info("Utilizzo della configurazione di default HIGH")
        config = create_default_config(config_path, args.config)
    
    # Directory dei PDF
    pdf_dir = "procedure sistema"
    
    # Trova i file PDF
    pdf_files = find_pdf_files(pdf_dir)
    
    # 1. Ingestione
    documents = ingest_pdf_files(pdf_files, ocr_enabled=args.ocr)
    
    # 2. Chunking
    chunks = chunk_documents(documents, use_hybrid=True)
    
    # 3. Arricchimento
    enriched_chunks = enrich_chunks(chunks)
    
    # 4. Grafo di conoscenza
    if not args.skip_graph:
        graph_file = os.path.join(args.output_dir, "knowledge_graph.json")
        build_knowledge_graph(pdf_files, graph_file)
    
    # 5. Vettorializzazione e Indicizzazione
    vectorize_chunks(enriched_chunks, config, args.output_dir)
    
    logger.info("Processo completato con successo!")

def create_default_config(config_path: str, config_type: str = "high"):
    """
    Crea una configurazione di default.
    
    Args:
        config_path: Percorso del file di configurazione
        config_type: Tipo di configurazione (high, medium, small)
        
    Returns:
        La configurazione creata
    """
    from rag.core.config import AppConfig, EmbeddingConfig, OllamaConfig, VectorStoreConfig
    
    # Configurazione di base
    embedding_config = EmbeddingConfig(
        model="bge-m3",
        dimension=1024,
        normalize=True
    )
    
    ollama_config = OllamaConfig(
        base_url="http://localhost:11434",
        timeout=60
    )
    
    # Parametri specifici per il tipo di configurazione
    if config_type == "high":
        vector_store_config = VectorStoreConfig(
            type="chroma",
            params={
                "hnsw:M": 32,
                "hnsw:efConstruction": 200,
                "hnsw:efSearch": 64
            }
        )
    elif config_type == "medium":
        vector_store_config = VectorStoreConfig(
            type="qdrant",
            params={
                "hnsw:M": 16,
                "hnsw:efConstruction": 100,
                "hnsw:efSearch": 40
            }
        )
    else:  # small
        vector_store_config = VectorStoreConfig(
            type="faiss",
            params={
                "hnsw:M": 16,
                "hnsw:efConstruction": 100,
                "hnsw:efSearch": 50
            }
        )
    
    # Crea la configurazione
    config = AppConfig(
        embedding=embedding_config,
        ollama=ollama_config,
        vectorstore=vector_store_config
    )
    
    # Salva la configurazione
    if config_path:
        os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
        with open(config_path, "w") as f:
            f.write(config.to_yaml())
    
    return config

if __name__ == "__main__":
    main()
