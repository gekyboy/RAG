#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il Named Entity Recognition (NER).
Implementa approcci ibridi che combinano regex e LLM per l'estrazione di entità.
"""

import os
import re
import json
import time
import requests
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Set
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger

logger = get_component_logger("enrichment.ner")

@dataclass
class Entity:
    """Rappresentazione di un'entità estratta."""
    text: str
    type: str
    start: int
    end: int
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class NERExtractor:
    """
    Classe base per l'estrazione di entità.
    """
    
    def __init__(self):
        """Inizializza l'estrattore di entità."""
        pass
    
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Estrae entità da un testo.
        
        Args:
            text: Testo da analizzare
            
        Returns:
            List[Entity]: Lista di entità
        """
        raise NotImplementedError("Metodo non implementato")


class RegexNERExtractor(NERExtractor):
    """
    Estrattore di entità basato su espressioni regolari.
    """
    
    def __init__(self):
        """Inizializza l'estrattore di entità basato su regex."""
        super().__init__()
        
        # Definisci i pattern regex per diversi tipi di entità
        self.patterns = {
            # Norme tecniche (es. UNI EN ISO 9001)
            "NORM": [
                r'\b(?:UNI|EN|ISO|IEC|ASTM|DIN|BS|CEI)\s+(?:[A-Z0-9]+[-\s])*[0-9]+(?:[-:][0-9]+)*(?:[-:][0-9]+)*\b'
            ],
            # Codici documentali (es. IL-08_21, PS-06_01)
            "DOC_CODE": [
                r'\b(?:IL|PS|MR|WO)[-_](?:[0-9]{2})[-_](?:[0-9]{2})\b',
                r'\b(?:IL|PS|MR|WO)[-_](?:[0-9]{2})[-_](?:[0-9]{2})(?:_Rev[0-9]{2})\b'
            ],
            # Valori numerici con unità di misura (es. 500 lx, 10°C)
            "MEASUREMENT": [
                r'\b[0-9]+(?:\.[0-9]+)?\s*(?:mm|cm|m|km|g|kg|s|min|h|lx|°C|°|MPa|kPa|bar|N|kN|W|kW|V|A|Ω|Hz|dB|lux)\b'
            ],
            # Percentuali (es. 50%, 12.5%)
            "PERCENTAGE": [
                r'\b[0-9]+(?:\.[0-9]+)?\s*%\b'
            ],
            # Date (es. 01/01/2025, 2025-01-01)
            "DATE": [
                r'\b(?:[0-3]?[0-9]\/[0-1]?[0-9]\/(?:19|20)[0-9]{2})\b',
                r'\b(?:19|20)[0-9]{2}-[0-1]?[0-9]-[0-3]?[0-9]\b'
            ],
            # Revisioni (es. Rev01, Rev.02)
            "REVISION": [
                r'\bRev\.?[0-9]{2}\b'
            ]
        }
        
        logger.info(f"RegexNERExtractor inizializzato con {sum(len(patterns) for patterns in self.patterns.values())} pattern")
    
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Estrae entità da un testo utilizzando pattern regex.
        
        Args:
            text: Testo da analizzare
            
        Returns:
            List[Entity]: Lista di entità
        """
        entities = []
        
        # Applica ogni pattern
        for entity_type, patterns in self.patterns.items():
            for pattern in patterns:
                for match in re.finditer(pattern, text):
                    entity = Entity(
                        text=match.group(0),
                        type=entity_type,
                        start=match.start(),
                        end=match.end(),
                        confidence=1.0  # Massima confidenza per le regex
                    )
                    entities.append(entity)
        
        # Ordina le entità per posizione
        entities.sort(key=lambda e: e.start)
        
        # Rimuovi le entità duplicate o sovrapposte
        entities = self._remove_overlapping_entities(entities)
        
        logger.info(f"Estratte {len(entities)} entità con regex")
        return entities
    
    def _remove_overlapping_entities(self, entities: List[Entity]) -> List[Entity]:
        """
        Rimuove le entità sovrapposte, mantenendo quelle con maggiore confidenza.
        
        Args:
            entities: Lista di entità
            
        Returns:
            List[Entity]: Lista di entità senza sovrapposizioni
        """
        if not entities:
            return []
        
        # Ordina le entità per posizione e poi per confidenza (decrescente)
        sorted_entities = sorted(entities, key=lambda e: (e.start, -e.confidence))
        
        # Rimuovi le sovrapposizioni
        result = [sorted_entities[0]]
        
        for entity in sorted_entities[1:]:
            prev_entity = result[-1]
            
            # Se l'entità corrente si sovrappone alla precedente
            if entity.start < prev_entity.end:
                # Se l'entità corrente ha maggiore confidenza, sostituisci la precedente
                if entity.confidence > prev_entity.confidence:
                    result[-1] = entity
            else:
                # Nessuna sovrapposizione, aggiungi l'entità
                result.append(entity)
        
        return result


class LLMNERExtractor(NERExtractor):
    """
    Estrattore di entità basato su LLM.
    """
    
    def __init__(
        self, 
        model: str = "llama3:8b",
        host: str = "http://localhost",
        port: int = 11434,
        timeout: int = 60,
        prompt_template: str = "ner_extraction.txt",
        templates_dir: str = "templates",
        max_input_length: int = 8000
    ):
        """
        Inizializza l'estrattore di entità basato su LLM.
        
        Args:
            model: Modello LLM da utilizzare
            host: Host del server Ollama
            port: Porta del server Ollama
            timeout: Timeout per le richieste
            prompt_template: Template per il prompt
            templates_dir: Directory dei template
            max_input_length: Lunghezza massima dell'input
        """
        super().__init__()
        
        self.model = model
        self.host = host
        self.port = port
        self.timeout = timeout
        self.prompt_template = prompt_template
        self.templates_dir = templates_dir
        self.max_input_length = max_input_length
        
        # Carica il template del prompt
        self.prompt_text = self._load_prompt_template()
        
        logger.info(f"LLMNERExtractor inizializzato: model={model}, max_input_length={max_input_length}")
    
    def _load_prompt_template(self) -> str:
        """
        Carica il template del prompt.
        
        Returns:
            str: Template del prompt
        """
        template_path = os.path.join(self.templates_dir, self.prompt_template)
        
        try:
            with open(template_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Errore nel caricamento del template {template_path}: {e}")
            # Template di fallback
            return """
            Sei un esperto di analisi documentale tecnica. Estrai tutte le entità specifiche dal seguente testo:

            TESTO:
            {{text}}

            Identifica le seguenti categorie di entità:
            1. Norme tecniche (es. UNI EN ISO 9001)
            2. Codici documentali (es. IL-08_21, PS-06_01)
            3. Valori numerici con unità di misura (es. 500 lx, 10°C)
            4. Riferimenti a procedure o istruzioni
            5. Ruoli o responsabilità

            Fornisci il risultato in formato JSON:
            {
              "entities": [
                {
                  "text": "testo dell'entità",
                  "type": "tipo di entità",
                  "start": indice inizio,
                  "end": indice fine
                }
              ]
            }
            """
    
    def _call_llm(self, prompt: str) -> str:
        """
        Chiama il LLM per generare una risposta.
        
        Args:
            prompt: Prompt per il LLM
            
        Returns:
            str: Risposta del LLM
        """
        api_url = f"{self.host}:{self.port}/api/generate"
        
        try:
            response = requests.post(
                api_url,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=self.timeout
            )
            
            response.raise_for_status()
            result = response.json()
            
            return result.get("response", "")
        
        except Exception as e:
            logger.error(f"Errore nella chiamata al LLM: {e}")
            return ""
    
    def _parse_llm_response(self, response: str) -> List[Dict[str, Any]]:
        """
        Analizza la risposta del LLM.
        
        Args:
            response: Risposta del LLM
            
        Returns:
            List[Dict[str, Any]]: Lista di entità
        """
        try:
            # Estrai il JSON dalla risposta
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = response
            
            # Pulisci il JSON
            json_str = json_str.strip()
            if json_str.startswith('```') and json_str.endswith('```'):
                json_str = json_str[3:-3].strip()
            
            # Analizza il JSON
            result = json.loads(json_str)
            
            # Verifica che il risultato abbia il formato atteso
            if "entities" not in result or not isinstance(result["entities"], list):
                raise ValueError("Formato JSON non valido: manca la chiave 'entities' o non è una lista")
            
            return result["entities"]
        
        except Exception as e:
            logger.error(f"Errore nell'analisi della risposta del LLM: {e}")
            return []
    
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Estrae entità da un testo utilizzando un LLM.
        
        Args:
            text: Testo da analizzare
            
        Returns:
            List[Entity]: Lista di entità
        """
        if not text:
            logger.warning("Testo vuoto, nessuna entità estratta")
            return []
        
        # Limita la lunghezza del testo
        if len(text) > self.max_input_length:
            logger.warning(f"Testo troppo lungo ({len(text)} caratteri), troncato a {self.max_input_length} caratteri")
            text = text[:self.max_input_length]
        
        try:
            # Prepara il prompt
            prompt = self.prompt_text.replace("{{text}}", text)
            
            # Chiama il LLM
            response = self._call_llm(prompt)
            
            # Analizza la risposta
            entities_data = self._parse_llm_response(response)
            
            # Crea le entità
            entities = []
            
            for entity_data in entities_data:
                try:
                    entity = Entity(
                        text=entity_data.get("text", ""),
                        type=entity_data.get("type", "UNKNOWN"),
                        start=entity_data.get("start", 0),
                        end=entity_data.get("end", 0),
                        confidence=0.9  # Confidenza per le entità LLM
                    )
                    
                    # Verifica che l'entità sia valida
                    if entity.text and entity.start < entity.end and entity.start >= 0 and entity.end <= len(text):
                        entities.append(entity)
                except Exception as e:
                    logger.warning(f"Errore nella creazione dell'entità: {e}")
            
            logger.info(f"Estratte {len(entities)} entità con LLM")
            return entities
        
        except Exception as e:
            logger.error(f"Errore nell'estrazione di entità con LLM: {e}")
            return []


class HybridNERExtractor(NERExtractor):
    """
    Estrattore di entità ibrido che combina regex e LLM.
    """
    
    def __init__(
        self, 
        llm_extractor: Optional[LLMNERExtractor] = None,
        regex_extractor: Optional[RegexNERExtractor] = None,
        llm_enabled: bool = True,
        regex_enabled: bool = True,
        llm_threshold: int = 1000,
        fallback_enabled: bool = True
    ):
        """
        Inizializza l'estrattore di entità ibrido.
        
        Args:
            llm_extractor: Estrattore di entità basato su LLM
            regex_extractor: Estrattore di entità basato su regex
            llm_enabled: Se True, utilizza l'estrattore LLM
            regex_enabled: Se True, utilizza l'estrattore regex
            llm_threshold: Soglia per l'utilizzo di LLM (in caratteri)
            fallback_enabled: Se True, utilizza il fallback in caso di errore
        """
        super().__init__()
        
        self.llm_extractor = llm_extractor or LLMNERExtractor()
        self.regex_extractor = regex_extractor or RegexNERExtractor()
        
        self.llm_enabled = llm_enabled
        self.regex_enabled = regex_enabled
        self.llm_threshold = llm_threshold
        self.fallback_enabled = fallback_enabled
        
        logger.info(f"HybridNERExtractor inizializzato: llm_enabled={llm_enabled}, regex_enabled={regex_enabled}")
    
    def extract_entities(self, text: str) -> List[Entity]:
        """
        Estrae entità da un testo utilizzando un approccio ibrido.
        
        Args:
            text: Testo da analizzare
            
        Returns:
            List[Entity]: Lista di entità
        """
        if not text:
            logger.warning("Testo vuoto, nessuna entità estratta")
            return []
        
        entities = []
        
        # Estrai entità con regex
        if self.regex_enabled:
            try:
                regex_entities = self.regex_extractor.extract_entities(text)
                entities.extend(regex_entities)
            except Exception as e:
                logger.error(f"Errore nell'estrazione di entità con regex: {e}")
        
        # Estrai entità con LLM se il testo è abbastanza lungo
        if self.llm_enabled and len(text) >= self.llm_threshold:
            try:
                llm_entities = self.llm_extractor.extract_entities(text)
                entities.extend(llm_entities)
            except Exception as e:
                logger.error(f"Errore nell'estrazione di entità con LLM: {e}")
                
                # Se il fallback è abilitato e non abbiamo entità regex, riprova con regex
                if self.fallback_enabled and not entities and self.regex_enabled:
                    logger.warning("Fallback a regex per l'estrazione di entità")
                    try:
                        regex_entities = self.regex_extractor.extract_entities(text)
                        entities.extend(regex_entities)
                    except Exception as e2:
                        logger.error(f"Errore nel fallback a regex: {e2}")
        
        # Rimuovi le entità duplicate o sovrapposte
        entities = self._merge_entities(entities)
        
        logger.info(f"Estratte {len(entities)} entità con approccio ibrido")
        return entities
    
    def _merge_entities(self, entities: List[Entity]) -> List[Entity]:
        """
        Unisce le entità, rimuovendo duplicati e sovrapposizioni.
        
        Args:
            entities: Lista di entità
            
        Returns:
            List[Entity]: Lista di entità unite
        """
        if not entities:
            return []
        
        # Crea un dizionario per tenere traccia delle entità per ogni span
        span_to_entity = {}
        
        for entity in entities:
            span = (entity.start, entity.end)
            
            if span in span_to_entity:
                # Se abbiamo già un'entità per questo span, mantieni quella con maggiore confidenza
                if entity.confidence > span_to_entity[span].confidence:
                    span_to_entity[span] = entity
            else:
                span_to_entity[span] = entity
        
        # Converti il dizionario in una lista
        result = list(span_to_entity.values())
        
        # Ordina le entità per posizione
        result.sort(key=lambda e: e.start)
        
        return result


def extract_entities(
    text: str,
    strategy: str = "hybrid",
    model: str = "llama3:8b",
    host: str = "http://localhost",
    port: int = 11434,
    timeout: int = 60,
    prompt_template: str = "ner_extraction.txt",
    templates_dir: str = "templates",
    max_input_length: int = 8000,
    llm_threshold: int = 1000,
    fallback_enabled: bool = True
) -> List[Entity]:
    """
    Estrae entità da un testo.
    
    Args:
        text: Testo da analizzare
        strategy: Strategia di estrazione ('regex', 'llm', 'hybrid')
        model: Modello LLM da utilizzare
        host: Host del server Ollama
        port: Porta del server Ollama
        timeout: Timeout per le richieste
        prompt_template: Template per il prompt
        templates_dir: Directory dei template
        max_input_length: Lunghezza massima dell'input
        llm_threshold: Soglia per l'utilizzo di LLM (in caratteri)
        fallback_enabled: Se True, utilizza il fallback in caso di errore
        
    Returns:
        List[Entity]: Lista di entità
    """
    if strategy == "regex":
        extractor = RegexNERExtractor()
    elif strategy == "llm":
        extractor = LLMNERExtractor(
            model=model,
            host=host,
            port=port,
            timeout=timeout,
            prompt_template=prompt_template,
            templates_dir=templates_dir,
            max_input_length=max_input_length
        )
    elif strategy == "hybrid":
        llm_extractor = LLMNERExtractor(
            model=model,
            host=host,
            port=port,
            timeout=timeout,
            prompt_template=prompt_template,
            templates_dir=templates_dir,
            max_input_length=max_input_length
        )
        regex_extractor = RegexNERExtractor()
        
        extractor = HybridNERExtractor(
            llm_extractor=llm_extractor,
            regex_extractor=regex_extractor,
            llm_enabled=True,
            regex_enabled=True,
            llm_threshold=llm_threshold,
            fallback_enabled=fallback_enabled
        )
    else:
        logger.warning(f"Strategia di estrazione non riconosciuta: {strategy}. Utilizzo 'regex'.")
        extractor = RegexNERExtractor()
    
    return extractor.extract_entities(text)


import re  # Importazione aggiunta per il modulo re utilizzato in _parse_llm_response

if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Testo di esempio
    text = """
    # Controllo visivo delle saldature (IL-08_21)
    
    ## Scopo e campo di applicazione
    
    La presente istruzione definisce le modalità operative per il controllo visivo delle saldature in conformità alle norme UNI EN ISO 9712, UNI EN ISO 17637 e UNI EN ISO 5817.
    
    ## Responsabilità
    
    Il Responsabile del Controllo Qualità è responsabile dell'applicazione della presente istruzione.
    
    ## Riferimenti
    
    - UNI EN ISO 9712: Qualificazione e certificazione del personale addetto alle prove non distruttive
    - UNI EN ISO 17637: Controllo non distruttivo delle saldature - Esame visivo di giunti saldati per fusione
    - UNI EN ISO 5817: Saldatura - Giunti saldati per fusione di acciai, nichel, titanio e loro leghe - Livelli di qualità delle imperfezioni
    
    ## Condizioni ambientali
    
    Il controllo visivo deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.
    
    ## Procedura
    
    1. Verificare che la temperatura ambiente sia compresa tra 10°C e 40°C.
    2. Misurare l'illuminazione con il luxometro e verificare che sia almeno 500 lx.
    3. Esaminare la saldatura con una lente di ingrandimento 2x.
    4. Verificare l'assenza di difetti secondo la norma UNI EN ISO 5817.
    5. Compilare il modulo MR-08_66 con i risultati del controllo.
    
    ## Revisioni
    
    - Rev01: Prima emissione (01/01/2025)
    """
    
    # Estrai entità con diverse strategie
    strategies = ["regex", "llm", "hybrid"]
    
    for strategy in strategies:
        print(f"\nStrategia: {strategy}")
        entities = extract_entities(text, strategy=strategy)
        
        for entity in entities:
            print(f"  {entity.text} ({entity.type}) [{entity.start}:{entity.end}] - Confidenza: {entity.confidence:.2f}")
    
    # Estrai entità con approccio ibrido personalizzato
    print("\nApproccio ibrido personalizzato:")
    
    llm_extractor = LLMNERExtractor(
        model="llama3:8b",
        max_input_length=4000
    )
    
    regex_extractor = RegexNERExtractor()
    
    hybrid_extractor = HybridNERExtractor(
        llm_extractor=llm_extractor,
        regex_extractor=regex_extractor,
        llm_threshold=500
    )
    
    entities = hybrid_extractor.extract_entities(text)
    
    for entity in entities:
        print(f"  {entity.text} ({entity.type}) [{entity.start}:{entity.end}] - Confidenza: {entity.confidence:.2f}")
