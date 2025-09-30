#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Enhanced Named Entity Recognition (NER) per documenti tecnici.
Combina approcci basati su regole ed LLM per estrarre entità specifiche da documenti tecnici.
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
        logging.FileHandler("enhanced_ner.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EnhancedNERExtractor:
    """
    Classe per l'estrazione avanzata di Named Entities da documenti tecnici
    combinando regole ed LLM.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza l'estrattore NER avanzato.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        
        # Compila le espressioni regolari per l'estrazione basata su regole
        self._compile_regex_patterns()
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Procederò solo con l'estrazione basata su regole")
    
    def _compile_regex_patterns(self):
        """
        Compila le espressioni regolari per l'estrazione basata su regole.
        """
        # Pattern per norme tecniche (UNI EN ISO XXXX)
        self.standards_pattern = re.compile(r'(?:UNI|EN|ISO|IEC|CEI)\s*(?:UNI|EN|ISO|IEC|CEI)*\s*(?:UNI|EN|ISO|IEC|CEI)*\s*\d+(?:[-\s]?\d+)*(?:[-:]\d+)*')
        
        # Pattern per codici di prodotto (SS, Ns, Np, AA)
        self.product_codes_pattern = re.compile(r'\b(?:SS|Ns|Np|AA)\b')
        
        # Pattern per codici di documento (PS-XX_YY, IL-XX_YY, MR-XX_YY)
        self.doc_codes_pattern = re.compile(r'(?:PS|IL|MR|WO)[-_](\d+)[-_](\d+)(?:_[uU]\.[rR]\.)?')
        
        # Pattern per valori numerici con unità di misura
        self.numeric_values_pattern = re.compile(r'\d+(?:[.,]\d+)?\s*(?:lx|mm|cm|m|kg|g|°C|°|min|sec|A|V|W|Hz|N|MPa|bar|Nm)')
        
        # Pattern per classi di importanza
        self.importance_classes_pattern = re.compile(r'\b(?:Rintracciabile|Critico|Importante|Secondaria|Classe [RCIS])\b')
    
    def extract_entities_by_regex(self, text):
        """
        Estrae entità dal testo utilizzando espressioni regolari.
        
        Args:
            text (str): Testo da cui estrarre le entità
            
        Returns:
            dict: Dizionario contenente le entità estratte
        """
        if not text or len(text.strip()) < 10:
            return {
                "norme_tecniche": [],
                "codici_prodotto": [],
                "codici_documento": [],
                "valori_numerici": [],
                "classi_importanza": []
            }
        
        # Estrai norme tecniche
        norme_tecniche = [match.group(0).strip() for match in self.standards_pattern.finditer(text)]
        
        # Estrai codici di prodotto
        codici_prodotto = [match.group(0) for match in self.product_codes_pattern.finditer(text)]
        
        # Estrai codici di documento
        codici_documento = [match.group(0) for match in self.doc_codes_pattern.finditer(text)]
        
        # Estrai valori numerici con unità di misura
        valori_numerici = [match.group(0) for match in self.numeric_values_pattern.finditer(text)]
        
        # Estrai classi di importanza
        classi_importanza = [match.group(0) for match in self.importance_classes_pattern.finditer(text)]
        
        # Rimuovi duplicati
        return {
            "norme_tecniche": list(set(norme_tecniche)),
            "codici_prodotto": list(set(codici_prodotto)),
            "codici_documento": list(set(codici_documento)),
            "valori_numerici": list(set(valori_numerici)),
            "classi_importanza": list(set(classi_importanza))
        }
    
    def extract_entities_by_llm(self, text):
        """
        Estrae entità dal testo utilizzando un LLM.
        
        Args:
            text (str): Testo da cui estrarre le entità
            
        Returns:
            dict: Dizionario contenente le entità estratte o None se l'estrazione fallisce
        """
        if not text or len(text.strip()) < 10:
            return None
        
        # Limita la lunghezza del testo per evitare token eccessivi
        max_text_length = 4000
        if len(text) > max_text_length:
            text = text[:max_text_length] + "..."
            logger.info(f"Testo troncato a {max_text_length} caratteri")
        
        prompt = f"""
        Estrai le seguenti entità dal testo tecnico fornito:
        
        1. Norme tecniche (es. UNI EN ISO 9712, UNI EN ISO 17637, ISO 5817)
        2. Codici di prodotto (es. SS, Ns, Np, AA)
        3. Codici di documento (es. PS-08_06, IL-08_01, MR-08_45)
        4. Valori numerici con unità di misura (es. 500 lx, 10°-50°, 5-60 min)
        5. Classi di importanza (es. Rintracciabile, Critico, Importante, Secondaria)
        
        Formato di output (JSON):
        {{
          "norme_tecniche": ["norma1", "norma2", ...],
          "codici_prodotto": ["codice1", "codice2", ...],
          "codici_documento": ["codice1", "codice2", ...],
          "valori_numerici": ["valore1", "valore2", ...],
          "classi_importanza": ["classe1", "classe2", ...]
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
                timeout=30  # Ridotto il timeout a 30 secondi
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
                    logger.warning(f"Impossibile decodificare la risposta come JSON: {response_text[:100]}...")
                    return None
            
            return entities
            
        except Exception as e:
            logger.warning(f"Errore nell'estrazione delle entità con LLM: {e}")
            return None
    
    def extract_entities(self, text):
        """
        Estrae entità dal testo combinando approcci basati su regole ed LLM.
        
        Args:
            text (str): Testo da cui estrarre le entità
            
        Returns:
            dict: Dizionario contenente le entità estratte
        """
        # Estrai entità con approccio basato su regole
        regex_entities = self.extract_entities_by_regex(text)
        
        # Prova a estrarre entità con LLM
        llm_entities = self.extract_entities_by_llm(text)
        
        # Se l'estrazione con LLM fallisce, usa solo i risultati dell'approccio basato su regole
        if llm_entities is None:
            return regex_entities
        
        # Unisci i risultati dei due approcci
        combined_entities = {}
        for key in regex_entities:
            if key in llm_entities:
                # Unisci e rimuovi duplicati
                combined_entities[key] = list(set(regex_entities[key] + llm_entities.get(key, [])))
            else:
                combined_entities[key] = regex_entities[key]
        
        # Aggiungi eventuali chiavi presenti solo in llm_entities
        for key in llm_entities:
            if key not in combined_entities:
                combined_entities[key] = llm_entities[key]
        
        return combined_entities
    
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
                    "codici_documento": [],
                    "valori_numerici": [],
                    "classi_importanza": []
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
    parser = argparse.ArgumentParser(description='Estrazione avanzata di entità da documenti tecnici')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Numero di worker paralleli')
    parser.add_argument('--regex-only', action='store_true', help='Usa solo l\'estrazione basata su regole')
    
    args = parser.parse_args()
    
    extractor = EnhancedNERExtractor(model=args.model, ollama_host=args.host)
    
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
