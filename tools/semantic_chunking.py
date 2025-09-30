#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Semantic Chunking per documenti tecnici usando LLM con Ollama.
Questo script divide i documenti in chunk semanticamente coerenti utilizzando
un modello di linguaggio locale tramite Ollama.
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
        logging.FileHandler("semantic_chunking.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class SemanticChunker:
    """
    Classe per il chunking semantico di documenti tecnici usando LLM con Ollama.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza il chunker semantico.
        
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
    
    def chunk_text(self, text, max_chunk_size=1000):
        """
        Divide il testo in chunk semanticamente coerenti.
        
        Args:
            text (str): Testo da dividere in chunk
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            
        Returns:
            list: Lista di chunk semantici
        """
        if not text or len(text.strip()) < 100:
            logger.warning("Testo troppo breve per il chunking semantico")
            return [{"title": "Testo completo", "text": text, "key_concepts": []}]
        
        # Dividi il testo in blocchi più piccoli se è troppo lungo
        if len(text) > 8000:
            logger.info(f"Testo troppo lungo ({len(text)} caratteri), dividendo in blocchi più piccoli")
            chunks = []
            # Dividi il testo in paragrafi
            paragraphs = re.split(r'\n\s*\n', text)
            current_block = ""
            
            for paragraph in paragraphs:
                if len(current_block) + len(paragraph) < 7000:
                    current_block += paragraph + "\n\n"
                else:
                    # Processa il blocco corrente
                    chunks.extend(self._process_text_block(current_block, max_chunk_size))
                    current_block = paragraph + "\n\n"
            
            # Processa l'ultimo blocco
            if current_block:
                chunks.extend(self._process_text_block(current_block, max_chunk_size))
            
            return chunks
        else:
            return self._process_text_block(text, max_chunk_size)
    
    def _process_text_block(self, text, max_chunk_size):
        """
        Processa un blocco di testo per ottenere chunk semantici.
        
        Args:
            text (str): Blocco di testo da processare
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            
        Returns:
            list: Lista di chunk semantici per questo blocco
        """
        prompt = f"""
        Dividi il seguente documento tecnico in sezioni semanticamente coerenti.
        Per ogni sezione identifica:
        1. Il titolo o l'argomento principale
        2. I confini naturali (inizio e fine di paragrafi, sezioni, tabelle)
        3. Concetti chiave contenuti
        
        Le sezioni dovrebbero avere una lunghezza approssimativa di {max_chunk_size} caratteri,
        ma è più importante mantenere la coerenza semantica piuttosto che rispettare rigidamente questo limite.
        
        Formato di output (JSON):
        {{
          "chunks": [
            {{
              "title": "Titolo sezione",
              "text": "Testo completo della sezione",
              "key_concepts": ["concetto1", "concetto2", ...]
            }},
            ...
          ]
        }}
        
        Documento da dividere:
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
                chunks_data = json.loads(json_match.group(1))
            else:
                # Prova a interpretare direttamente la risposta come JSON
                try:
                    chunks_data = json.loads(response_text)
                except json.JSONDecodeError:
                    logger.error(f"Impossibile decodificare la risposta come JSON: {response_text[:100]}...")
                    chunks_data = {"chunks": [{"title": "Testo non elaborato", "text": text, "key_concepts": []}]}
            
            # Verifica che la struttura sia corretta
            if not isinstance(chunks_data, dict) or "chunks" not in chunks_data or not isinstance(chunks_data["chunks"], list):
                logger.error(f"Formato di risposta non valido: {chunks_data}")
                return [{"title": "Testo non elaborato", "text": text, "key_concepts": []}]
            
            # Assicurati che ogni chunk abbia tutti i campi necessari
            for i, chunk in enumerate(chunks_data["chunks"]):
                if "title" not in chunk:
                    chunk["title"] = f"Sezione {i+1}"
                if "text" not in chunk:
                    chunk["text"] = ""
                if "key_concepts" not in chunk:
                    chunk["key_concepts"] = []
            
            return chunks_data["chunks"]
            
        except Exception as e:
            logger.error(f"Errore nel chunking semantico: {e}")
            return [{"title": "Errore di elaborazione", "text": text, "key_concepts": []}]
    
    def chunk_file(self, file_path, max_chunk_size=1000):
        """
        Divide un file di testo in chunk semanticamente coerenti.
        
        Args:
            file_path (str): Percorso del file da dividere
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            
        Returns:
            dict: Dizionario contenente i chunk e metadati del file
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
            
            filename = os.path.basename(file_path)
            logger.info(f"Chunking semantico di {filename}")
            
            chunks = self.chunk_text(text, max_chunk_size)
            
            # Aggiungi metadati del file
            result = {
                "file_path": file_path,
                "filename": filename,
                "chunks": chunks
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Errore nell'elaborazione del file {file_path}: {e}")
            return {
                "file_path": file_path,
                "filename": os.path.basename(file_path),
                "chunks": [{"title": "Errore", "text": f"Errore nell'elaborazione: {str(e)}", "key_concepts": []}],
                "error": str(e)
            }
    
    def process_directory(self, directory_path, output_file=None, extensions=None, max_chunk_size=1000, max_workers=4):
        """
        Elabora tutti i file in una directory e li divide in chunk semantici.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            output_file (str, optional): File di output per i risultati
            extensions (list, optional): Lista di estensioni di file da elaborare
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            max_workers (int): Numero massimo di thread paralleli
            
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
            future_to_file = {executor.submit(self.chunk_file, file_path, max_chunk_size): file_path 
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
    parser = argparse.ArgumentParser(description='Chunking semantico di documenti tecnici usando LLM con Ollama')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--chunk-size', '-c', type=int, default=1000, 
                        help='Dimensione massima approssimativa di ogni chunk')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Numero di worker paralleli')
    
    args = parser.parse_args()
    
    chunker = SemanticChunker(model=args.model, ollama_host=args.host)
    
    if os.path.isdir(args.input):
        results = chunker.process_directory(
            args.input, 
            output_file=args.output, 
            extensions=args.extensions,
            max_chunk_size=args.chunk_size,
            max_workers=args.workers
        )
        print(f"Elaborati {len(results)} file")
    else:
        result = chunker.chunk_file(args.input, args.chunk_size)
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"Risultati salvati in {args.output}")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
