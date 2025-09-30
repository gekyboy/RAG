#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Hybrid Chunking per documenti tecnici.
Combina approcci basati su regole e semantici per dividere i documenti in chunk ottimali.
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
        logging.FileHandler("hybrid_chunking.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class HybridChunker:
    """
    Classe per il chunking ibrido di documenti tecnici che combina
    approcci basati su regole e semantici.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza il chunker ibrido.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.model = model
        self.ollama_host = ollama_host
        self.api_endpoint = f"{ollama_host}/api/generate"
        
        # Compila le espressioni regolari per l'identificazione di sezioni
        self._compile_regex_patterns()
        
        # Verifica che Ollama sia raggiungibile
        try:
            requests.get(f"{ollama_host}/api/tags")
            logger.info(f"Connessione a Ollama stabilita su {ollama_host}")
            self.ollama_available = True
        except requests.exceptions.RequestException as e:
            logger.error(f"Impossibile connettersi a Ollama: {e}")
            logger.warning("Procederò solo con il chunking basato su regole")
            self.ollama_available = False
    
    def _compile_regex_patterns(self):
        """
        Compila le espressioni regolari per l'identificazione di sezioni.
        """
        # Pattern per identificare titoli di sezione
        self.section_pattern = re.compile(r'(?:\n|\r\n)(?:\d+[\.\)]\s*|\n*[A-Z][A-Z\s]+:|\n*[A-Z][a-z]+\s+\d+[\.\)]\s*)[^\n\r]+(?:\n|\r\n)')
        
        # Pattern per identificare paragrafi
        self.paragraph_pattern = re.compile(r'(?:\n|\r\n){2,}')
        
        # Pattern per identificare liste
        self.list_pattern = re.compile(r'(?:\n|\r\n)(?:[-•*]\s+|\d+[\.\)]\s+)[^\n\r]+(?:\n|\r\n)?')
        
        # Pattern per identificare tabelle
        self.table_pattern = re.compile(r'(?:\n|\r\n)(?:[^\n\r]+\|[^\n\r]+(?:\n|\r\n))+')
    
    def chunk_by_structure(self, text, max_chunk_size=800, overlap=200):
        """
        Divide il testo in chunk basati sulla struttura del documento.
        
        Args:
            text (str): Testo da dividere in chunk
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            overlap (int): Sovrapposizione tra chunk consecutivi
            
        Returns:
            list: Lista di chunk strutturali
        """
        if not text or len(text.strip()) < 100:
            logger.warning("Testo troppo breve per il chunking strutturale")
            return [{"title": "Testo completo", "text": text, "key_concepts": []}]
        
        # Identifica le sezioni
        sections = []
        
        # Trova titoli di sezione
        section_matches = list(self.section_pattern.finditer(text))
        
        if not section_matches:
            # Se non ci sono sezioni identificabili, usa i paragrafi
            paragraph_matches = list(self.paragraph_pattern.finditer(text))
            
            if not paragraph_matches:
                # Se non ci sono paragrafi, usa il testo completo
                return [{"title": "Testo completo", "text": text, "key_concepts": []}]
            
            # Crea sezioni basate sui paragrafi
            prev_end = 0
            for i, match in enumerate(paragraph_matches):
                if i == 0:
                    continue  # Salta il primo match (inizio del testo)
                
                section_text = text[prev_end:match.start()]
                if len(section_text.strip()) > 0:
                    sections.append({
                        "title": section_text.strip()[:50] + "..." if len(section_text.strip()) > 50 else section_text.strip(),
                        "text": section_text,
                        "key_concepts": []
                    })
                prev_end = match.start()
            
            # Aggiungi l'ultima sezione
            if prev_end < len(text):
                section_text = text[prev_end:]
                if len(section_text.strip()) > 0:
                    sections.append({
                        "title": section_text.strip()[:50] + "..." if len(section_text.strip()) > 50 else section_text.strip(),
                        "text": section_text,
                        "key_concepts": []
                    })
        else:
            # Crea sezioni basate sui titoli
            prev_end = 0
            for i, match in enumerate(section_matches):
                # Aggiungi la sezione precedente
                if i > 0:
                    section_text = text[prev_end:match.start()]
                    if len(section_text.strip()) > 0:
                        sections.append({
                            "title": section_text.strip().split("\n")[0],
                            "text": section_text,
                            "key_concepts": []
                        })
                
                prev_end = match.start()
            
            # Aggiungi l'ultima sezione
            if prev_end < len(text):
                section_text = text[prev_end:]
                if len(section_text.strip()) > 0:
                    title = section_text.strip().split("\n")[0]
                    sections.append({
                        "title": title,
                        "text": section_text,
                        "key_concepts": []
                    })
        
        # Dividi le sezioni troppo grandi
        chunks = []
        for section in sections:
            section_text = section["text"]
            
            if len(section_text) <= max_chunk_size:
                chunks.append(section)
            else:
                # Dividi la sezione in chunk più piccoli
                sub_chunks = self._split_large_section(section_text, max_chunk_size, overlap)
                
                # Aggiungi il titolo della sezione a ogni sub-chunk
                for i, sub_chunk in enumerate(sub_chunks):
                    sub_chunk["title"] = f"{section['title']} (parte {i+1})"
                    chunks.append(sub_chunk)
        
        return chunks
    
    def _split_large_section(self, text, max_chunk_size, overlap):
        """
        Divide una sezione troppo grande in chunk più piccoli.
        
        Args:
            text (str): Testo della sezione da dividere
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            overlap (int): Sovrapposizione tra chunk consecutivi
            
        Returns:
            list: Lista di sub-chunk
        """
        # Trova paragrafi
        paragraphs = re.split(r'(?:\n|\r\n){2,}', text)
        
        chunks = []
        current_chunk = ""
        
        for paragraph in paragraphs:
            if len(current_chunk) + len(paragraph) + 2 <= max_chunk_size:
                if current_chunk:
                    current_chunk += "\n\n"
                current_chunk += paragraph
            else:
                # Salva il chunk corrente
                if current_chunk:
                    chunks.append({
                        "title": current_chunk.strip()[:50] + "..." if len(current_chunk.strip()) > 50 else current_chunk.strip(),
                        "text": current_chunk,
                        "key_concepts": []
                    })
                
                # Inizia un nuovo chunk con overlap
                if len(current_chunk) > overlap:
                    # Trova l'ultimo paragrafo completo entro overlap
                    overlap_paragraphs = re.split(r'(?:\n|\r\n){2,}', current_chunk[-overlap:])
                    if len(overlap_paragraphs) > 1:
                        current_chunk = overlap_paragraphs[-1]
                    else:
                        current_chunk = ""
                else:
                    current_chunk = ""
                
                current_chunk += paragraph
        
        # Aggiungi l'ultimo chunk
        if current_chunk:
            chunks.append({
                "title": current_chunk.strip()[:50] + "..." if len(current_chunk.strip()) > 50 else current_chunk.strip(),
                "text": current_chunk,
                "key_concepts": []
            })
        
        return chunks
    
    def extract_key_concepts(self, text):
        """
        Estrae concetti chiave dal testo utilizzando un LLM.
        
        Args:
            text (str): Testo da cui estrarre i concetti chiave
            
        Returns:
            list: Lista di concetti chiave o lista vuota se l'estrazione fallisce
        """
        if not self.ollama_available or not text or len(text.strip()) < 50:
            return []
        
        # Limita la lunghezza del testo per evitare token eccessivi
        max_text_length = 2000
        if len(text) > max_text_length:
            text = text[:max_text_length] + "..."
        
        prompt = f"""
        Estrai 3-5 concetti chiave dal seguente testo tecnico.
        Rispondi SOLO con un elenco di concetti chiave, senza spiegazioni o introduzioni.
        
        Testo:
        {text}
        """
        
        try:
            response = requests.post(
                self.api_endpoint, 
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=20  # Timeout ridotto a 20 secondi
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Estrai i concetti chiave dalla risposta
            response_text = result.get('response', '')
            
            # Rimuovi eventuali numerazioni e formattazioni
            concepts = []
            for line in response_text.split('\n'):
                line = line.strip()
                if not line:
                    continue
                
                # Rimuovi numerazioni e bullet points
                line = re.sub(r'^[\d\-\*\•\.]+\s*', '', line)
                
                if line:
                    concepts.append(line)
            
            return concepts[:5]  # Limita a massimo 5 concetti
            
        except Exception as e:
            logger.warning(f"Errore nell'estrazione dei concetti chiave: {e}")
            return []
    
    def enhance_chunks_with_concepts(self, chunks):
        """
        Arricchisce i chunk con concetti chiave.
        
        Args:
            chunks (list): Lista di chunk da arricchire
            
        Returns:
            list: Lista di chunk arricchiti
        """
        if not self.ollama_available:
            return chunks
        
        enhanced_chunks = []
        
        for chunk in chunks:
            # Estrai concetti chiave
            key_concepts = self.extract_key_concepts(chunk["text"])
            
            # Aggiungi i concetti chiave al chunk
            enhanced_chunk = {
                "title": chunk["title"],
                "text": chunk["text"],
                "key_concepts": key_concepts
            }
            
            enhanced_chunks.append(enhanced_chunk)
        
        return enhanced_chunks
    
    def chunk_text(self, text, max_chunk_size=800, overlap=200):
        """
        Divide il testo in chunk utilizzando l'approccio ibrido.
        
        Args:
            text (str): Testo da dividere in chunk
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            overlap (int): Sovrapposizione tra chunk consecutivi
            
        Returns:
            list: Lista di chunk
        """
        if not text or len(text.strip()) < 100:
            logger.warning("Testo troppo breve per il chunking")
            return [{"title": "Testo completo", "text": text, "key_concepts": []}]
        
        # Dividi il testo in blocchi più piccoli se è troppo lungo
        if len(text) > 20000:
            logger.info(f"Testo troppo lungo ({len(text)} caratteri), dividendo in blocchi più piccoli")
            chunks = []
            
            # Dividi il testo in sezioni di circa 15000 caratteri
            for i in range(0, len(text), 15000):
                block = text[i:i+15000]
                
                # Processa ogni blocco
                block_chunks = self.chunk_by_structure(block, max_chunk_size, overlap)
                chunks.extend(block_chunks)
            
            # Arricchisci i chunk con concetti chiave
            if self.ollama_available:
                chunks = self.enhance_chunks_with_concepts(chunks)
            
            return chunks
        else:
            # Processa il testo completo
            chunks = self.chunk_by_structure(text, max_chunk_size, overlap)
            
            # Arricchisci i chunk con concetti chiave
            if self.ollama_available:
                chunks = self.enhance_chunks_with_concepts(chunks)
            
            return chunks
    
    def chunk_file(self, file_path, max_chunk_size=800, overlap=200):
        """
        Divide un file di testo in chunk.
        
        Args:
            file_path (str): Percorso del file da dividere
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            overlap (int): Sovrapposizione tra chunk consecutivi
            
        Returns:
            dict: Dizionario contenente i chunk e metadati del file
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
            
            filename = os.path.basename(file_path)
            logger.info(f"Chunking di {filename}")
            
            chunks = self.chunk_text(text, max_chunk_size, overlap)
            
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
    
    def process_directory(self, directory_path, output_file=None, extensions=None, max_chunk_size=800, overlap=200, max_workers=4):
        """
        Elabora tutti i file in una directory e li divide in chunk.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            output_file (str, optional): File di output per i risultati
            extensions (list, optional): Lista di estensioni di file da elaborare
            max_chunk_size (int): Dimensione massima approssimativa di ogni chunk
            overlap (int): Sovrapposizione tra chunk consecutivi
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
            future_to_file = {executor.submit(self.chunk_file, file_path, max_chunk_size, overlap): file_path 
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
    parser = argparse.ArgumentParser(description='Chunking ibrido di documenti tecnici')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', help='File di output per i risultati (JSON)')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--chunk-size', '-c', type=int, default=800, 
                        help='Dimensione massima approssimativa di ogni chunk')
    parser.add_argument('--overlap', '-o', type=int, default=200,
                        help='Sovrapposizione tra chunk consecutivi')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Numero di worker paralleli')
    parser.add_argument('--structure-only', action='store_true', help='Usa solo il chunking basato su struttura')
    
    args = parser.parse_args()
    
    chunker = HybridChunker(model=args.model, ollama_host=args.host)
    
    if os.path.isdir(args.input):
        results = chunker.process_directory(
            args.input, 
            output_file=args.output, 
            extensions=args.extensions,
            max_chunk_size=args.chunk_size,
            overlap=args.overlap,
            max_workers=args.workers
        )
        print(f"Elaborati {len(results)} file")
    else:
        result = chunker.chunk_file(args.input, args.chunk_size, args.overlap)
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"Risultati salvati in {args.output}")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
