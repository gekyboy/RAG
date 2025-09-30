#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Named Entity Recognition (NER) per documenti tecnici usando LLM con Ollama.
Questo script estrae entità specifiche come norme tecniche, codici di prodotto e valori numerici
dai documenti tecnici utilizzando un modello di linguaggio locale tramite Ollama.
"""

import os
import re
import json
import logging
import argparse
import requests
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("ner_extraction.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class NERExtractor:
    """
    Classe per l'estrazione di Named Entities da documenti tecnici usando LLM con Ollama.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza l'estrattore NER.
        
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
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            raise ConnectionError(f"Impossibile connettersi a Ollama su {ollama_host}. Assicurati che sia in esecuzione.")
    
    def extract_entities(self, text):
        """
        Estrae entità specifiche dal testo utilizzando un LLM.
        
        Args:
            text (str): Testo da cui estrarre le entità
            
        Returns:
            dict: Dizionario contenente le entità estratte
        """
        if not text or len(text.strip()) < 10:
            logger.warning("Testo troppo breve per l'estrazione delle entità")
            return {
                "norme_tecniche": [],
                "codici_prodotto": [],
                "valori_numerici": [],
                "riferimenti_documenti": []
            }
        
        # Limita la lunghezza del testo per evitare token eccessivi
        max_text_length = 8000
        if len(text) > max_text_length:
            text = text[:max_text_length] + "..."
            logger.info(f"Testo troncato a {max_text_length} caratteri")
        
        prompt = f"""
        Estrai le seguenti entità dal testo tecnico fornito:
        
        1. Norme tecniche (es. UNI EN ISO 9712, UNI EN ISO 17637, ISO 5817)
        2. Codici di prodotto (es. SS, Ns, Np, AA, codici come PS-XX_YY, IL-XX_YY, MR-XX_YY)
        3. Valori numerici con unità di misura (es. 500 lx, 10°-50°, 5 e 60 min)
        4. Riferimenti ad altri documenti (es. "come da IL-08_01", "vedere PS-08_06", "MR-08_45")
        
        Formato di output (JSON):
        {{
          "norme_tecniche": ["norma1", "norma2", ...],
          "codici_prodotto": ["codice1", "codice2", ...],
          "valori_numerici": ["valore1", "valore2", ...],
          "riferimenti_documenti": ["riferimento1", "riferimento2", ...]
        }}
        
        Testo da analizzare:
        {text}
        """
        
        try:
            response = requests.post(
                self.api_endpoint, 
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False
                },
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai il JSON dalla risposta
            response_text = result.get('response', '{}')
            
            # Cerca un blocco JSON nella risposta
            json_match = re.search(r'```json\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                entities = json.loads(json_match.group(1))
            else:
                # Prova a interpretare direttamente la risposta come JSON
                try:
                    entities = json.loads(response_text)
                except json.JSONDecodeError:
                    logger.error(f"Impossibile decodificare la risposta come JSON: {response_text[:100]}...")
                    entities = {
                        "norme_tecniche": [],
                        "codici_prodotto": [],
                        "valori_numerici": [],
                        "riferimenti_documenti": []
                    }
            
            # Assicurati che tutte le chiavi siano presenti
            for key in ["norme_tecniche", "codici_prodotto", "valori_numerici", "riferimenti_documenti"]:
                if key not in entities:
                    entities[key] = []
            
            # Rimuovi eventuali duplicati
            for key in entities:
                if isinstance(entities[key], list):
                    entities[key] = list(set(entities[key]))
            
            return entities
            
        except Exception as e:
            logger.error(f"Errore nell'estrazione delle entità: {e}")
            return {
                "norme_tecniche": [],
                "codici_prodotto": [],
                "valori_numerici": [],
                "riferimenti_documenti": []
            }
    
    def extract_entities_from_file(self, file_path):
        """
        Estrae entità da un file di testo.
        
        Args:
            file_path (str): Percorso del file da analizzare
            
        Returns:
            dict: Dizionario contenente le entità estratte e metadati del file
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
            
            filename = os.path.basename(file_path)
            logger.info(f"Estrazione entità da {filename}")
            
            entities = self.extract_entities(text)
            
            # Aggiungi metadati del file
            result = {
                "file_path": file_path,
                "filename": filename,
                "entities": entities
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione del file {file_path}: {e}")
            return {
                "file_path": file_path,
                "filename": os.path.basename(file_path),
                "entities": {
                    "norme_tecniche": [],
                    "codici_prodotto": [],
                    "valori_numerici": [],
                    "riferimenti_documenti": []
                },
                "error": str(e)
            }
    
    def process_directory(self, directory_path, output_file=None, extensions=None, max_workers=4):
        """
        Elabora tutti i file in una directory ed estrae le entità.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            output_file (str, optional): File di output per i risultati
            extensions (list, optional): Lista di estensioni di file da elaborare
            max_workers (int, optional): Numero massimo di thread paralleli
            
        Returns:
            list: Lista di risultati per ciascun file elaborato
        """
        if not os.path.isdir(directory_path):
            logger.error(f"La directory {directory_path} non esiste")
            return []
        
        if extensions is None:
            extensions = ['.txt', '.doc', '.docx', '.pdf']
        
        # Trova tutti i file con le estensioni specificate
        files_to_process = []
        for root, _, files in os.walk(directory_path):
            for file in files:
                if any(file.lower().endswith(ext) for ext in extensions):
                    files_to_process.append(os.path.join(root, file))
        
        logger.info(f"Trovati {len(files_to_process)} file da elaborare in {directory_path}")
        
        results = []
        
        # Elabora i file in parallelo
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {executor.submit(self.extract_entities_from_file, file_path): file_path 
                             for file_path in files_to_process}
            
            for future in tqdm(as_completed(future_to_file), total=len(files_to_process), desc="Elaborazione file"):
                file_path = future_to_file[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"Errore nell'elaborazione di {file_path}: {e}")
        
        # Salva i risultati se richiesto
        if output_file:
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                logger.info(f"Risultati salvati in {output_file}")
            except Exception as e:
                logger.error(f"Errore nel salvataggio dei risultati: {e}")
        
        return results

def main():
    parser = argparse.ArgumentParser(description='Estrazione di entità da documenti tecnici usando LLM con Ollama')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Numero di worker paralleli')
    
    args = parser.parse_args()
    
    extractor = NERExtractor(model=args.model, ollama_host=args.host)
    
    if os.path.isdir(args.input):
        results = extractor.process_directory(
            args.input, 
            output_file=args.output, 
            extensions=args.extensions,
            max_workers=args.workers
        )
        print(f"Elaborati {len(results)} file")
    else:
        result = extractor.extract_entities_from_file(args.input)
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"Risultati salvati in {args.output}")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
