#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Orchestratore per il processo RAG completo.
Gestisce l'esecuzione sequenziale delle fasi con ottimizzazione della memoria.

Ispirato all'approccio efficiente di enhanced_metadata.py, questo orchestratore:
1. Elabora i documenti uno alla volta
2. Libera la memoria dopo ogni fase
3. Utilizza file JSONL temporanei per risultati intermedi
4. Monitora l'utilizzo della memoria
"""

import os
import sys
import json
import time
import logging
import gc
import psutil
from typing import List, Dict, Any, Optional, Callable, Union
from datetime import datetime
from tqdm import tqdm
from pathlib import Path

# Configura il logging
from core.logger import setup_logging, get_component_logger

# Ottieni il logger
try:
    logger = get_component_logger("orchestrator")
except:
    logging.basicConfig(level=logging.INFO, 
                      format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger("orchestrator")

class RAGPhase:
    """Classe base per una fase del processo RAG."""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Inizializza una fase del processo RAG.
        
        Args:
            name: Nome della fase
            config: Configurazione della fase
        """
        self.name = name
        self.config = config
        
    def process_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Elabora un singolo documento.
        
        Args:
            document: Documento da elaborare
            
        Returns:
            Dict[str, Any]: Documento elaborato
        """
        raise NotImplementedError("Metodo da implementare nelle sottoclassi")
    
    def cleanup(self):
        """Esegue la pulizia delle risorse."""
        gc.collect()


class RAGOrchestrator:
    """
    Orchestratore per il processo RAG completo.
    Gestisce l'esecuzione sequenziale delle fasi con ottimizzazione della memoria.
    """
    
    def __init__(self, config_path: str):
        """
        Inizializza l'orchestratore.
        
        Args:
            config_path: Percorso al file di configurazione
        """
        from core.config import load_config
        
        self.config = load_config(config_path)
        self.phases = []
        self.temp_dir = self.config.paths.get("temp_dir", "temp")
        self.output_dir = self.config.paths.get("output_dir", "output")
        
        # Crea le directory temporanee e di output
        os.makedirs(self.temp_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Statistiche
        self.stats = {
            "start_time": time.time(),
            "documents_processed": 0,
            "documents_failed": 0,
            "memory_usage": []
        }
        
    def add_phase(self, phase: RAGPhase):
        """
        Aggiunge una fase al processo.
        
        Args:
            phase: Fase da aggiungere
        """
        self.phases.append(phase)
        logger.info(f"Aggiunta fase: {phase.name}")
        
    def log_memory_usage(self):
        """Registra l'utilizzo corrente della memoria."""
        process = psutil.Process(os.getpid())
        mem_info = process.memory_info()
        memory_mb = mem_info.rss / (1024 * 1024)
        
        self.stats["memory_usage"].append({
            "timestamp": time.time(),
            "memory_mb": memory_mb
        })
        
        logger.info(f"Utilizzo memoria: {memory_mb:.2f} MB")
        return memory_mb
        
    def process_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Elabora un singolo documento attraverso tutte le fasi.
        
        Args:
            document: Documento da elaborare
            
        Returns:
            Dict[str, Any]: Documento elaborato
        """
        result = document
        
        for phase in self.phases:
            try:
                logger.debug(f"Esecuzione fase {phase.name} per documento {document.get('metadata', {}).get('source', 'sconosciuto')}")
                result = phase.process_document(result)
                
                # Pulizia dopo ogni fase
                phase.cleanup()
                self.log_memory_usage()
                
            except Exception as e:
                logger.error(f"Errore nella fase {phase.name}: {e}")
                return {
                    "metadata": document.get("metadata", {}),
                    "error": str(e),
                    "phase": phase.name,
                    "success": False
                }
        
        return result
    
    def process_jsonl(self, input_file: str, output_file: str) -> Dict[str, Any]:
        """
        Elabora un file JSONL, un documento alla volta.
        
        Args:
            input_file: File JSONL di input
            output_file: File JSONL di output
            
        Returns:
            Dict[str, Any]: Statistiche di elaborazione
        """
        if not os.path.exists(input_file):
            logger.error(f"File non trovato: {input_file}")
            return {"success": False, "error": f"File non trovato: {input_file}"}
        
        start_time = time.time()
        documents_processed = 0
        documents_failed = 0
        
        try:
            # Conta il numero di documenti
            with open(input_file, 'r', encoding='utf-8') as f:
                num_documents = sum(1 for _ in f)
                
            # Elabora i documenti
            with open(input_file, 'r', encoding='utf-8') as fin, \
                 open(output_file, 'w', encoding='utf-8') as fout:
                
                for line in tqdm(fin, total=num_documents, desc=f"Elaborazione documenti"):
                    # Elabora un documento alla volta
                    try:
                        document = json.loads(line.strip())
                        
                        # Elabora il documento
                        result = self.process_document(document)
                        
                        # Scrivi il risultato
                        fout.write(json.dumps(result, ensure_ascii=False) + '\n')
                        
                        # Aggiorna le statistiche
                        if result.get("success", True):
                            documents_processed += 1
                        else:
                            documents_failed += 1
                            
                    except Exception as e:
                        logger.error(f"Errore nell'elaborazione del documento: {e}")
                        documents_failed += 1
                        
                    # Forza garbage collection
                    gc.collect()
                    
            end_time = time.time()
            
            # Aggiorna le statistiche
            self.stats["documents_processed"] += documents_processed
            self.stats["documents_failed"] += documents_failed
            
            return {
                "success": True,
                "input_file": input_file,
                "output_file": output_file,
                "documents_processed": documents_processed,
                "documents_failed": documents_failed,
                "processing_time": end_time - start_time
            }
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione del file JSONL: {e}")
            return {
                "success": False,
                "input_file": input_file,
                "output_file": output_file,
                "error": str(e)
            }
    
    def process_pdf_directory(self, pdf_dir: str, output_jsonl: str, max_files: Optional[int] = None) -> Dict[str, Any]:
        """
        Elabora una directory di file PDF e salva i risultati in un file JSONL.
        
        Args:
            pdf_dir: Directory contenente i file PDF
            output_jsonl: File JSONL di output
            max_files: Numero massimo di file da elaborare
            
        Returns:
            Dict[str, Any]: Statistiche di elaborazione
        """
        from ingest.pdf_processor import extract_text_from_pdf
        
        if not os.path.exists(pdf_dir):
            logger.error(f"Directory non trovata: {pdf_dir}")
            return {"success": False, "error": f"Directory non trovata: {pdf_dir}"}
        
        # Trova tutti i file PDF
        pdf_files = []
        for root, _, files in os.walk(pdf_dir):
            for file in files:
                if file.lower().endswith(".pdf"):
                    pdf_files.append(os.path.join(root, file))
        
        # Limita il numero di file se specificato
        if max_files is not None and max_files > 0:
            pdf_files = pdf_files[:max_files]
            
        logger.info(f"Trovati {len(pdf_files)} file PDF in {pdf_dir}")
        
        # Elabora i file PDF
        start_time = time.time()
        documents_processed = 0
        documents_failed = 0
        
        try:
            with open(output_jsonl, 'w', encoding='utf-8') as f:
                for pdf_file in tqdm(pdf_files, desc="Estrazione testo da PDF"):
                    try:
                        # Estrai il testo dal PDF
                        result = extract_text_from_pdf(
                            pdf_path=pdf_file,
                            ocr_enabled=self.config.ingest.get("pdf_ocr_enabled", False)
                        )
                        
                        # Crea il documento
                        document = {
                            "text": result["text"],
                            "metadata": {
                                "source": pdf_file,
                                **result["metadata"]
                            },
                            "success": True
                        }
                        
                        # Scrivi il documento
                        f.write(json.dumps(document, ensure_ascii=False) + '\n')
                        
                        # Aggiorna le statistiche
                        documents_processed += 1
                        
                    except Exception as e:
                        logger.error(f"Errore nell'estrazione del testo da {pdf_file}: {e}")
                        
                        # Scrivi un documento di errore
                        error_doc = {
                            "text": "",
                            "metadata": {
                                "source": pdf_file
                            },
                            "error": str(e),
                            "success": False
                        }
                        f.write(json.dumps(error_doc, ensure_ascii=False) + '\n')
                        
                        documents_failed += 1
                    
                    # Forza garbage collection
                    gc.collect()
                    self.log_memory_usage()
                    
            end_time = time.time()
            
            # Aggiorna le statistiche
            self.stats["documents_processed"] += documents_processed
            self.stats["documents_failed"] += documents_failed
            
            return {
                "success": True,
                "pdf_dir": pdf_dir,
                "output_jsonl": output_jsonl,
                "documents_processed": documents_processed,
                "documents_failed": documents_failed,
                "processing_time": end_time - start_time
            }
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione della directory PDF: {e}")
            return {
                "success": False,
                "pdf_dir": pdf_dir,
                "output_jsonl": output_jsonl,
                "error": str(e)
            }
    
    def run_pipeline(self, pdf_dir: str, phases: List[str] = None) -> Dict[str, Any]:
        """
        Esegue l'intera pipeline RAG.
        
        Args:
            pdf_dir: Directory contenente i file PDF
            phases: Fasi da eseguire (se None, esegue tutte le fasi)
            
        Returns:
            Dict[str, Any]: Statistiche di elaborazione
        """
        # Imposta le fasi da eseguire
        all_phases = ["ingest", "chunk", "enrich", "vectorize", "index"]
        phases_to_run = phases or all_phases
        
        logger.info(f"Avvio pipeline RAG con fasi: {', '.join(phases_to_run)}")
        
        # Crea i percorsi dei file temporanei
        temp_files = {
            "ingest": os.path.join(self.temp_dir, "ingest.jsonl"),
            "chunk": os.path.join(self.temp_dir, "chunk.jsonl"),
            "enrich": os.path.join(self.temp_dir, "enrich.jsonl"),
            "vectorize": os.path.join(self.temp_dir, "vectorize.jsonl"),
            "index": os.path.join(self.output_dir, "indexed_corpus.jsonl")
        }
        
        # Esegui le fasi
        results = {}
        current_input = None
        
        # Fase di ingestione
        if "ingest" in phases_to_run:
            logger.info("Esecuzione fase: ingest")
            result = self.process_pdf_directory(pdf_dir, temp_files["ingest"])
            results["ingest"] = result
            current_input = temp_files["ingest"]
            
        # Fase di chunking
        if "chunk" in phases_to_run and current_input:
            logger.info("Esecuzione fase: chunk")
            result = self.process_jsonl(current_input, temp_files["chunk"])
            results["chunk"] = result
            current_input = temp_files["chunk"]
            
        # Fase di arricchimento
        if "enrich" in phases_to_run and current_input:
            logger.info("Esecuzione fase: enrich")
            result = self.process_jsonl(current_input, temp_files["enrich"])
            results["enrich"] = result
            current_input = temp_files["enrich"]
            
        # Fase di vettorializzazione
        if "vectorize" in phases_to_run and current_input:
            logger.info("Esecuzione fase: vectorize")
            result = self.process_jsonl(current_input, temp_files["vectorize"])
            results["vectorize"] = result
            current_input = temp_files["vectorize"]
            
        # Fase di indicizzazione
        if "index" in phases_to_run and current_input:
            logger.info("Esecuzione fase: index")
            result = self.process_jsonl(current_input, temp_files["index"])
            results["index"] = result
            
        # Calcola le statistiche finali
        self.stats["end_time"] = time.time()
        self.stats["total_time"] = self.stats["end_time"] - self.stats["start_time"]
        self.stats["max_memory_mb"] = max([m["memory_mb"] for m in self.stats["memory_usage"]]) if self.stats["memory_usage"] else 0
        
        logger.info(f"Pipeline RAG completata in {self.stats['total_time']:.2f} secondi")
        logger.info(f"Documenti elaborati: {self.stats['documents_processed']}")
        logger.info(f"Documenti falliti: {self.stats['documents_failed']}")
        logger.info(f"Utilizzo massimo memoria: {self.stats['max_memory_mb']:.2f} MB")
        
        return {
            "success": all(r.get("success", False) for r in results.values()) if results else False,
            "phases": results,
            "stats": self.stats
        }


# Implementazioni delle fasi specifiche

class IngestPhase(RAGPhase):
    """Fase di ingestione: estrazione del testo dai PDF."""
    
    def __init__(self, config):
        super().__init__("ingest", config)
        
    def process_document(self, document):
        # Il documento è già stato estratto nella fase di process_pdf_directory
        return document


class ChunkPhase(RAGPhase):
    """Fase di chunking: suddivisione del testo in chunk."""
    
    def __init__(self, config):
        super().__init__("chunk", config)
        from ingest.chunking import TextChunker
        
        # Crea il chunker
        self.chunker = TextChunker(
            chunk_size=config.ingest.get("chunk_size", 800),
            chunk_overlap=config.ingest.get("chunk_overlap", 200),
            min_chunk_size=config.ingest.get("min_chunk_size", 100)
        )
        
    def process_document(self, document):
        if not document.get("success", True):
            return document
            
        try:
            # Ottieni il testo dal documento
            text = document.get("text", "")
            
            if not text:
                return {
                    "metadata": document.get("metadata", {}),
                    "chunks": [],
                    "error": "Testo vuoto",
                    "success": False
                }
                
            # Suddividi il testo in chunk
            chunks = self.chunker.split_text(text)
            
            # Crea il documento con i chunk
            result = {
                "metadata": document.get("metadata", {}),
                "chunks": [
                    {
                        "text": chunk.text,
                        "metadata": {
                            **document.get("metadata", {}),
                            "start_char": chunk.start_char,
                            "end_char": chunk.end_char,
                            "title": chunk.title,
                            "key_concepts": chunk.key_concepts
                        }
                    }
                    for chunk in chunks
                ],
                "success": True
            }
            
            # Rimuovi il testo originale per risparmiare memoria
            if "text" in result:
                del result["text"]
                
            return result
            
        except Exception as e:
            logger.error(f"Errore nel chunking: {e}")
            return {
                "metadata": document.get("metadata", {}),
                "error": str(e),
                "success": False
            }


class EnrichPhase(RAGPhase):
    """Fase di arricchimento: estrazione di entità e metadati."""
    
    def __init__(self, config):
        super().__init__("enrich", config)
        from enrichment.ner import NERExtractor
        
        # Crea l'estrattore NER
        self.ner_extractor = NERExtractor(
            model=config.enrichment.get("ner_model", "llama3:8b"),
            ollama_host=config.enrichment.get("ollama_host", "http://localhost:11434")
        )
        
    def process_document(self, document):
        if not document.get("success", True):
            return document
            
        try:
            # Ottieni i chunk dal documento
            chunks = document.get("chunks", [])
            
            if not chunks:
                return {
                    "metadata": document.get("metadata", {}),
                    "chunks": [],
                    "error": "Nessun chunk trovato",
                    "success": False
                }
                
            # Arricchisci ogni chunk
            enriched_chunks = []
            for chunk in chunks:
                # Estrai le entità
                entities = self.ner_extractor.extract_entities(chunk["text"])
                
                # Arricchisci il chunk
                enriched_chunk = {
                    "text": chunk["text"],
                    "metadata": {
                        **chunk["metadata"],
                        "entities": entities
                    }
                }
                
                enriched_chunks.append(enriched_chunk)
                
                # Forza garbage collection dopo ogni chunk
                gc.collect()
                
            # Crea il documento arricchito
            result = {
                "metadata": document.get("metadata", {}),
                "chunks": enriched_chunks,
                "success": True
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Errore nell'arricchimento: {e}")
            return {
                "metadata": document.get("metadata", {}),
                "chunks": document.get("chunks", []),
                "error": str(e),
                "success": False
            }
    
    def cleanup(self):
        # Pulisci le risorse specifiche
        if hasattr(self.ner_extractor, 'cleanup'):
            self.ner_extractor.cleanup()
        
        # Esegui la pulizia standard
        super().cleanup()


class VectorizePhase(RAGPhase):
    """Fase di vettorializzazione: calcolo degli embedding."""
    
    def __init__(self, config):
        super().__init__("vectorize", config)
        from core.embedder import Embedder
        
        # Crea l'embedder
        self.embedder = Embedder(
            model_name=config.embedder.get("model_name", "bge-m3"),
            normalize=config.embedder.get("normalize", True),
            cache_dir=config.embedder.get("cache_dir", "embeddings_cache")
        )
        
    def process_document(self, document):
        if not document.get("success", True):
            return document
            
        try:
            # Ottieni i chunk dal documento
            chunks = document.get("chunks", [])
            
            if not chunks:
                return {
                    "metadata": document.get("metadata", {}),
                    "chunks": [],
                    "error": "Nessun chunk trovato",
                    "success": False
                }
                
            # Vettorializza ogni chunk
            vectorized_chunks = []
            for chunk in chunks:
                # Calcola l'embedding
                embedding = self.embedder.embed_text(chunk["text"])
                
                # Vettorializza il chunk
                vectorized_chunk = {
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                    "embedding": embedding
                }
                
                vectorized_chunks.append(vectorized_chunk)
                
                # Forza garbage collection dopo ogni chunk
                gc.collect()
                
            # Crea il documento vettorializzato
            result = {
                "metadata": document.get("metadata", {}),
                "chunks": vectorized_chunks,
                "success": True
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Errore nella vettorializzazione: {e}")
            return {
                "metadata": document.get("metadata", {}),
                "chunks": document.get("chunks", []),
                "error": str(e),
                "success": False
            }
    
    def cleanup(self):
        # Pulisci le risorse specifiche
        if hasattr(self.embedder, 'cleanup'):
            self.embedder.cleanup()
        
        # Esegui la pulizia standard
        super().cleanup()


class IndexPhase(RAGPhase):
    """Fase di indicizzazione: popolamento del vector store."""
    
    def __init__(self, config):
        super().__init__("index", config)
        
        # Determina il vector store da utilizzare
        vector_store_type = config.vectorstore.get("type", "chroma")
        
        if vector_store_type == "chroma":
            from vectorstores.chroma_store import ChromaVectorStore
            self.vector_store = ChromaVectorStore(config)
        elif vector_store_type == "faiss":
            from vectorstores.faiss_store import FAISSVectorStore
            self.vector_store = FAISSVectorStore(config)
        elif vector_store_type == "qdrant":
            from vectorstores.qdrant_store import QdrantVectorStore
            self.vector_store = QdrantVectorStore(config)
        else:
            raise ValueError(f"Vector store non supportato: {vector_store_type}")
        
    def process_document(self, document):
        if not document.get("success", True):
            return document
            
        try:
            # Ottieni i chunk dal documento
            chunks = document.get("chunks", [])
            
            if not chunks:
                return {
                    "metadata": document.get("metadata", {}),
                    "chunks": [],
                    "error": "Nessun chunk trovato",
                    "success": False
                }
                
            # Prepara i dati per l'indicizzazione
            texts = [chunk["text"] for chunk in chunks]
            metadatas = [chunk["metadata"] for chunk in chunks]
            embeddings = [chunk.get("embedding") for chunk in chunks]
            
            # Indicizza i chunk
            self.vector_store.add_texts(texts, metadatas, embeddings)
            
            # Crea il documento indicizzato
            result = {
                "metadata": document.get("metadata", {}),
                "chunks": [
                    {
                        "text": chunk["text"],
                        "metadata": chunk["metadata"]
                    }
                    for chunk in chunks
                ],
                "success": True
            }
            
            # Rimuovi gli embedding per risparmiare memoria
            for chunk in result["chunks"]:
                if "embedding" in chunk:
                    del chunk["embedding"]
                    
            return result
            
        except Exception as e:
            logger.error(f"Errore nell'indicizzazione: {e}")
            return {
                "metadata": document.get("metadata", {}),
                "chunks": document.get("chunks", []),
                "error": str(e),
                "success": False
            }
    
    def cleanup(self):
        # Pulisci le risorse specifiche
        if hasattr(self.vector_store, 'cleanup'):
            self.vector_store.cleanup()
        
        # Esegui la pulizia standard
        super().cleanup()


# Funzione principale per l'utilizzo da linea di comando
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Orchestratore RAG con gestione efficiente della memoria")
    parser.add_argument("--config", type=str, default="configs/high.yaml", help="File di configurazione")
    parser.add_argument("--input-dir", type=str, default="procedure sistema", help="Directory dei file PDF")
    parser.add_argument("--output-dir", type=str, default="output", help="Directory di output")
    parser.add_argument("--phases", type=str, default="all", help="Fasi da eseguire (comma-separated): ingest,chunk,enrich,vectorize,index o 'all'")
    parser.add_argument("--max-files", type=int, default=None, help="Numero massimo di file da elaborare")
    
    args = parser.parse_args()
    
    # Determina quali fasi eseguire
    all_phases = ["ingest", "chunk", "enrich", "vectorize", "index"]
    phases_to_run = all_phases if args.phases == "all" else args.phases.split(",")
    
    # Crea l'orchestratore
    orchestrator = RAGOrchestrator(args.config)
    
    # Esegui la pipeline
    result = orchestrator.run_pipeline(args.input_dir, phases_to_run)
    
    # Salva il risultato
    result_path = os.path.join(args.output_dir, "pipeline_result.json")
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        
    logger.info(f"Risultato salvato in {result_path}")
    
    # Stampa un riepilogo
    print("\n" + "=" * 80)
    print("RIEPILOGO PIPELINE RAG")
    print("=" * 80)
    print(f"Documenti elaborati: {orchestrator.stats['documents_processed']}")
    print(f"Documenti falliti: {orchestrator.stats['documents_failed']}")
    print(f"Tempo totale: {orchestrator.stats['total_time']:.2f} secondi")
    print(f"Utilizzo massimo memoria: {orchestrator.stats['max_memory_mb']:.2f} MB")
    print("=" * 80)



