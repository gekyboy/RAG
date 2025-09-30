#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Validatore di risposte per sistemi RAG.
Verifica che le risposte generate contengano le informazioni richieste
e rigenera le risposte quando necessario.
"""

import os
import re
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
        logging.FileHandler("response_validator.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ResponseValidator:
    """
    Classe per la validazione e rigenerazione di risposte RAG.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza il validatore di risposte.
        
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
            logger.warning("Rigenerazione risposte non disponibile")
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
    
    def regenerate_response(self, question, contexts, missing_terms):
        """
        Rigenera una risposta per includere i termini mancanti.
        
        Args:
            question (str): Domanda originale
            contexts (list): Contesti utilizzati per la risposta
            missing_terms (list): Termini mancanti nella risposta originale
            
        Returns:
            str: Risposta rigenerata o None se la rigenerazione fallisce
        """
        if not self.ollama_available:
            return None
        
        # Prepara i contesti
        context_text = ""
        for i, ctx in enumerate(contexts[:5]):  # Limita a 5 contesti
            context_text += f"Contesto {i+1}:\n{ctx['text']}\n\n"
        
        prompt = f"""
        Rispondi alla seguente domanda utilizzando SOLO le informazioni fornite nei contesti.
        La tua risposta DEVE includere specificamente i seguenti termini: {', '.join(missing_terms)}.
        
        Domanda: {question}
        
        Contesti:
        {context_text}
        
        Assicurati che la tua risposta:
        1. Sia basata SOLO sulle informazioni nei contesti forniti
        2. Includa ESPLICITAMENTE tutti i seguenti termini: {', '.join(missing_terms)}
        3. Sia concisa e diretta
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
            regenerated = result.get('response', '')
            
            # Verifica che la risposta rigenerata includa i termini mancanti
            valid, still_missing = self.validate_response(regenerated, missing_terms)
            
            if valid:
                logger.info(f"Risposta rigenerata con successo, include tutti i termini richiesti")
                return regenerated
            else:
                logger.warning(f"La risposta rigenerata non include ancora tutti i termini: {still_missing}")
                return None
            
        except Exception as e:
            logger.error(f"Errore nella rigenerazione della risposta: {e}")
            return None
    
    def extract_specific_info(self, contexts, term):
        """
        Estrae informazioni specifiche relative a un termine dai contesti.
        
        Args:
            contexts (list): Contesti da cui estrarre le informazioni
            term (str): Termine su cui cercare informazioni specifiche
            
        Returns:
            str: Informazioni estratte o None se l'estrazione fallisce
        """
        if not self.ollama_available:
            return None
        
        # Prepara i contesti
        context_text = ""
        for i, ctx in enumerate(contexts[:5]):  # Limita a 5 contesti
            context_text += f"Contesto {i+1}:\n{ctx['text']}\n\n"
        
        prompt = f"""
        Estrai SOLO le informazioni specifiche relative a "{term}" dai contesti forniti.
        Rispondi in modo conciso, riportando SOLO le informazioni direttamente correlate a "{term}".
        
        Contesti:
        {context_text}
        """
        
        try:
            response = requests.post(
                self.api_endpoint, 
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=30
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai le informazioni
            extracted_info = result.get('response', '')
            
            return extracted_info if extracted_info else None
            
        except Exception as e:
            logger.error(f"Errore nell'estrazione delle informazioni su '{term}': {e}")
            return None
    
    def enhance_response_with_missing_info(self, original_response, contexts, missing_terms):
        """
        Migliora una risposta aggiungendo informazioni specifiche sui termini mancanti.
        
        Args:
            original_response (str): Risposta originale
            contexts (list): Contesti utilizzati per la risposta
            missing_terms (list): Termini mancanti nella risposta originale
            
        Returns:
            str: Risposta migliorata o None se il miglioramento fallisce
        """
        if not self.ollama_available:
            return None
        
        # Raccogli informazioni specifiche per ciascun termine mancante
        term_info = {}
        for term in missing_terms:
            info = self.extract_specific_info(contexts, term)
            if info:
                term_info[term] = info
        
        if not term_info:
            logger.warning("Nessuna informazione specifica trovata per i termini mancanti")
            return None
        
        # Prepara le informazioni aggiuntive
        additional_info = "\n\nInformazioni aggiuntive:\n"
        for term, info in term_info.items():
            additional_info += f"\n- {term}: {info}\n"
        
        # Combina la risposta originale con le informazioni aggiuntive
        enhanced_response = original_response + additional_info
        
        return enhanced_response
    
    def process_response(self, response_data):
        """
        Elabora una risposta, verificando e migliorando se necessario.
        
        Args:
            response_data (dict): Dati della risposta
            
        Returns:
            dict: Dati della risposta elaborati
        """
        question = response_data.get("question", "")
        answer = response_data.get("answer", "")
        contexts = response_data.get("contexts", [])
        
        # Estrai i termini must_include dalla metadata
        metadata = response_data.get("metadata", {})
        question_id = metadata.get("question_id", "")
        
        # Cerca i termini must_include nei metadati
        must_include = []
        if "must_include" in metadata:
            must_include = metadata["must_include"]
        
        # Valida la risposta
        valid, missing_terms = self.validate_response(answer, must_include)
        
        if valid:
            logger.info(f"Risposta valida per la domanda '{question_id}'")
            response_data["validation"] = {
                "valid": True,
                "missing_terms": []
            }
            return response_data
        
        logger.warning(f"Risposta non valida per la domanda '{question_id}'. Termini mancanti: {missing_terms}")
        
        # Prova a rigenerare la risposta
        regenerated = self.regenerate_response(question, contexts, missing_terms)
        
        if regenerated:
            # Verifica la risposta rigenerata
            valid, still_missing = self.validate_response(regenerated, must_include)
            
            if valid:
                logger.info(f"Risposta rigenerata con successo per la domanda '{question_id}'")
                response_data["answer"] = regenerated
                response_data["validation"] = {
                    "valid": True,
                    "missing_terms": [],
                    "regenerated": True
                }
                return response_data
        
        # Se la rigenerazione fallisce o non è valida, prova a migliorare la risposta originale
        enhanced = self.enhance_response_with_missing_info(answer, contexts, missing_terms)
        
        if enhanced:
            # Verifica la risposta migliorata
            valid, still_missing = self.validate_response(enhanced, must_include)
            
            response_data["answer"] = enhanced
            response_data["validation"] = {
                "valid": valid,
                "missing_terms": still_missing,
                "enhanced": True
            }
        else:
            # Mantieni la risposta originale ma aggiungi le informazioni di validazione
            response_data["validation"] = {
                "valid": False,
                "missing_terms": missing_terms
            }
        
        return response_data
    
    def process_file(self, file_path, output_file=None):
        """
        Elabora un file di risposte.
        
        Args:
            file_path (str): Percorso del file da elaborare
            output_file (str, optional): File di output per i risultati
            
        Returns:
            dict: Risultati dell'elaborazione
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                response_data = json.load(f)
            
            logger.info(f"Elaborazione del file {file_path}")
            
            # Elabora la risposta
            processed_data = self.process_response(response_data)
            
            # Salva i risultati se richiesto
            if output_file:
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(processed_data, f, ensure_ascii=False, indent=2)
                logger.info(f"Risultati salvati in {output_file}")
            
            return processed_data
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione del file {file_path}: {e}")
            return {"error": str(e)}
    
    def process_directory(self, directory_path, output_dir=None):
        """
        Elabora tutti i file di risposte in una directory.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            output_dir (str, optional): Directory di output per i risultati
            
        Returns:
            dict: Statistiche dell'elaborazione
        """
        if not os.path.isdir(directory_path):
            logger.error(f"La directory {directory_path} non esiste")
            return {"error": f"La directory {directory_path} non esiste"}
        
        # Crea la directory di output se richiesto
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Trova tutti i file JSON
        files_to_process = []
        for file in os.listdir(directory_path):
            if file.endswith('.json'):
                files_to_process.append(os.path.join(directory_path, file))
        
        logger.info(f"Trovati {len(files_to_process)} file da elaborare in {directory_path}")
        
        results = {
            "total": len(files_to_process),
            "valid": 0,
            "regenerated": 0,
            "enhanced": 0,
            "invalid": 0,
            "errors": 0
        }
        
        # Elabora i file
        for file_path in tqdm(files_to_process, desc="Elaborazione file"):
            try:
                # Determina il file di output
                output_file = None
                if output_dir:
                    output_file = os.path.join(output_dir, os.path.basename(file_path))
                
                # Elabora il file
                processed_data = self.process_file(file_path, output_file)
                
                # Aggiorna le statistiche
                if "error" in processed_data:
                    results["errors"] += 1
                elif "validation" in processed_data:
                    validation = processed_data["validation"]
                    if validation.get("valid", False):
                        results["valid"] += 1
                        if validation.get("regenerated", False):
                            results["regenerated"] += 1
                    else:
                        results["invalid"] += 1
                    
                    if validation.get("enhanced", False):
                        results["enhanced"] += 1
                
            except Exception as e:
                logger.error(f"Errore nell'elaborazione di {file_path}: {e}")
                results["errors"] += 1
        
        return results

def main():
    parser = argparse.ArgumentParser(description='Validazione e miglioramento di risposte RAG')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', help='File o directory di output per i risultati')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--must-include', '-mi', nargs='+', help='Termini che devono essere inclusi nella risposta')
    parser.add_argument('--question', '-q', help='Domanda (solo per file singolo)')
    
    args = parser.parse_args()
    
    validator = ResponseValidator(model=args.model, ollama_host=args.host)
    
    if os.path.isdir(args.input):
        results = validator.process_directory(args.input, args.output)
        print(json.dumps(results, indent=2))
    else:
        # Elabora un singolo file
        if args.question and args.must_include:
            # Crea un oggetto di risposta temporaneo
            response_data = {
                "question": args.question,
                "answer": "",
                "contexts": [],
                "metadata": {
                    "must_include": args.must_include
                }
            }
            
            # Carica il file di risposta
            try:
                with open(args.input, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)
                    response_data.update(file_data)
            except Exception as e:
                logger.error(f"Errore nel caricamento del file {args.input}: {e}")
                return
            
            # Elabora la risposta
            processed_data = validator.process_response(response_data)
            
            # Salva i risultati se richiesto
            if args.output:
                with open(args.output, 'w', encoding='utf-8') as f:
                    json.dump(processed_data, f, ensure_ascii=False, indent=2)
                print(f"Risultati salvati in {args.output}")
            else:
                print(json.dumps(processed_data, indent=2))
        else:
            # Elabora il file normalmente
            processed_data = validator.process_file(args.input, args.output)
            
            if not args.output:
                print(json.dumps(processed_data, indent=2))

if __name__ == "__main__":
    main()
