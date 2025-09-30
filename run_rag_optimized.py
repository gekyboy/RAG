#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Pipeline RAG ottimizzata che combina retrieval avanzato, prompt ottimizzati
e validazione delle risposte per migliorare la qualità delle risposte.
"""

import os
import json
import logging
import argparse
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional

# Importa i moduli personalizzati
from tools.enhanced_retrieval import EnhancedRetriever, load_documents_from_jsonl
from tools.optimized_prompt import PromptGenerator
from tools.response_validator import ResponseValidator

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("rag_optimized.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class OptimizedRAGPipeline:
    """
    Pipeline RAG ottimizzata che combina retrieval avanzato, prompt ottimizzati
    e validazione delle risposte.
    """
    
    def __init__(self, 
                 documents_path: str,
                 model: str = "llama3:8b",
                 ollama_host: str = "http://localhost:11434",
                 top_k: int = 5,
                 weights: Dict[str, float] = None):
        """
        Inizializza la pipeline RAG ottimizzata.
        
        Args:
            documents_path (str): Percorso al file JSONL contenente i documenti
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
            top_k (int): Numero di documenti da recuperare
            weights (Dict[str, float]): Pesi per i diversi retriever
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        self.top_k = top_k
        
        # Pesi predefiniti per i retriever
        if weights is None:
            self.weights = {
                "tfidf": 0.3,
                "bm25": 0.3,
                "embedding": 0.4
            }
        else:
            self.weights = weights
        
        # Carica i documenti
        self.documents = load_documents_from_jsonl(documents_path)
        if not self.documents:
            logger.error(f"Nessun documento caricato da {documents_path}")
            raise ValueError(f"Nessun documento caricato da {documents_path}")
        
        logger.info(f"Caricati {len(self.documents)} documenti da {documents_path}")
        
        # Inizializza il retriever
        self.retriever = EnhancedRetriever(model=model, ollama_host=ollama_host)
        self.retriever.add_documents(self.documents)
        
        # Inizializza il generatore di prompt
        self.prompt_generator = PromptGenerator(model=model)
        
        # Inizializza il validatore di risposte
        self.validator = ResponseValidator(model=model, ollama_host=ollama_host)
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Generazione di risposte non disponibile")
            self.ollama_available = False
    
    def retrieve(self, question: str) -> List[Dict[str, Any]]:
        """
        Recupera i documenti più rilevanti per la domanda.
        
        Args:
            question (str): Domanda dell'utente
            
        Returns:
            List[Dict]: Lista di documenti rilevanti
        """
        return self.retriever.search(question, top_k=self.top_k, weights=self.weights)
    
    def generate_prompt(self, question: str, contexts: List[Dict[str, Any]], must_include: List[str] = None) -> str:
        """
        Genera un prompt ottimizzato.
        
        Args:
            question (str): Domanda dell'utente
            contexts (List[Dict]): Lista di contesti
            must_include (List[str]): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            str: Prompt ottimizzato
        """
        template_name = "validation" if must_include else "detailed"
        prompt = self.prompt_generator.generate_prompt(
            question=question,
            contexts=contexts,
            template_name=template_name,
            must_include=must_include
        )
        
        return self.prompt_generator.optimize_for_model(prompt)
    
    def generate_response(self, prompt: str) -> str:
        """
        Genera una risposta utilizzando Ollama.
        
        Args:
            prompt (str): Prompt ottimizzato
            
        Returns:
            str: Risposta generata o None se la generazione fallisce
        """
        if not self.ollama_available:
            logger.error("Ollama non disponibile. Impossibile generare una risposta.")
            return None
        
        try:
            response = requests.post(
                self.api_endpoint, 
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai la risposta
            generated = result.get('response', '')
            
            return generated
            
        except Exception as e:
            logger.error(f"Errore nella generazione della risposta: {e}")
            return None
    
    def validate_and_improve(self, question: str, answer: str, contexts: List[Dict[str, Any]], must_include: List[str] = None) -> Dict[str, Any]:
        """
        Valida e migliora la risposta.
        
        Args:
            question (str): Domanda dell'utente
            answer (str): Risposta generata
            contexts (List[Dict]): Lista di contesti
            must_include (List[str]): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            Dict[str, Any]: Risposta validata e migliorata
        """
        # Crea un oggetto di risposta
        response_data = {
            "question": question,
            "answer": answer,
            "contexts": contexts,
            "metadata": {
                "question_id": f"q_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "must_include": must_include
            }
        }
        
        # Valida e migliora la risposta
        processed_data = self.validator.process_response(response_data)
        
        return processed_data
    
    def answer(self, question: str, must_include: List[str] = None) -> Dict[str, Any]:
        """
        Risponde a una domanda utilizzando la pipeline RAG ottimizzata.
        
        Args:
            question (str): Domanda dell'utente
            must_include (List[str]): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            Dict[str, Any]: Risposta completa con metadati
        """
        # Recupera i documenti rilevanti
        contexts = self.retrieve(question)
        
        # Genera il prompt
        prompt = self.generate_prompt(question, contexts, must_include)
        
        # Genera la risposta
        answer = self.generate_response(prompt)
        
        if not answer:
            logger.error("Impossibile generare una risposta.")
            return {
                "question": question,
                "answer": "Impossibile generare una risposta.",
                "contexts": contexts,
                "error": "Generazione fallita"
            }
        
        # Valida e migliora la risposta
        result = self.validate_and_improve(question, answer, contexts, must_include)
        
        # Aggiungi timestamp
        result["timestamp"] = datetime.now().isoformat()
        
        return result
    
    def save_response_to_json(self, response_data: Dict[str, Any], output_dir: str = "results") -> str:
        """
        Salva la risposta in un file JSON.
        
        Args:
            response_data (Dict[str, Any]): Dati della risposta
            output_dir (str): Directory di output
            
        Returns:
            str: Percorso del file salvato
        """
        # Crea la directory di output se non esiste
        os.makedirs(output_dir, exist_ok=True)
        
        # Genera un nome file basato sul timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output_file = os.path.join(output_dir, f"risposta_{timestamp}.json")
        
        # Salva la risposta
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(response_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Risposta salvata in {output_file}")
            
            # Aggiungi il percorso del file alla risposta
            response_data["metadata"]["output_file"] = output_file
            
            return output_file
        except Exception as e:
            logger.error(f"Errore nel salvataggio della risposta: {e}")
            return None

def load_questions_from_json(file_path: str) -> List[Dict[str, Any]]:
    """
    Carica domande da un file JSON.
    
    Args:
        file_path (str): Percorso del file JSON
        
    Returns:
        List[Dict]: Lista di domande
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        questions = data.get("tests", [])
        logger.info(f"Caricate {len(questions)} domande da {file_path}")
        return questions
    except Exception as e:
        logger.error(f"Errore nel caricamento delle domande da {file_path}: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description='Pipeline RAG ottimizzata')
    parser.add_argument('--documents', '-d', required=True, help='File JSONL contenente i documenti')
    parser.add_argument('--question', '-q', help='Domanda dell\'utente')
    parser.add_argument('--questions-file', '-qf', help='File JSON contenente domande di test')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--top-k', '-k', type=int, default=5, help='Numero di documenti da recuperare')
    parser.add_argument('--tfidf-weight', type=float, default=0.3, help='Peso per TF-IDF')
    parser.add_argument('--bm25-weight', type=float, default=0.3, help='Peso per BM25')
    parser.add_argument('--embedding-weight', type=float, default=0.4, help='Peso per embedding')
    parser.add_argument('--output-dir', '-o', default='results_optimized', help='Directory di output per le risposte')
    
    args = parser.parse_args()
    
    # Verifica che sia stata fornita una domanda o un file di domande
    if not args.question and not args.questions_file:
        logger.error("È necessario fornire una domanda o un file di domande.")
        parser.print_help()
        return
    
    # Pesi per i retriever
    weights = {
        "tfidf": args.tfidf_weight,
        "bm25": args.bm25_weight,
        "embedding": args.embedding_weight
    }
    
    # Crea la pipeline RAG
    try:
        pipeline = OptimizedRAGPipeline(
            documents_path=args.documents,
            model=args.model,
            ollama_host=args.host,
            top_k=args.top_k,
            weights=weights
        )
    except Exception as e:
        logger.error(f"Errore nell'inizializzazione della pipeline: {e}")
        return
    
    # Crea la directory di output
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Risponde a una singola domanda
    if args.question:
        logger.info(f"Risposta alla domanda: {args.question}")
        
        response = pipeline.answer(args.question)
        pipeline.save_response_to_json(response, args.output_dir)
        
        print("\nDomanda:")
        print(args.question)
        print("\nRisposta:")
        print(response["answer"])
    
    # Risponde a domande da un file
    elif args.questions_file:
        questions = load_questions_from_json(args.questions_file)
        
        if not questions:
            logger.error(f"Nessuna domanda caricata da {args.questions_file}")
            return
        
        results = {
            "total": len(questions),
            "completed": 0,
            "failed": 0,
            "responses": []
        }
        
        for i, question_data in enumerate(questions):
            question_id = question_data.get("id", f"q_{i+1}")
            question_text = question_data.get("question", "")
            must_include = question_data.get("must_include", [])
            
            logger.info(f"[{i+1}/{len(questions)}] Risposta alla domanda: {question_id}")
            
            try:
                response = pipeline.answer(question_text, must_include)
                output_file = pipeline.save_response_to_json(response, args.output_dir)
                
                results["completed"] += 1
                results["responses"].append({
                    "question_id": question_id,
                    "output_file": output_file,
                    "valid": response.get("validation", {}).get("valid", False)
                })
                
                print(f"\n[{i+1}/{len(questions)}] Domanda: {question_id}")
                print(f"Risposta salvata in: {output_file}")
            except Exception as e:
                logger.error(f"Errore nella risposta alla domanda {question_id}: {e}")
                results["failed"] += 1
        
        # Salva i risultati
        results_file = os.path.join(args.output_dir, "results_summary.json")
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"\nRisultati salvati in {results_file}")
        print(f"Completate: {results['completed']}/{results['total']}")
        print(f"Fallite: {results['failed']}/{results['total']}")

if __name__ == "__main__":
    main()
