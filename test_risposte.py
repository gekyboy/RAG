#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per testare le risposte RAG utilizzando il modello phi3:mini
"""

import os
import json
import logging
import argparse
import requests
from tqdm import tqdm

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("test_risposte.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ResponseTester:
    """
    Classe per testare le risposte RAG
    """
    
    def __init__(self, model="phi3:mini", ollama_host="http://localhost:11434"):
        """
        Inizializza il tester di risposte.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Test delle risposte non disponibile")
            self.ollama_available = False
    
    def validate_response(self, response, must_include=None):
        """
        Valida una risposta verificando che contenga i termini richiesti.
        
        Args:
            response (str): Risposta da validare
            must_include (list): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            tuple: (valid, missing_terms)
        """
        if not must_include:
            return True, []
        
        missing_terms = []
        response_lower = response.lower()
        
        for term in must_include:
            if term.lower() not in response_lower:
                missing_terms.append(term)
        
        return len(missing_terms) == 0, missing_terms
    
    def generate_response(self, question, context=None):
        """
        Genera una risposta utilizzando Ollama.
        
        Args:
            question (str): Domanda
            context (str, optional): Contesto per la risposta
            
        Returns:
            str: Risposta generata o None se la generazione fallisce
        """
        if not self.ollama_available:
            return None
        
        prompt = f"""
        Rispondi alla seguente domanda in italiano.
        
        Domanda: {question}
        """
        
        if context:
            prompt += f"""
            
            Utilizza il seguente contesto:
            {context}
            """
        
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
    
    def test_questions(self, questions_file):
        """
        Testa una serie di domande.
        
        Args:
            questions_file (str): File JSON contenente le domande
            
        Returns:
            dict: Risultati dei test
        """
        if not os.path.exists(questions_file):
            logger.error(f"Il file {questions_file} non esiste")
            return {"error": f"Il file {questions_file} non esiste"}
        
        try:
            with open(questions_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            questions = data.get("tests", [])
            logger.info(f"Trovate {len(questions)} domande da testare")
            
            results = {
                "total": len(questions),
                "passed": 0,
                "failed": 0,
                "questions": []
            }
            
            for question in tqdm(questions, desc="Test domande"):
                question_id = question.get("id", "")
                question_text = question.get("question", "")
                must_include = question.get("must_include", [])
                notes = question.get("notes", "")
                
                logger.info(f"Testando domanda: {question_id}")
                
                # Genera una risposta
                response = self.generate_response(question_text)
                
                if response:
                    # Valida la risposta
                    valid, missing_terms = self.validate_response(response, must_include)
                    
                    question_result = {
                        "id": question_id,
                        "question": question_text,
                        "response": response,
                        "must_include": must_include,
                        "valid": valid,
                        "missing_terms": missing_terms,
                        "notes": notes
                    }
                    
                    if valid:
                        results["passed"] += 1
                    else:
                        results["failed"] += 1
                    
                    results["questions"].append(question_result)
                else:
                    logger.error(f"Impossibile generare una risposta per la domanda: {question_id}")
                    
                    results["failed"] += 1
                    results["questions"].append({
                        "id": question_id,
                        "question": question_text,
                        "response": None,
                        "must_include": must_include,
                        "valid": False,
                        "error": "Impossibile generare una risposta",
                        "notes": notes
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Errore nel test delle domande: {e}")
            return {"error": str(e)}

def main():
    parser = argparse.ArgumentParser(description='Test delle risposte RAG')
    parser.add_argument('--questions', '-q', required=True, help='File JSON contenente le domande')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    parser.add_argument('--model', '-m', default='phi3:mini', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    
    args = parser.parse_args()
    
    tester = ResponseTester(model=args.model, ollama_host=args.host)
    
    results = tester.test_questions(args.questions)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"Risultati salvati in {args.output}")
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    
    # Stampa un riepilogo
    if "total" in results:
        print(f"\nRiepilogo:")
        print(f"Totale domande: {results['total']}")
        print(f"Passate: {results['passed']} ({results['passed'] / results['total'] * 100:.1f}%)")
        print(f"Fallite: {results['failed']} ({results['failed'] / results['total'] * 100:.1f}%)")

if __name__ == "__main__":
    main()
