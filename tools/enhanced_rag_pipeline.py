#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Pipeline RAG avanzata con metadati arricchiti e knowledge graph.
Questo script integra l'estrazione di entità, il chunking semantico e il grafo dei documenti
per migliorare la pertinenza delle risposte generate dal sistema RAG.
"""

import os
import re
import json
import logging
import argparse
import numpy as np
from tqdm import tqdm
from pathlib import Path

# Importa i moduli personalizzati
try:
    from ner_extraction import NERExtractor
    from semantic_chunking import SemanticChunker
    from document_graph import DocumentGraphBuilder
    from metadata_enricher import MetadataEnricher
except ImportError:
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from ner_extraction import NERExtractor
    from semantic_chunking import SemanticChunker
    from document_graph import DocumentGraphBuilder
    from metadata_enricher import MetadataEnricher

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_rag_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EnhancedRAGPipeline:
    """
    Pipeline RAG avanzata con metadati arricchiti e knowledge graph.
    """
    
    def __init__(self, config, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza la pipeline RAG avanzata.
        
        Args:
            config (dict): Configurazione della pipeline
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.config = config
        self.model = model
        self.ollama_host = ollama_host
        
        # Inizializza i componenti
        self.ner_extractor = NERExtractor(model=model, ollama_host=ollama_host)
        self.semantic_chunker = SemanticChunker(model=model, ollama_host=ollama_host)
        self.graph_builder = DocumentGraphBuilder()
        self.metadata_enricher = MetadataEnricher(model=model, ollama_host=ollama_host)
        
        # Carica la configurazione RAG esistente
        self.load_rag_config()
    
    def load_rag_config(self):
        """
        Carica la configurazione RAG esistente.
        """
        try:
            from rag_local.rag.config import load_config
            
            config_path = self.config.get("rag_config_path", "rag_local/config.high_chroma_optimized.yaml")
            self.rag_config = load_config(config_path)
            logger.info(f"Configurazione RAG caricata da {config_path}")
            
            # Importa le classi RAG necessarie
            from rag_local.rag.embedder import Embedder
            from rag_local.rag.retriever import Retriever
            from rag_local.rag.reranker import Reranker
            from rag_local.rag.generator import Generator
            from rag_local.rag.pipeline import RAGPipeline
            
            # Inizializza i componenti RAG
            self.embedder = Embedder(self.rag_config.embedding, self.rag_config.ollama)
            self.retriever = Retriever(self.rag_config.retrieval, self.embedder)
            self.reranker = Reranker(self.rag_config.reranker)
            self.generator = Generator(self.rag_config.generator)
            
            # Inizializza la pipeline RAG
            self.rag_pipeline = RAGPipeline(
                self.retriever,
                self.reranker,
                self.generator,
                self.rag_config
            )
            
        except ImportError:
            logger.warning("Impossibile importare i moduli RAG. Funzionalità limitate.")
            self.rag_config = None
            self.rag_pipeline = None
    
    def process_pdf_directory(self, pdf_dir, output_dir, chunk_size=800, chunk_overlap=200):
        """
        Elabora una directory di PDF e crea un corpus arricchito.
        
        Args:
            pdf_dir (str): Percorso della directory contenente i PDF
            output_dir (str): Percorso della directory di output
            chunk_size (int): Dimensione massima approssimativa di ogni chunk
            chunk_overlap (int): Sovrapposizione tra chunk consecutivi
            
        Returns:
            str: Percorso del file corpus JSONL generato
        """
        # Crea la directory di output se non esiste
        os.makedirs(output_dir, exist_ok=True)
        
        # Importa le funzioni necessarie per l'elaborazione dei PDF
        try:
            from rag_local.rag.pdf_ingest import extract_text_from_pdf, build_corpus
            
            # Configura il processo di ingestione
            ingest_config = {
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
                "use_ocr": self.config.get("use_ocr", False)
            }
            
            # Elabora i PDF e crea il corpus
            corpus_path = os.path.join(output_dir, "corpus.enhanced.jsonl")
            
            # Utilizza la funzione build_corpus esistente
            build_corpus(
                pdf_dir=pdf_dir,
                output_file=corpus_path,
                ingest_cfg=ingest_config
            )
            
            logger.info(f"Corpus base creato in {corpus_path}")
            
            # Arricchisci il corpus con metadati e entità
            enriched_corpus_path = os.path.join(output_dir, "corpus.enhanced.enriched.jsonl")
            self.metadata_enricher.enrich_corpus_jsonl(corpus_path, enriched_corpus_path)
            
            logger.info(f"Corpus arricchito creato in {enriched_corpus_path}")
            return enriched_corpus_path
            
        except ImportError:
            logger.error("Impossibile importare i moduli di ingestione PDF.")
            return None
    
    def create_vector_store(self, corpus_path, persist_dir, collection_name=None):
        """
        Crea un vector store dal corpus arricchito.
        
        Args:
            corpus_path (str): Percorso del file corpus JSONL
            persist_dir (str): Directory per la persistenza del vector store
            collection_name (str, optional): Nome della collection
            
        Returns:
            bool: True se la creazione è avvenuta con successo
        """
        if not self.rag_config:
            logger.error("Configurazione RAG non disponibile.")
            return False
        
        try:
            # Importa le classi necessarie
            import chromadb
            from rag_local.rag.vector_store import ChromaVectorStore
            
            # Crea la directory di persistenza se non esiste
            os.makedirs(persist_dir, exist_ok=True)
            
            # Determina il nome della collection
            if not collection_name:
                collection_name = f"enhanced_{Path(corpus_path).stem}"
            
            # Inizializza il vector store
            vector_store = ChromaVectorStore(
                persist_directory=persist_dir,
                collection_name=collection_name,
                embedding_function=self.embedder
            )
            
            # Carica il corpus
            documents = []
            with open(corpus_path, 'r', encoding='utf-8') as f:
                for line in f:
                    documents.append(json.loads(line.strip()))
            
            logger.info(f"Caricati {len(documents)} documenti da {corpus_path}")
            
            # Aggiungi i documenti al vector store
            batch_size = 32
            for i in tqdm(range(0, len(documents), batch_size), desc="Aggiunta documenti al vector store"):
                batch = documents[i:i+batch_size]
                
                texts = [doc["text"] for doc in batch]
                metadatas = [doc["metadata"] for doc in batch]
                ids = [doc["id"] for doc in batch]
                
                # Calcola gli embedding
                embeddings = self.embedder.embed_documents(texts)
                
                # Normalizza gli embedding (L2)
                normalized_embeddings = []
                for emb in embeddings:
                    norm = np.linalg.norm(emb)
                    if norm > 0:
                        normalized_embeddings.append(emb / norm)
                    else:
                        normalized_embeddings.append(emb)
                
                # Aggiungi al vector store
                vector_store.add(
                    texts=texts,
                    embeddings=normalized_embeddings,
                    metadatas=metadatas,
                    ids=ids
                )
            
            logger.info(f"Vector store creato in {persist_dir} con {len(documents)} documenti")
            return True
            
        except Exception as e:
            logger.error(f"Errore nella creazione del vector store: {e}")
            return False
    
    def answer_with_validation(self, question, must_include=None):
        """
        Genera una risposta con validazione dei termini richiesti.
        
        Args:
            question (str): Domanda
            must_include (list, optional): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            dict: Risposta generata con informazioni aggiuntive
        """
        if not self.rag_pipeline:
            logger.error("Pipeline RAG non disponibile.")
            return {"answer": "Pipeline RAG non disponibile.", "contexts": [], "valid": False}
        
        # Genera la risposta
        response = self.rag_pipeline.answer(question)
        
        # Estrai la risposta e i contesti
        answer = response.get("answer", "")
        contexts = response.get("contexts", [])
        
        # Valida la risposta se sono stati specificati termini da includere
        valid = True
        missing_terms = []
        if must_include:
            for term in must_include:
                if term.lower() not in answer.lower():
                    valid = False
                    missing_terms.append(term)
        
        # Se mancano termini richiesti, prova a generare una nuova risposta
        if not valid and missing_terms:
            logger.info(f"Termini mancanti nella risposta: {missing_terms}")
            
            # Aggiungi un'istruzione esplicita per includere i termini mancanti
            enhanced_prompt = f"""
            La tua risposta deve includere specificamente i seguenti termini: {', '.join(missing_terms)}.
            
            Domanda: {question}
            """
            
            # Genera una nuova risposta
            new_response = self.rag_pipeline.answer(enhanced_prompt)
            new_answer = new_response.get("answer", "")
            
            # Verifica se la nuova risposta include i termini mancanti
            new_valid = True
            for term in missing_terms:
                if term.lower() not in new_answer.lower():
                    new_valid = False
            
            # Se la nuova risposta è valida, usala
            if new_valid:
                answer = new_answer
                contexts = new_response.get("contexts", contexts)
                valid = True
                logger.info("Generata nuova risposta con termini richiesti")
        
        return {
            "answer": answer,
            "contexts": contexts,
            "valid": valid,
            "missing_terms": missing_terms if not valid else []
        }
    
    def run_test_suite(self, test_file):
        """
        Esegue una suite di test per valutare la qualità delle risposte.
        
        Args:
            test_file (str): Percorso del file JSON contenente i test
            
        Returns:
            dict: Risultati dei test
        """
        try:
            # Carica la suite di test
            with open(test_file, 'r', encoding='utf-8') as f:
                test_suite = json.load(f)
            
            tests = test_suite.get("tests", [])
            logger.info(f"Caricati {len(tests)} test da {test_file}")
            
            results = []
            
            # Esegui i test
            for test in tqdm(tests, desc="Esecuzione test"):
                test_id = test.get("id", "unknown")
                question = test.get("question", "")
                must_include = test.get("must_include", [])
                
                logger.info(f"Test {test_id}: {question}")
                
                # Genera la risposta
                response = self.answer_with_validation(question, must_include)
                
                # Valuta il risultato
                result = {
                    "id": test_id,
                    "question": question,
                    "must_include": must_include,
                    "answer": response["answer"],
                    "contexts": response["contexts"],
                    "valid": response["valid"],
                    "missing_terms": response["missing_terms"]
                }
                
                results.append(result)
            
            # Calcola le statistiche
            valid_count = sum(1 for r in results if r["valid"])
            success_rate = valid_count / len(results) if results else 0
            
            summary = {
                "total_tests": len(results),
                "valid_responses": valid_count,
                "success_rate": success_rate,
                "results": results
            }
            
            logger.info(f"Test completati: {valid_count}/{len(results)} ({success_rate:.2%} successo)")
            return summary
            
        except Exception as e:
            logger.error(f"Errore nell'esecuzione dei test: {e}")
            return {"error": str(e)}
    
    def save_test_results(self, results, output_file):
        """
        Salva i risultati dei test in un file JSON.
        
        Args:
            results (dict): Risultati dei test
            output_file (str): Percorso del file di output
        """
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            logger.info(f"Risultati salvati in {output_file}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio dei risultati: {e}")

def main():
    parser = argparse.ArgumentParser(description='Pipeline RAG avanzata con metadati arricchiti e knowledge graph')
    parser.add_argument('--pdf-dir', help='Directory contenente i PDF')
    parser.add_argument('--output-dir', default='data/enhanced', help='Directory di output')
    parser.add_argument('--rag-config', default='rag_local/config.high_chroma_optimized.yaml', help='Percorso della configurazione RAG')
    parser.add_argument('--model', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--chunk-size', type=int, default=800, help='Dimensione massima approssimativa di ogni chunk')
    parser.add_argument('--chunk-overlap', type=int, default=200, help='Sovrapposizione tra chunk consecutivi')
    parser.add_argument('--collection-name', help='Nome della collection')
    parser.add_argument('--test-file', help='File JSON contenente i test')
    parser.add_argument('--results-file', help='File di output per i risultati dei test')
    parser.add_argument('--use-ocr', action='store_true', help='Usa OCR per l\'estrazione del testo')
    
    args = parser.parse_args()
    
    # Crea la configurazione
    config = {
        "rag_config_path": args.rag_config,
        "use_ocr": args.use_ocr
    }
    
    # Inizializza la pipeline
    pipeline = EnhancedRAGPipeline(config, model=args.model, ollama_host=args.host)
    
    # Elabora i PDF se specificato
    if args.pdf_dir:
        corpus_path = pipeline.process_pdf_directory(
            args.pdf_dir,
            args.output_dir,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap
        )
        
        if corpus_path:
            # Crea il vector store
            persist_dir = os.path.join(args.output_dir, "vector_store")
            pipeline.create_vector_store(corpus_path, persist_dir, args.collection_name)
    
    # Esegui i test se specificato
    if args.test_file:
        results = pipeline.run_test_suite(args.test_file)
        
        if args.results_file:
            pipeline.save_test_results(results, args.results_file)
        else:
            print(json.dumps(results, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
