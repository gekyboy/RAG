#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Enhanced Metadata Enrichment per documenti tecnici.
Arricchisce i metadati dei documenti combinando informazioni strutturali,
entità estratte e relazioni tra documenti.
"""

import os
import re
import json
import logging
import argparse
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed

# Importa i moduli personalizzati
try:
    from enhanced_ner import EnhancedNERExtractor
    from document_graph import DocumentGraphBuilder
except ImportError:
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from enhanced_ner import EnhancedNERExtractor
    from document_graph import DocumentGraphBuilder

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_metadata.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EnhancedMetadataEnricher:
    """
    Classe per l'arricchimento avanzato dei metadati dei documenti tecnici.
    """
    
    def __init__(self, model="llama3:8b", ollama_host="http://localhost:11434"):
        """
        Inizializza l'arricchitore di metadati avanzato.
        
        Args:
            model (str): Nome del modello Ollama da utilizzare
            ollama_host (str): URL dell'host Ollama
        """
        self.ner_extractor = EnhancedNERExtractor(model=model, ollama_host=ollama_host)
        self.graph_builder = DocumentGraphBuilder()
        
        # Compila le espressioni regolari per l'estrazione di metadati strutturali
        self._compile_regex_patterns()
    
    def _compile_regex_patterns(self):
        """
        Compila le espressioni regolari per l'estrazione di metadati strutturali.
        """
        # Pattern per il titolo del documento
        self.title_pattern = re.compile(r'(?:Titolo\s+(?:procedura|documento):?\s*)(.*?)(?:\n|$)', re.IGNORECASE)
        
        # Pattern per la revisione
        self.revision_pattern = re.compile(r'(?:Revisione\s*:?\s*)(\d+)', re.IGNORECASE)
        
        # Pattern per la data di emissione
        self.date_pattern = re.compile(r'(?:Data\s+emiss(?:ione)?:?\s*)(\d{2}/\d{2}/\d{2,4})', re.IGNORECASE)
        
        # Pattern per il tipo di documento
        self.doc_type_pattern = re.compile(r'(Istruzione\s+Di\s+Lavoro|Procedura\s+Sistema)', re.IGNORECASE)
        
        # Pattern per il capitolo
        self.chapter_pattern = re.compile(r'Cap\.\s*(\d+)', re.IGNORECASE)
    
    def extract_structural_metadata(self, file_path, text=None):
        """
        Estrae metadati strutturali dal percorso del file e dal testo.
        
        Args:
            file_path (str): Percorso del file
            text (str, optional): Testo del documento
            
        Returns:
            dict: Metadati strutturali
        """
        filename = os.path.basename(file_path)
        directory = os.path.dirname(file_path)
        
        # Estrai capitolo dalla struttura delle directory
        chapter_match = re.search(r'Cap\. (\d+)', directory)
        chapter = chapter_match.group(1) if chapter_match else None
        
        # Estrai tipo di documento dal nome file
        doc_type_match = re.search(r'^(PS|IL|MR|WO)[-_](\d+)[-_](\d+)', filename)
        if doc_type_match:
            doc_type_code = doc_type_match.group(1)
            doc_type_chapter = doc_type_match.group(2)
            doc_type_number = doc_type_match.group(3)
            
            doc_types = {
                "PS": "Procedura Sistema",
                "IL": "Istruzione Lavoro",
                "MR": "Modulo Registrazione",
                "WO": "Workplace Organization"
            }
            
            doc_type = doc_types.get(doc_type_code, "Altro")
            doc_id = f"{doc_type_code}-{doc_type_chapter}-{doc_type_number}"
            
            # Normalizza l'ID del documento
            normalized_doc_id = doc_id.replace("-", "_")
        else:
            doc_type_code = None
            doc_type = "Sconosciuto"
            doc_id = None
            normalized_doc_id = None
        
        # Estrai revisione dal nome file
        rev_match = re.search(r'Rev(\d+)', filename)
        revision = rev_match.group(1) if rev_match else None
        
        # Determina il tipo di contenuto
        extension = os.path.splitext(filename)[1].lower()
        content_types = {
            '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.pdf': 'application/pdf',
            '.txt': 'text/plain',
            '.xls': 'application/vnd.ms-excel',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        }
        content_type = content_types.get(extension, 'application/octet-stream')
        
        # Estrai metadati dal testo se disponibile
        title = None
        text_revision = None
        date = None
        text_doc_type = None
        
        if text:
            # Estrai titolo
            title_match = self.title_pattern.search(text)
            if title_match:
                title = title_match.group(1).strip()
            
            # Estrai revisione
            rev_text_match = self.revision_pattern.search(text)
            if rev_text_match:
                text_revision = rev_text_match.group(1)
            
            # Estrai data
            date_match = self.date_pattern.search(text)
            if date_match:
                date = date_match.group(1)
            
            # Estrai tipo di documento
            doc_type_text_match = self.doc_type_pattern.search(text)
            if doc_type_text_match:
                text_doc_type = doc_type_text_match.group(1)
        
        # Combina le informazioni
        return {
            "filename": filename,
            "directory": directory,
            "chapter": chapter,
            "doc_type_code": doc_type_code,
            "doc_type": doc_type,
            "doc_id": doc_id,
            "normalized_doc_id": normalized_doc_id,
            "revision": revision or text_revision,
            "extension": extension,
            "content_type": content_type,
            "title": title,
            "date": date,
            "text_doc_type": text_doc_type,
            "file_path": file_path
        }
    
    def enrich_metadata(self, file_path, content=None):
        """
        Arricchisce i metadati di un documento.
        
        Args:
            file_path (str): Percorso del file
            content (str, optional): Contenuto del file, se disponibile
            
        Returns:
            dict: Metadati arricchiti
        """
        # Se non è stato fornito il contenuto, prova a leggerlo dal file
        if content is None and os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
            except Exception as e:
                logger.warning(f"Impossibile leggere il contenuto di {file_path}: {e}")
                content = ""
        
        # Estrai metadati strutturali
        structural_metadata = self.extract_structural_metadata(file_path, content)
        
        # Estrai entità dal contenuto
        entities = self.ner_extractor.extract_entities(content) if content else {
            "norme_tecniche": [],
            "codici_prodotto": [],
            "codici_documento": [],
            "valori_numerici": [],
            "classi_importanza": []
        }
        
        # Aggiungi il documento al grafo
        doc_id = structural_metadata.get("doc_id")
        if doc_id:
            try:
                self.graph_builder.add_document(file_path, content)
                
                # Costruisci relazioni implicite
                self.graph_builder.build_implicit_relations()
                
                # Ottieni metadati dal grafo
                graph_metadata = self.graph_builder.get_document_metadata(doc_id)
            except Exception as e:
                logger.warning(f"Errore nell'elaborazione del grafo per {doc_id}: {e}")
                graph_metadata = {}
        else:
            graph_metadata = {}
        
        # Determina il dominio del documento
        domain = self._determine_domain(structural_metadata, entities, content)
        
        # Unisci tutti i metadati
        enriched_metadata = {
            "structural": structural_metadata,
            "entities": entities,
            "domain": domain
        }
        
        # Aggiungi i metadati del grafo se disponibili
        if graph_metadata:
            # Assicurati che non ci siano strutture dati non serializzabili
            safe_graph_metadata = {}
            for k, v in graph_metadata.items():
                if isinstance(v, list):
                    safe_graph_metadata[k] = list(v)  # Crea una copia della lista
                elif isinstance(v, dict):
                    safe_graph_metadata[k] = dict(v)  # Crea una copia del dizionario
                else:
                    safe_graph_metadata[k] = v
            enriched_metadata["graph"] = safe_graph_metadata
        
        return enriched_metadata
    
    def _determine_domain(self, structural_metadata, entities, content):
        """
        Determina il dominio del documento basandosi su metadati e contenuto.
        
        Args:
            structural_metadata (dict): Metadati strutturali
            entities (dict): Entità estratte
            content (str): Contenuto del documento
            
        Returns:
            dict: Informazioni sul dominio
        """
        domain = {
            "category": "Altro",
            "subcategory": None,
            "keywords": []
        }
        
        # Determina la categoria in base al tipo di documento
        doc_type = structural_metadata.get("doc_type_code")
        if doc_type == "PS":
            domain["category"] = "Procedura Sistema"
        elif doc_type == "IL":
            domain["category"] = "Istruzione Lavoro"
        elif doc_type == "MR":
            domain["category"] = "Modulo Registrazione"
        elif doc_type == "WO":
            domain["category"] = "Workplace Organization"
        
        # Determina la sottocategoria in base al capitolo
        chapter = structural_metadata.get("chapter")
        if chapter:
            chapter_categories = {
                "4": "Direzione e Gestione",
                "6": "Sicurezza e Ambiente",
                "7": "Risorse e Documentazione",
                "8": "Realizzazione Prodotto",
                "9": "Monitoraggio e Miglioramento",
                "10": "Miglioramento Continuo"
            }
            domain["subcategory"] = chapter_categories.get(chapter)
        
        # Estrai parole chiave dal contenuto
        if content:
            # Usa le entità estratte come parole chiave
            keywords = []
            
            # Aggiungi norme tecniche
            keywords.extend(entities.get("norme_tecniche", []))
            
            # Aggiungi classi di importanza
            keywords.extend(entities.get("classi_importanza", []))
            
            # Aggiungi parole chiave basate su pattern comuni
            common_keywords = [
                "saldatura", "controllo", "qualità", "sicurezza", "ambiente",
                "produzione", "montaggio", "verniciatura", "taglio", "piega",
                "rintracciabilità", "normativa", "procedura", "istruzione"
            ]
            
            for keyword in common_keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', content, re.IGNORECASE):
                    keywords.append(keyword)
            
            # Rimuovi duplicati e limita il numero di parole chiave
            domain["keywords"] = list(set(keywords))[:10]
        
        return domain
    
    def process_file(self, file_path):
        """
        Elabora un singolo file e arricchisce i suoi metadati.
        
        Args:
            file_path (str): Percorso del file
            
        Returns:
            dict: Metadati arricchiti
        """
        try:
            logger.info(f"Elaborazione di {file_path}")
            return self.enrich_metadata(file_path)
        except Exception as e:
            logger.error(f"Errore nell'elaborazione di {file_path}: {e}")
            return {
                "file_path": file_path,
                "error": str(e)
            }
    
    def process_directory(self, directory_path, output_file=None, extensions=None, max_workers=4):
        """
        Elabora tutti i file in una directory e arricchisce i loro metadati.
        
        Args:
            directory_path (str): Percorso della directory da elaborare
            output_file (str, optional): File di output per i risultati
            extensions (list, optional): Lista di estensioni di file da elaborare
            max_workers (int): Numero massimo di thread paralleli
            
        Returns:
            list: Lista di risultati per ciascun file elaborato
        """
        if not os.path.isdir(directory_path):
            logger.error(f"La directory {directory_path} non esiste")
            return []
        
        if extensions is None:
            extensions = ['.txt', '.doc', '.docx', '.pdf', '.xls', '.xlsx']
        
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
            future_to_file = {executor.submit(self.process_file, file_path): file_path 
                             for file_path in files_to_process}
            
            for future in tqdm(as_completed(future_to_file), total=len(files_to_process), desc="Elaborazione file"):
                file_path = future_to_file[future]
                try:
                    result = future.result()
                    results.append({
                        "file_path": file_path,
                        "metadata": result
                    })
                except Exception as e:
                    logger.error(f"Errore nell'elaborazione di {file_path}: {e}")
                    results.append({
                        "file_path": file_path,
                        "error": str(e)
                    })
        
        # Salva i risultati se richiesto
        if output_file:
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                logger.info(f"Risultati salvati in {output_file}")
            except Exception as e:
                logger.error(f"Errore nel salvataggio dei risultati: {e}")
        
        return results
    
    def enrich_corpus_jsonl(self, input_file, output_file):
        """
        Arricchisce i metadati di un corpus in formato JSONL.
        
        Args:
            input_file (str): File di input (JSONL)
            output_file (str): File di output (JSONL)
            
        Returns:
            int: Numero di documenti elaborati
        """
        if not os.path.exists(input_file):
            logger.error(f"Il file {input_file} non esiste")
            return 0
        
        try:
            # Leggi il corpus
            documents = []
            with open(input_file, 'r', encoding='utf-8') as f:
                for line in f:
                    documents.append(json.loads(line.strip()))
            
            logger.info(f"Letti {len(documents)} documenti da {input_file}")
            
            # Arricchisci i metadati di ciascun documento
            enriched_documents = []
            for doc in tqdm(documents, desc="Arricchimento metadati"):
                file_path = doc.get("metadata", {}).get("source")
                if file_path and os.path.exists(file_path):
                    # Arricchisci i metadati
                    enriched_metadata = self.enrich_metadata(file_path, doc.get("text", ""))
                    
                    # Normalizza il nome del file
                    if "source" in doc.get("metadata", {}):
                        source = doc["metadata"]["source"]
                        filename = os.path.basename(source)
                        doc["metadata"]["source_normalized"] = filename.replace("-", "_")
                    
                    # Unisci i metadati originali con quelli arricchiti
                    doc["metadata"]["enhanced"] = enriched_metadata
                    
                    enriched_documents.append(doc)
                else:
                    # Mantieni il documento originale
                    enriched_documents.append(doc)
            
            # Salva il corpus arricchito
            with open(output_file, 'w', encoding='utf-8') as f:
                for doc in enriched_documents:
                    f.write(json.dumps(doc, ensure_ascii=False) + '\n')
            
            logger.info(f"Corpus arricchito salvato in {output_file}")
            return len(enriched_documents)
            
        except Exception as e:
            logger.error(f"Errore nell'arricchimento del corpus: {e}")
            return 0

def main():
    parser = argparse.ArgumentParser(description='Arricchimento avanzato dei metadati per documenti tecnici')
    parser.add_argument('--input', '-i', required=True, help='File o directory di input')
    parser.add_argument('--output', '-o', required=True, help='File di output per i risultati')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Modello Ollama da utilizzare')
    parser.add_argument('--host', default='http://localhost:11434', help='Host Ollama')
    parser.add_argument('--extensions', '-e', nargs='+', default=['.txt', '.doc', '.docx', '.pdf', '.xls', '.xlsx'], 
                        help='Estensioni dei file da elaborare')
    parser.add_argument('--workers', '-w', type=int, default=4, help='Numero di worker paralleli')
    parser.add_argument('--jsonl', action='store_true', help='Input è un file JSONL')
    
    args = parser.parse_args()
    
    enricher = EnhancedMetadataEnricher(model=args.model, ollama_host=args.host)
    
    if args.jsonl:
        num_processed = enricher.enrich_corpus_jsonl(args.input, args.output)
        print(f"Elaborati {num_processed} documenti")
    elif os.path.isdir(args.input):
        results = enricher.process_directory(
            args.input, 
            output_file=args.output, 
            extensions=args.extensions,
            max_workers=args.workers
        )
        print(f"Elaborati {len(results)} file")
    else:
        result = enricher.process_file(args.input)
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"Risultati salvati in {args.output}")

if __name__ == "__main__":
    main()
