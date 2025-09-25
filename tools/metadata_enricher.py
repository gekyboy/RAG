"""
Metadata Enricher Tool - Estrazione di metadati strutturati da testi tramite LLM.

Questo modulo fornisce funzionalità per arricchire i chunk di testo con metadati 
estratti tramite un LLM (qwen2.5:7b-instruct), salvandoli in formato JSONL parallelo
al corpus originale.
"""

import json
import time
import logging
import re
import os
from typing import Dict, Any, List, Optional, Tuple
import requests
import backoff
import hjson  # pip install hjson

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("metadata_enricher")

# Template per il prompt di estrazione metadata
METADATA_PROMPT_TEMPLATE = """
[INST]
Analizza il seguente testo estratto da documentazione tecnica e genera metadati in JSON.
Estrai SOLO i seguenti elementi se presenti:
1. Un titolo conciso che descrive il contenuto
2. Parole chiave rilevanti (max 5)
3. Riferimenti a norme/standard (es. UNI/ISO, EN)
4. Valori numerici con unità di misura (es. "500 lx", "+0,1 mm")
5. Coppie domanda/risposta che potrebbero essere utili per la ricerca

REGOLE:
- Restituisci SOLO JSON valido
- Usa solo campi presenti nello schema, senza modificarlo
- Se un campo non ha informazioni, usa array vuoto [] o null
- Non inventare informazioni non presenti nel testo
- Estrai TUTTI i valori numerici con unità di misura

TESTO:
{chunk_text}

Genera un JSON secondo questo schema esatto:
{
  "title": "string",
  "keywords": ["string"],
  "norms": ["string"],
  "values": [{"key": "string", "value": "string"}],
  "qa": [{"question": "string", "answer": "string"}]
}
[/INST]
"""

METADATA_SCHEMA = {
    "title": str,
    "keywords": list,
    "norms": list,
    "values": list,
    "qa": list
}

DEFAULT_METADATA = {
    "title": None,
    "keywords": [],
    "norms": [],
    "values": [],
    "qa": []
}

class OllamaClient:
    """Client per interagire con Ollama API."""
    
    def __init__(self, host: str = "http://localhost", port: int = 11434, 
                 timeout_s: int = 30):
        """Inizializzazione client Ollama.
        
        Args:
            host: Host Ollama (default: http://localhost)
            port: Porta Ollama (default: 11434)
            timeout_s: Timeout in secondi per le richieste (default: 30)
        """
        self.base_url = f"{host}:{port}/api"
        self.timeout = timeout_s
        self._session = requests.Session()
    
    def check_model_availability(self, model_name: str) -> bool:
        """Verifica se un modello è disponibile in Ollama.
        
        Args:
            model_name: Nome del modello da verificare
            
        Returns:
            True se il modello è disponibile, False altrimenti
        """
        try:
            response = self._session.get(
                f"{self.base_url}/tags", 
                timeout=self.timeout
            )
            if response.status_code != 200:
                logger.warning(f"Errore nella verifica del modello: {response.status_code}")
                return False
            
            models = response.json().get("models", [])
            return any(m.get("name") == model_name for m in models)
        except Exception as e:
            logger.error(f"Errore nella verifica del modello: {str(e)}")
            return False
    
    @backoff.on_exception(
        backoff.expo,
        (requests.exceptions.RequestException, json.JSONDecodeError),
        max_tries=3,
        max_time=60
    )
    def generate(self, 
                prompt: str, 
                model: str, 
                temperature: float = 0.1, 
                max_tokens: int = 512) -> Tuple[str, bool]:
        """Genera una risposta dal modello.
        
        Args:
            prompt: Prompt da inviare al modello
            model: Nome del modello da utilizzare
            temperature: Temperatura (default: 0.1)
            max_tokens: Numero massimo di token da generare (default: 512)
            
        Returns:
            Tuple[str, bool]: (Testo generato, Success flag)
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "temperature": temperature,
            "num_predict": max_tokens,
            "raw": False,
            "system": ""  # Il sistema è già incluso nel prompt INST
        }
        
        try:
            response = self._session.post(
                f"{self.base_url}/generate",
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                logger.error(f"Errore nella generazione: {response.status_code}")
                return "", False
            
            return response.json().get("response", ""), True
        except Exception as e:
            logger.error(f"Errore nella generazione: {str(e)}")
            return "", False


class MetadataEnricher:
    """Classe per l'arricchimento dei metadati tramite LLM."""
    
    def __init__(self, config: Dict[str, Any]):
        """Inizializzazione dell'arricchitore di metadati.
        
        Args:
            config: Dizionario con la configurazione
        """
        self.config = config
        self.metadata_config = config.get("metadata", {})
        self.ollama_config = config.get("ollama", {})
        
        # Configurazione del client Ollama
        host = self.ollama_config.get("host", "http://localhost")
        port = int(self.ollama_config.get("port", 11434))
        timeout_s = int(self.metadata_config.get("timeout_s", 30))
        self.client = OllamaClient(host, port, timeout_s)
        
        # Modello e parametri
        self.model = self.metadata_config.get("llm", "qwen2.5:7b-instruct")
        self.temperature = float(self.metadata_config.get("temperature", 0.1))
        self.max_tokens = int(self.metadata_config.get("max_tokens", 512))
        self.retries = int(self.metadata_config.get("retries", 1))
        
        # Output path
        schema_config = self.metadata_config.get("schema", {})
        self.output_path = schema_config.get("output_path", "data/metadata_enriched.jsonl")
        
        # Verifica che la cartella esista
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
    
    def check_llm_availability(self) -> bool:
        """Verifica disponibilità del modello configurato.
        
        Returns:
            bool: True se il modello è disponibile, False altrimenti
        """
        return self.client.check_model_availability(self.model)
    
    def _parse_json_response(self, response: str) -> Tuple[Dict[str, Any], bool]:
        """Analizza la risposta JSON dal LLM.
        
        Args:
            response: Risposta dal LLM
            
        Returns:
            Tuple[Dict[str, Any], bool]: (Metadati estratti, Success flag)
        """
        # Cerca di estrarre un blocco JSON dalla risposta
        json_match = re.search(r'(?s)\{.*\}', response)
        if not json_match:
            logger.warning("Nessun JSON trovato nella risposta")
            return DEFAULT_METADATA, False
        
        json_str = json_match.group(0)
        
        # Prova prima con json standard
        try:
            metadata = json.loads(json_str)
            return metadata, True
        except json.JSONDecodeError:
            pass
        
        # Se fallisce, prova con hjson (più permissivo)
        try:
            metadata = hjson.loads(json_str)
            return metadata, True
        except Exception:
            logger.warning("Impossibile parsare il JSON dalla risposta")
            return DEFAULT_METADATA, False
    
    def _validate_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Valida e normalizza i metadati estratti.
        
        Args:
            metadata: Metadati estratti
            
        Returns:
            Dict[str, Any]: Metadati validati e normalizzati
        """
        validated = DEFAULT_METADATA.copy()
        
        # Validazione e normalizzazione dei campi
        if "title" in metadata and metadata["title"]:
            validated["title"] = str(metadata["title"]).strip()
        
        # Liste
        for list_field in ["keywords", "norms"]:
            if list_field in metadata and isinstance(metadata[list_field], list):
                validated[list_field] = [str(item).strip() for item in metadata[list_field] if item]
        
        # Valori
        if "values" in metadata and isinstance(metadata["values"], list):
            validated["values"] = []
            for item in metadata["values"]:
                if isinstance(item, dict) and "key" in item and "value" in item:
                    validated["values"].append({
                        "key": str(item["key"]).strip(),
                        "value": str(item["value"]).strip()
                    })
        
        # QA
        if "qa" in metadata and isinstance(metadata["qa"], list):
            validated["qa"] = []
            for item in metadata["qa"]:
                if isinstance(item, dict) and "question" in item and "answer" in item:
                    validated["qa"].append({
                        "question": str(item["question"]).strip(),
                        "answer": str(item["answer"]).strip()
                    })
        
        return validated
    
    def extract_metadata(self, chunk_id: str, chunk_text: str, 
                      doc_id: str = None, page: int = None) -> Dict[str, Any]:
        """Estrae metadati da un chunk di testo.
        
        Args:
            chunk_id: ID del chunk
            chunk_text: Testo del chunk
            doc_id: ID del documento (opzionale)
            page: Numero di pagina (opzionale)
            
        Returns:
            Dict[str, Any]: Record completo dei metadati
        """
        # Prepara il prompt
        prompt = METADATA_PROMPT_TEMPLATE.format(chunk_text=chunk_text)
        
        # Inizializza il record risultato
        result = {
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "page": page,
            "metadata": DEFAULT_METADATA,
            "extraction_ts": int(time.time()),
            "extraction_status": "error"
        }
        
        # Estrai metadati con retry
        for attempt in range(self.retries + 1):
            response, success = self.client.generate(
                prompt=prompt,
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            if success:
                metadata, json_ok = self._parse_json_response(response)
                if json_ok:
                    validated_metadata = self._validate_metadata(metadata)
                    result["metadata"] = validated_metadata
                    result["extraction_status"] = "success"
                    break
            
            if attempt < self.retries:
                logger.info(f"Tentativo {attempt+1} fallito, riprovo...")
                time.sleep(2 ** attempt)  # Backoff esponenziale
        
        return result
    
    def save_metadata(self, metadata_record: Dict[str, Any]) -> None:
        """Salva un record di metadati nel file JSONL.
        
        Args:
            metadata_record: Record di metadati da salvare
        """
        with open(self.output_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(metadata_record, ensure_ascii=False) + "\n")
    
    def process_chunk(self, chunk_id: str, chunk_text: str, 
                     doc_id: str = None, page: int = None) -> Dict[str, Any]:
        """Processa un singolo chunk ed estrae i metadati.
        
        Args:
            chunk_id: ID del chunk
            chunk_text: Testo del chunk
            doc_id: ID del documento (opzionale)
            page: Numero di pagina (opzionale)
            
        Returns:
            Dict[str, Any]: Record dei metadati estratti
        """
        metadata_record = self.extract_metadata(chunk_id, chunk_text, doc_id, page)
        self.save_metadata(metadata_record)
        return metadata_record
    
    def process_corpus(self, corpus_jsonl: str, limit: int = None, 
                      skip_existing: bool = True) -> int:
        """Processa un intero corpus JSONL ed estrae metadati.
        
        Args:
            corpus_jsonl: Percorso al file corpus JSONL
            limit: Limite di chunk da processare (opzionale)
            skip_existing: Se True, salta i chunk già processati
            
        Returns:
            int: Numero di chunk processati
        """
        # Carica eventuali ID già processati
        processed_ids = set()
        if os.path.exists(self.output_path) and skip_existing:
            with open(self.output_path, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        record = json.loads(line)
                        processed_ids.add(record.get("chunk_id"))
                    except:
                        continue
        
        # Processa il corpus
        count = 0
        with open(corpus_jsonl, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    chunk = json.loads(line)
                    chunk_id = chunk.get("id")
                    
                    if skip_existing and chunk_id in processed_ids:
                        continue
                    
                    chunk_text = chunk.get("text", "")
                    metadata = chunk.get("metadata", {})
                    doc_id = metadata.get("doc_id")
                    page = metadata.get("page")
                    
                    self.process_chunk(chunk_id, chunk_text, doc_id, page)
                    count += 1
                    
                    if limit and count >= limit:
                        break
                    
                    # Log progress every 10 chunks
                    if count % 10 == 0:
                        logger.info(f"Processati {count} chunk")
                        
                except Exception as e:
                    logger.error(f"Errore nel processare un chunk: {str(e)}")
                    continue
        
        return count

# Esempio di utilizzo
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Metadata Enricher Tool")
    parser.add_argument("--config", type=str, required=True, help="Path to config YAML")
    parser.add_argument("--limit", type=int, help="Limit the number of chunks to process")
    parser.add_argument("--force", action="store_true", help="Process all chunks, including existing ones")
    args = parser.parse_args()
    
    # Carica configurazione
    from rag_local.rag.config import load_config
    cfg = load_config(args.config)
    
    # Verifica se metadata è abilitato
    if not getattr(cfg, "metadata", {}).get("enabled", False):
        logger.error("Metadata extraction is not enabled in config")
        exit(1)
    
    # Crea enricher
    enricher = MetadataEnricher(cfg)
    
    # Verifica disponibilità LLM
    if not enricher.check_llm_availability():
        logger.error(f"LLM {enricher.model} non disponibile in Ollama")
        exit(1)
    
    # Processa corpus
    corpus_path = cfg.paths.get("corpus_jsonl")
    if not corpus_path or not os.path.exists(corpus_path):
        logger.error(f"Corpus JSONL non trovato: {corpus_path}")
        exit(1)
    
    # Processa corpus
    count = enricher.process_corpus(
        corpus_path, 
        limit=args.limit,
        skip_existing=not args.force
    )
    
    logger.info(f"Processati {count} chunk. Metadati salvati in {enricher.output_path}")
