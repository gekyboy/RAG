#!/usr/bin/env python
"""
Metadata Enricher Tool - Estrazione di metadati strutturati da testi tramite LLM.

Questo modulo fornisce funzionalità per arricchire i chunk di testo con metadati 
estratti tramite un LLM (qwen2.5:7b-instruct), salvandoli in formato JSONL parallelo
al corpus originale.

Versione ottimizzata con maggiore enfasi sui valori numerici e riferimenti normativi.
"""

import json
import time
import logging
import re
import os
from typing import Dict, Any, List, Optional, Tuple
import requests
import backoff
try:
    import hjson  # pip install hjson
except ImportError:
    print("[AVVISO] Libreria hjson non trovata. Installare con 'pip install hjson'")
    raise

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger("metadata_enricher")

# Prompt LLM ottimizzato per estrarre valori numerici e norme
METADATA_EXTRACT_PROMPT = """[INST]
Sei un assistente specializzato nell'estrazione di metadati strutturati da testi tecnici.
Estrai i seguenti dati dal testo e formattali in JSON:

1. TITLE: Un titolo descrittivo che riassume il contenuto del testo
2. KEYWORDS: Parole chiave rilevanti per la ricerca
3. NORMS: TUTTE le norme o standard citati (UNI, ISO, EN, ecc.)
4. VALUES: TUTTI i valori numerici con unità di misura (es. 500 lx, 10-50°C, +0,1 mm, 1 mese, 60 punti)
5. QA: Domande e risposte potenziali basate sul testo

REGOLE:
- Estrai con priorità assoluta TUTTI i valori numerici con unità di misura
- Estrai con priorità elevata TUTTI i riferimenti a norme (UNI, ISO, EN, ecc.)
- Sii molto preciso con i numeri: mantieni il formato esatto (+0,1 mm, non 0,1 mm)
- Cerca valori specifici: temperature, luminosità, tolleranze, punteggi, ecc.
- Se un campo non ha informazioni, usa array vuoto [] o null
- Non inventare informazioni non presenti nel testo

TESTO:
{chunk_text}

Genera un JSON secondo questo schema esatto:
{
  "title": "string",
  "keywords": ["string"],
  "norms": ["string"],
  "values": [{"key": "descrizione", "value": "valore numerico con unità"}],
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
            host: Host Ollama
            port: Porta Ollama
            timeout_s: Timeout in secondi
        """
        self.base_url = f"{host}:{port}/api"
        self.timeout = timeout_s
        self._session = requests.Session()
    
    @backoff.on_exception(backoff.expo, 
                          (requests.exceptions.RequestException, 
                           requests.exceptions.Timeout),
                          max_tries=3)
    def generate(self, model: str, prompt: str, 
                 temperature: float = 0.2, max_tokens: int = 1024) -> str:
        """Genera completamento tramite Ollama.
        
        Args:
            model: Nome modello Ollama
            prompt: Prompt da inviare
            temperature: Temperatura di sampling
            max_tokens: Numero massimo token generati
            
        Returns:
            Testo generato
        """
        url = f"{self.base_url}/generate"
        
        payload = {
            "model": model,
            "prompt": prompt,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "raw": False,
        }
        
        try:
            response = self._session.post(url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            return response.json().get('response', '')
        except requests.exceptions.HTTPError as e:
            logger.error(f"Errore HTTP da Ollama: {e}")
            raise
        except requests.exceptions.ConnectionError:
            logger.error(f"Impossibile connettersi a Ollama su {url}")
            raise
        except requests.exceptions.Timeout:
            logger.error(f"Timeout richiesta a Ollama dopo {self.timeout}s")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Errore generico richiesta Ollama: {e}")
            raise
    
    def check_model_available(self, model: str) -> bool:
        """Verifica se un modello è disponibile in Ollama.
        
        Args:
            model: Nome modello da verificare
            
        Returns:
            True se il modello è disponibile, False altrimenti
        """
        try:
            url = f"{self.base_url}/tags"
            response = self._session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            models = []
            
            # Adattato per gestire diverse versioni API
            if "models" in data:
                models = [m.get("name", "") for m in data["models"]]
            else:
                models = [m.get("name", "") for m in data.get("models", [])]
                
            # Controlla se il modello è presente (anche come prefisso)
            model_name = model.split(':')[0] if ':' in model else model
            matching = [m for m in models if m.startswith(model_name)]
            
            return len(matching) > 0
            
        except Exception as e:
            logger.error(f"Errore verifica modello {model}: {e}")
            return False


class MetadataEnricher:
    """Strumento per estrazione metadati da testo tramite LLM."""
    
    def __init__(self, config: Dict[str, Any]):
        """Inizializzazione.
        
        Args:
            config: Configurazione con parametri per metadata
        """
        cfg = config.get("metadata", {})
        
        self.enabled = cfg.get("enabled", False)
        if not self.enabled:
            logger.info("Estrazione metadati disabilitata")
            return
        
        # Parametri modello
        self.model = cfg.get("llm", "qwen2.5:7b-instruct")
        self.temperature = cfg.get("temperature", 0.2)
        self.max_tokens = cfg.get("max_tokens", 1024)
        self.retries = cfg.get("retries", 1)
        self.timeout_s = cfg.get("timeout_s", 30)
        
        # Schema output
        schema_cfg = cfg.get("schema", {})
        self.output_path = schema_cfg.get("output_path", "data/metadata_enriched.jsonl")
        self.format_version = schema_cfg.get("format_version", "1.0")
        
        # Client Ollama
        self.client = OllamaClient(timeout_s=self.timeout_s)
        
        logger.info(f"Inizializzato MetadataEnricher con modello {self.model}")
        
    def check_llm_availability(self) -> bool:
        """Verifica disponibilità LLM.
        
        Returns:
            True se il modello è disponibile, False altrimenti
        """
        if not self.enabled:
            return False
            
        available = self.client.check_model_available(self.model)
        if not available:
            logger.error(f"Modello LLM {self.model} non disponibile in Ollama")
        return available
    
    def _extract_json_from_response(self, text: str) -> Optional[Dict[str, Any]]:
        """Estrae JSON dalla risposta del modello.
        
        Args:
            text: Testo risposta LLM
            
        Returns:
            Dizionario con metadati o None se parsing fallito
        """
        # Pattern per trovare JSON valido nella risposta
        json_pattern = r'({[\s\S]*?})'
        
        # Cerca tutti i blocchi JSON
        matches = re.findall(json_pattern, text)
        
        if not matches:
            logger.warning(f"Nessun blocco JSON trovato nella risposta: {text[:100]}...")
            return None
            
        # Prova a parsare ogni match
        for match in matches:
            try:
                # Prima con json standard
                return json.loads(match)
            except json.JSONDecodeError:
                # Poi con hjson che è più tollerante
                try:
                    return hjson.loads(match)
                except hjson.HjsonDecodeError:
                    continue
        
        # Se arriviamo qui, nessun match è stato parsato correttamente
        logger.warning(f"Nessun blocco JSON valido nella risposta")
        return None
    
    def extract_metadata(self, chunk_text: str) -> Dict[str, Any]:
        """Estrae metadati da un chunk di testo.
        
        Args:
            chunk_text: Testo del chunk
            
        Returns:
            Dizionario con metadati estratti
        """
        if not self.enabled:
            return DEFAULT_METADATA.copy()
            
        # Prepara prompt
        prompt = METADATA_EXTRACT_PROMPT.format(chunk_text=chunk_text)
        
        # Tentativi multipli
        for attempt in range(self.retries + 1):
            try:
                if attempt > 0:
                    logger.info(f"Tentativo {attempt} di estrazione metadati")
                    time.sleep(2)  # Pausa tra tentativi
                    
                # Chiama LLM
                response = self.client.generate(
                    model=self.model,
                    prompt=prompt,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
                
                # Estrai JSON
                metadata = self._extract_json_from_response(response)
                
                # Validazione
                if not metadata:
                    continue
                    
                # Verifica schema
                for field, expected_type in METADATA_SCHEMA.items():
                    if field not in metadata:
                        metadata[field] = DEFAULT_METADATA.get(field)
                    elif not isinstance(metadata[field], expected_type):
                        metadata[field] = DEFAULT_METADATA.get(field)
                
                logger.info(f"Metadati estratti: {metadata.get('norms')}, {len(metadata.get('values', []))} valori")
                return metadata
                
            except Exception as e:
                logger.error(f"Errore estrazione metadati: {e}")
                
        # Se arriviamo qui, tutti i tentativi sono falliti
        logger.warning(f"Tutti i tentativi di estrazione metadati falliti")
        return DEFAULT_METADATA.copy()
        
    def process_corpus(self, corpus_path: str) -> int:
        """Processa un intero corpus ed estrae metadati.
        
        Args:
            corpus_path: Percorso file corpus JSONL
            
        Returns:
            Numero di chunk elaborati
        """
        if not self.enabled:
            logger.warning("Estrazione metadati disabilitata")
            return 0
            
        if not os.path.exists(corpus_path):
            logger.error(f"File corpus non trovato: {corpus_path}")
            return 0
            
        # Estrai base directory dal corpus path per output
        output_dir = os.path.dirname(self.output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
            logger.info(f"Directory output creata: {output_dir}")
            
        # Leggi corpus
        corpus = []
        try:
            with open(corpus_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        corpus.append(json.loads(line))
        except Exception as e:
            logger.error(f"Errore lettura corpus: {e}")
            return 0
            
        logger.info(f"Corpus caricato: {len(corpus)} chunk")
        
        # Estrai metadati
        enriched_count = 0
        metadata_corpus = []
        
        for chunk in corpus:
            chunk_id = chunk.get('id')
            chunk_text = chunk.get('text', '')
            
            logger.info(f"Elaborazione chunk {enriched_count+1}/{len(corpus)}: {chunk_id[:8]}...")
            
            # Estrai metadati
            metadata = self.extract_metadata(chunk_text)
            
            # Crea record JSONL
            metadata_record = {
                "id": chunk_id,
                "metadata": metadata,
                "format_version": self.format_version
            }
            
            metadata_corpus.append(metadata_record)
            enriched_count += 1
            
            # Salvataggio incrementale ogni 10 chunk
            if enriched_count % 10 == 0:
                self._save_metadata_corpus(metadata_corpus, self.output_path)
                logger.info(f"Salvati metadati per {enriched_count} chunk")
                
        # Salvataggio finale
        if metadata_corpus:
            self._save_metadata_corpus(metadata_corpus, self.output_path)
            logger.info(f"Salvati metadati per {enriched_count} chunk in {self.output_path}")
            
        return enriched_count
            
    def _save_metadata_corpus(self, metadata_corpus: List[Dict[str, Any]], output_path: str) -> None:
        """Salva corpus metadati in formato JSONL.
        
        Args:
            metadata_corpus: Lista di record metadati
            output_path: Percorso file output
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                for record in metadata_corpus:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
        except Exception as e:
            logger.error(f"Errore salvataggio metadati: {e}")


if __name__ == "__main__":
    # Test standalone
    import sys
    
    if len(sys.argv) != 2:
        print(f"Uso: python {sys.argv[0]} <test_file.txt>")
        sys.exit(1)
        
    test_file = sys.argv[1]
    if not os.path.exists(test_file):
        print(f"File non trovato: {test_file}")
        sys.exit(1)
        
    with open(test_file, 'r', encoding='utf-8') as f:
        test_text = f.read()
        
    # Configurazione test
    test_config = {
        "metadata": {
            "enabled": True,
            "llm": "qwen2.5:7b-instruct",
            "temperature": 0.2,
            "max_tokens": 1024,
            "retries": 1,
            "timeout_s": 30,
            "schema": {
                "output_path": "metadata_test.jsonl",
                "format_version": "1.0"
            }
        }
    }
    
    # Test estrazione
    enricher = MetadataEnricher(test_config)
    if not enricher.check_llm_availability():
        print(f"Modello LLM {enricher.model} non disponibile")
        sys.exit(1)
        
    metadata = enricher.extract_metadata(test_text)
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
