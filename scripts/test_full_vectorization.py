#!/usr/bin/env python3
"""
Script di test per full_vectorization_new.py
Esegue una vettorializzazione su un subset di PDF per verifica funzionamento.
"""

import os
import sys
import logging
import argparse
import shutil
from pathlib import Path

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from tools.full_vectorization_new import ChromaVectorStore, FaissHnswStore, QdrantStore
from tools.full_vectorization_new import load_corpus_data, compute_embeddings
from rag_local.rag.embedder import Embedder
from rag_local.rag.config import load_config

# Costanti
TEST_PDF_DIR = "data/pdfs"
TEST_PERSIST_DIR = "bench_opt/test"
TEST_CORPUS_JSONL = "data/corpus.test.jsonl"
MAX_TEST_PDFS = 3  # Numero massimo di PDF da utilizzare per il test

def prepare_test_environment():
    """Prepara l'ambiente di test."""
    # Crea directory di test se non esiste
    os.makedirs(TEST_PERSIST_DIR, exist_ok=True)
    
    # Se la directory esiste già, rimuovi tutto
    for item in os.listdir(TEST_PERSIST_DIR):
        item_path = os.path.join(TEST_PERSIST_DIR, item)
        if os.path.isdir(item_path):
            shutil.rmtree(item_path)
        else:
            os.remove(item_path)
    
    # Crea sotto-directory
    os.makedirs(os.path.join(TEST_PERSIST_DIR, "chroma"), exist_ok=True)
    os.makedirs(os.path.join(TEST_PERSIST_DIR, "faiss"), exist_ok=True)
    
    # Copia un subset di PDF nella directory di test se necessario
    if not os.path.exists(TEST_PDF_DIR):
        logger.error(f"Directory PDF non trovata: {TEST_PDF_DIR}")
        sys.exit(1)
    
    # Verifica disponibilità di PDF
    pdf_files = [f for f in os.listdir(TEST_PDF_DIR) if f.lower().endswith('.pdf')]
    if not pdf_files:
        logger.error(f"Nessun PDF trovato in: {TEST_PDF_DIR}")
        sys.exit(1)
    
    logger.info(f"Trovati {len(pdf_files)} file PDF, usando i primi {min(MAX_TEST_PDFS, len(pdf_files))} per il test")
    
    return min(MAX_TEST_PDFS, len(pdf_files))

def run_test_vectorization(backend="all"):
    """
    Esegue una vettorializzazione di test.
    
    Args:
        backend: Backend da testare ("all", "chroma", "faiss" o "qdrant")
    """
    # Prepara ambiente di test
    num_pdfs = prepare_test_environment()
    logger.info(f"=== INIZIO TEST VETTORIALIZZAZIONE CON {num_pdfs} PDF ===")
    
    # Step 1: Carica o crea corpus
    logger.info("=== STEP 1: Caricamento corpus di test ===")
    ids, texts, metadatas = load_corpus_data(
        pdf_dir=TEST_PDF_DIR,
        corpus_jsonl_path=TEST_CORPUS_JSONL,
        reindex=True  # Forza la creazione di un nuovo corpus
    )
    
    # Limita il corpus ai primi N documenti per velocizzare il test
    max_docs = 100
    if len(ids) > max_docs:
        ids = ids[:max_docs]
        texts = texts[:max_docs]
        metadatas = metadatas[:max_docs]
        logger.info(f"Corpus limitato a {max_docs} documenti per il test")
    else:
        logger.info(f"Corpus di test: {len(ids)} documenti")
    
    # Step 2: Calcola embeddings
    logger.info("=== STEP 2: Calcolo embeddings di test ===")
    config = load_config("rag_local/config.smart.quality.yaml")
    # Accedi agli attributi dell'oggetto AppConfig
    embedder = Embedder(config.embedding, config.ollama)
    
    embeddings = compute_embeddings(
        embedder=embedder,
        texts=texts,
        normalize=True
    )
    
    logger.info(f"Calcolati {len(embeddings)} embedding")
    
    # Step 3: Inizializza e popola backend vettoriali
    logger.info("=== STEP 3: Test backend vettoriali ===")
    
    # Flag di successo
    success = {
        "chroma": False,
        "faiss": False,
        "qdrant": False
    }
    
    # Test ChromaDB
    if backend in ["all", "chroma"]:
        try:
            logger.info("--- Test ChromaDB ---")
            chroma_dir = os.path.join(TEST_PERSIST_DIR, "chroma")
            chroma_store = ChromaVectorStore(
                persist_dir=chroma_dir,
                collection_name="test_collection"
            )
            chroma_store.initialize(recreate=True)
            
            chroma_time = chroma_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"ChromaDB: inseriti {len(ids)} documenti in {chroma_time:.2f}s")
            
            # Test di ricerca
            query_vec = embeddings[0]  # Usa il primo embedding come query di test
            search_time, hits = chroma_store.search(query_vec, top_k=5)
            logger.info(f"ChromaDB: ricerca completata in {search_time:.4f}s, trovati {len(hits)} risultati")
            
            # Chiudi
            chroma_store.close()
            success["chroma"] = True
            logger.info("ChromaDB: test completato con successo")
        except Exception as e:
            logger.error(f"Errore test ChromaDB: {e}")
    
    # Test FAISS-HNSW
    if backend in ["all", "faiss"]:
        try:
            logger.info("--- Test FAISS-HNSW ---")
            faiss_dir = os.path.join(TEST_PERSIST_DIR, "faiss")
            faiss_store = FaissHnswStore(
                persist_dir=faiss_dir,
                index_name="test_index",
                dim=embeddings.shape[1]
            )
            faiss_store.initialize(recreate=True)
            
            faiss_time = faiss_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"FAISS: inseriti {len(ids)} documenti in {faiss_time:.2f}s")
            
            # Test di ricerca
            query_vec = embeddings[0]  # Usa il primo embedding come query di test
            search_time, hits = faiss_store.search(query_vec, top_k=5)
            logger.info(f"FAISS: ricerca completata in {search_time:.4f}s, trovati {len(hits)} risultati")
            
            # Chiudi
            faiss_store.close()
            success["faiss"] = True
            logger.info("FAISS: test completato con successo")
        except Exception as e:
            logger.error(f"Errore test FAISS: {e}")
    
    # Test Qdrant
    if backend in ["all", "qdrant"]:
        try:
            logger.info("--- Test Qdrant ---")
            qdrant_store = QdrantStore(
                collection_name="test_collection"
            )
            
            try:
                qdrant_store.initialize(dim=embeddings.shape[1], recreate=True)
                logger.info("Connessione a Qdrant stabilita")
            except ConnectionError as e:
                logger.error(f"Impossibile connettersi a Qdrant: {e}")
                logger.error("Assicurarsi che il server Qdrant sia in esecuzione sulla porta 6333")
                return
            
            qdrant_time = qdrant_store.add(ids, texts, metadatas, embeddings)
            logger.info(f"Qdrant: inseriti {len(ids)} documenti in {qdrant_time:.2f}s")
            
            # Test di ricerca
            query_vec = embeddings[0]  # Usa il primo embedding come query di test
            search_time, hits = qdrant_store.search(query_vec, top_k=5)
            logger.info(f"Qdrant: ricerca completata in {search_time:.4f}s, trovati {len(hits)} risultati")
            
            # Chiudi
            qdrant_store.close()
            success["qdrant"] = True
            logger.info("Qdrant: test completato con successo")
        except Exception as e:
            logger.error(f"Errore test Qdrant: {e}")
    
    # Riepilogo finale
    logger.info("=== RIEPILOGO TEST ===")
    for backend_name, status in success.items():
        if backend in ["all", backend_name]:
            logger.info(f"{backend_name.upper()}: {'SUCCESSO' if status else 'FALLITO'}")
    
    logger.info("=== TEST COMPLETATO ===")

def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(
        description="Test del modulo di vettorializzazione multi-backend"
    )
    parser.add_argument(
        "--backend",
        choices=["all", "chroma", "faiss", "qdrant"],
        default="all",
        help="Backend da testare (default: all)"
    )
    
    args = parser.parse_args()
    run_test_vectorization(args.backend)

if __name__ == "__main__":
    main()
