#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per popolare il vector store con i chunk vettorializzati.
"""

import os
import sys
import json
import logging
import argparse
from typing import List, Dict, Any, Optional
from glob import glob
import time

# Configurazione logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("populate_vectorstore")

# Aggiungi la directory principale al path
current_dir = os.path.abspath(os.path.dirname(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.insert(0, parent_dir)

# Prova a importare i moduli necessari
try:
    # Prima prova con i moduli direttamente
    from core.config import load_config
    from vectorstores.chroma_store import ChromaVectorStore
    from vectorstores.faiss_store import FAISSVectorStore
    from vectorstores.qdrant_store import QdrantVectorStore
except ImportError:
    try:
        # Prova con il namespace rag
        from rag.core.config import load_config
        from rag.vectorstores.chroma_store import ChromaVectorStore
        from rag.vectorstores.faiss_store import FAISSVectorStore
        from rag.vectorstores.qdrant_store import QdrantVectorStore
    except ImportError:
        logger.error("Impossibile importare i moduli di configurazione e vector store.")
        sys.exit(1)

def create_vector_store(config, vector_store_type: str, output_dir: str) -> Any:
    """
    Crea un vector store.
    
    Args:
        config: Configurazione
        vector_store_type: Tipo di vector store (chroma, faiss, qdrant)
        output_dir: Directory di output
        
    Returns:
        Any: Vector store
    """
    # Crea la directory di output se non esiste
    os.makedirs(output_dir, exist_ok=True)
    
    vector_store = None
    
    if vector_store_type == "chroma":
        # Ottieni i parametri HNSW
        hnsw_m = config.vectorstore.hnsw_m
        hnsw_ef_construction = config.vectorstore.hnsw_ef_construction
        hnsw_ef_search = config.vectorstore.hnsw_ef_search
        
        # Crea la directory specifica per ChromaDB
        chroma_dir = os.path.join(output_dir, "chroma")
        os.makedirs(chroma_dir, exist_ok=True)
        
        # Crea il vector store
        vector_store = ChromaVectorStore({
            "persist_directory": chroma_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized",
            "hnsw:M": hnsw_m,
            "hnsw:efConstruction": hnsw_ef_construction,
            "hnsw:efSearch": hnsw_ef_search,
            "anonymized_telemetry": False
        })
        
        logger.info(f"ChromaDB vector store creato in {chroma_dir}")
        
    elif vector_store_type == "faiss":
        # Crea la directory specifica per FAISS
        faiss_dir = os.path.join(output_dir, "faiss")
        os.makedirs(faiss_dir, exist_ok=True)
        
        # Crea il vector store
        vector_store = FAISSVectorStore({
            "index_path": os.path.join(faiss_dir, "index.faiss"),
            "metadatas_path": os.path.join(faiss_dir, "metadatas.json")
        })
        
        logger.info(f"FAISS vector store creato in {faiss_dir}")
        
    elif vector_store_type == "qdrant":
        # Ottieni i parametri HNSW
        hnsw_m = config.vectorstore.hnsw_m if hasattr(config.vectorstore, "hnsw_m") else 16
        hnsw_ef_construction = config.vectorstore.hnsw_ef_construction if hasattr(config.vectorstore, "hnsw_ef_construction") else 100
        hnsw_ef_search = config.vectorstore.hnsw_ef_search if hasattr(config.vectorstore, "hnsw_ef_search") else 40
        
        # Crea la directory specifica per Qdrant
        qdrant_dir = os.path.join(output_dir, "qdrant")
        os.makedirs(qdrant_dir, exist_ok=True)
        
        # Crea il vector store
        vector_store = QdrantVectorStore({
            "path": qdrant_dir,
            "collection_name": config.vectorstore.collection_name or "docs_optimized",
            "m": hnsw_m,
            "ef_construction": hnsw_ef_construction,
            "ef": hnsw_ef_search
        })
        
        logger.info(f"Qdrant vector store creato in {qdrant_dir}")
        
    else:
        logger.error(f"Tipo di vector store non supportato: {vector_store_type}")
    
    return vector_store

def populate_vector_store(vector_store: Any, input_files: List[str], dimension: int) -> None:
    """
    Popola il vector store con i chunk vettorializzati.
    
    Args:
        vector_store: Vector store
        input_files: Lista di file JSON contenenti i chunk vettorializzati
        dimension: Dimensione degli embedding
    """
    # Inizializza il vector store
    vector_store.initialize(dimension)
    
    # Processa ogni file
    total_chunks = 0
    for i, json_file in enumerate(input_files):
        logger.info(f"Elaborazione del file {i+1}/{len(input_files)}: {json_file}")
        
        try:
            # Carica i dati dei chunk vettorializzati
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            chunks = data.get("chunks", [])
            
            if not chunks:
                logger.warning(f"Nessun chunk trovato in {json_file}")
                continue
            
            # Estrai testi, embedding e metadati
            texts = []
            embeddings = []
            metadatas = []
            
            for chunk in chunks:
                text = chunk.get("text", "")
                embedding = chunk.get("embedding", [])
                metadata = chunk.get("metadata", {})
                
                # Assicurati che l'embedding abbia la dimensione corretta
                if len(embedding) == dimension:
                    texts.append(text)
                    embeddings.append(embedding)
                    metadatas.append(metadata)
                else:
                    logger.warning(f"Dimensione dell'embedding non valida: {len(embedding)} (attesa {dimension})")
            
            # Aggiungi i documenti al vector store in batch
            if texts:
                vector_store.add_documents(texts=texts, embeddings=embeddings, metadatas=metadatas)
                total_chunks += len(texts)
                logger.info(f"Aggiunti {len(texts)} chunk al vector store")
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione di {json_file}: {e}")
    
    # Salva il vector store
    try:
        if hasattr(vector_store, "persist"):
            vector_store.persist()
    except Exception as e:
        logger.error(f"Errore nel salvataggio del vector store: {e}")
    
    logger.info(f"Vector store popolato con {total_chunks} chunk totali.")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Popola il vector store con i chunk vettorializzati.")
    parser.add_argument("--input_dir", type=str, required=True,
                        help="Directory di input contenente i file JSON dei chunk vettorializzati")
    parser.add_argument("--config", type=str, default="high",
                        help="Tipo di configurazione (high, medium, small)")
    parser.add_argument("--vector_store", type=str, default="chroma",
                        help="Tipo di vector store (chroma, faiss, qdrant)")
    parser.add_argument("--output_dir", type=str, default="data/vector_stores",
                        help="Directory di output per il vector store")
    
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
    
    # Crea la directory di output
    vector_store_dir = os.path.join(args.output_dir, args.config)
    os.makedirs(vector_store_dir, exist_ok=True)
    
    # Crea il vector store
    vector_store = create_vector_store(
        config=config,
        vector_store_type=args.vector_store,
        output_dir=vector_store_dir
    )
    
    if not vector_store:
        logger.error("Impossibile creare il vector store.")
        sys.exit(1)
    
    # Cerca i file JSON dei chunk vettorializzati
    input_files = glob(os.path.join(args.input_dir, "*_vectors.json"))
    
    if not input_files:
        logger.error(f"Nessun file JSON di chunk vettorializzati trovato in {args.input_dir}")
        sys.exit(1)
    
    logger.info(f"Trovati {len(input_files)} file JSON di chunk vettorializzati.")
    
    # Popola il vector store
    start_time = time.time()
    populate_vector_store(
        vector_store=vector_store,
        input_files=input_files,
        dimension=config.embedding.dimension
    )
    elapsed_time = time.time() - start_time
    
    logger.info(f"Processo completato in {elapsed_time:.2f} secondi.")

if __name__ == "__main__":
    main()










