#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per il chunking semantico e ibrido.
Utilizza LLM per identificare confini semantici naturali e arricchire i chunk con informazioni semantiche.
"""

import os
import json
import time
import requests
import logging
from typing import List, Dict, Any, Optional, Union, Tuple, Callable
from dataclasses import dataclass, field

from rag.core.logger import get_component_logger
from rag.ingest.chunking import TextChunk, TextChunker, chunk_text

logger = get_component_logger("ingest.semantic_chunking")

class SemanticChunker:
    """
    Chunker semantico che utilizza un LLM per identificare confini semantici naturali.
    """
    
    def __init__(
        self, 
        model: str = "llama3:8b",
        host: str = "http://localhost",
        port: int = 11434,
        timeout: int = 60,
        prompt_template: str = "chunk_semantic.txt",
        templates_dir: str = "templates",
        chunk_size: int = 800,
        chunk_overlap: int = 200,
        min_chunk_size: int = 100,
        max_chunk_size: int = 1500,
        fallback_strategy: str = "recursive",
        fallback_enabled: bool = True
    ):
        """
        Inizializza il chunker semantico.
        
        Args:
            model: Modello LLM da utilizzare
            host: Host del server Ollama
            port: Porta del server Ollama
            timeout: Timeout per le richieste
            prompt_template: Template per il prompt
            templates_dir: Directory dei template
            chunk_size: Dimensione target dei chunk
            chunk_overlap: Sovrapposizione tra chunk consecutivi
            min_chunk_size: Dimensione minima dei chunk
            max_chunk_size: Dimensione massima dei chunk
            fallback_strategy: Strategia di fallback ('simple', 'sentence', 'paragraph', 'recursive')
            fallback_enabled: Se True, utilizza la strategia di fallback in caso di errore
        """
        self.model = model
        self.host = host
        self.port = port
        self.timeout = timeout
        self.prompt_template = prompt_template
        self.templates_dir = templates_dir
        
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        
        self.fallback_strategy = fallback_strategy
        self.fallback_enabled = fallback_enabled
        
        # Carica il template del prompt
        self.prompt_text = self._load_prompt_template()
        
        logger.info(f"SemanticChunker inizializzato: model={model}, chunk_size={chunk_size}, chunk_overlap={chunk_overlap}")
    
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
            Sei un esperto di analisi documentale. Il tuo compito è dividere il seguente testo in chunk semanticamente coerenti.
            Per ogni chunk, identifica un titolo rappresentativo e i concetti chiave.

            TESTO:
            {{text}}

            Fornisci il risultato in formato JSON:
            {
              "chunks": [
                {
                  "text": "testo del chunk",
                  "title": "titolo rappresentativo",
                  "key_concepts": ["concetto1", "concetto2", "..."]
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
            List[Dict[str, Any]]: Lista di chunk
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
            if "chunks" not in result or not isinstance(result["chunks"], list):
                raise ValueError("Formato JSON non valido: manca la chiave 'chunks' o non è una lista")
            
            return result["chunks"]
        
        except Exception as e:
            logger.error(f"Errore nell'analisi della risposta del LLM: {e}")
            return []
    
    def create_chunks(
        self, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Crea chunk semantici da un testo.
        
        Args:
            text: Testo da dividere in chunk
            metadata: Metadati da associare ai chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        if not text:
            logger.warning("Testo vuoto, nessun chunk creato")
            return []
        
        # Se il testo è troppo lungo, dividilo in parti più piccole
        if len(text) > 8000:
            logger.info(f"Testo troppo lungo ({len(text)} caratteri), dividendo in parti più piccole")
            
            # Dividi il testo in parti più piccole
            parts = self._split_text_into_parts(text, 7000)
            
            # Crea chunk per ogni parte
            all_chunks = []
            current_start = 0
            
            for part in parts:
                part_chunks = self.create_chunks(part, metadata)
                
                # Aggiorna gli indici di inizio e fine
                for chunk in part_chunks:
                    chunk.start_char += current_start
                    chunk.end_char += current_start
                
                all_chunks.extend(part_chunks)
                current_start += len(part)
            
            return all_chunks
        
        try:
            # Prepara il prompt
            prompt = self.prompt_text.replace("{{text}}", text)
            
            # Chiama il LLM
            response = self._call_llm(prompt)
            
            # Analizza la risposta
            chunks_data = self._parse_llm_response(response)
            
            # Se non abbiamo ottenuto chunk validi, utilizza il fallback
            if not chunks_data and self.fallback_enabled:
                logger.warning("Nessun chunk semantico valido, utilizzando fallback")
                return self._fallback_chunking(text, metadata)
            
            # Crea i chunk
            chunks = []
            current_start = 0
            
            for chunk_data in chunks_data:
                chunk_text = chunk_data.get("text", "")
                
                # Salta i chunk vuoti
                if not chunk_text:
                    continue
                
                # Trova la posizione del chunk nel testo originale
                chunk_start = text.find(chunk_text, current_start)
                
                # Se non troviamo il chunk, utilizziamo la posizione corrente
                if chunk_start == -1:
                    chunk_start = current_start
                
                chunk_end = chunk_start + len(chunk_text)
                
                # Crea il chunk
                chunk = TextChunk(
                    text=chunk_text,
                    start_char=chunk_start,
                    end_char=chunk_end,
                    title=chunk_data.get("title"),
                    key_concepts=chunk_data.get("key_concepts", [])
                )
                
                # Aggiungi i metadati
                if metadata:
                    chunk.metadata.update(metadata.copy())
                
                # Aggiungi i metadati semantici
                chunk.metadata["title"] = chunk_data.get("title", "")
                chunk.metadata["key_concepts"] = chunk_data.get("key_concepts", [])
                
                # Aggiungi il chunk alla lista
                chunks.append(chunk)
                
                # Aggiorna il punto di inizio per il prossimo chunk
                current_start = chunk_end
            
            # Se non abbiamo ottenuto chunk validi, utilizza il fallback
            if not chunks and self.fallback_enabled:
                logger.warning("Nessun chunk semantico valido, utilizzando fallback")
                return self._fallback_chunking(text, metadata)
            
            logger.info(f"Creati {len(chunks)} chunk semantici da un testo di {len(text)} caratteri")
            return chunks
        
        except Exception as e:
            logger.error(f"Errore nel chunking semantico: {e}")
            
            # Utilizza il fallback
            if self.fallback_enabled:
                logger.warning("Errore nel chunking semantico, utilizzando fallback")
                return self._fallback_chunking(text, metadata)
            
            # Se il fallback non è abilitato, restituisci un chunk con tutto il testo
            return [TextChunk(
                text=text,
                start_char=0,
                end_char=len(text),
                metadata=metadata.copy() if metadata else {}
            )]
    
    def _fallback_chunking(
        self, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Utilizza una strategia di fallback per il chunking.
        
        Args:
            text: Testo da dividere in chunk
            metadata: Metadati da associare ai chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        return chunk_text(
            text,
            strategy=self.fallback_strategy,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            min_chunk_size=self.min_chunk_size,
            max_chunk_size=self.max_chunk_size,
            metadata=metadata
        )
    
    def _split_text_into_parts(self, text: str, max_part_size: int) -> List[str]:
        """
        Divide il testo in parti più piccole.
        
        Args:
            text: Testo da dividere
            max_part_size: Dimensione massima di ogni parte
            
        Returns:
            List[str]: Lista di parti
        """
        parts = []
        current_start = 0
        
        while current_start < len(text):
            # Calcola la fine della parte
            current_end = min(current_start + max_part_size, len(text))
            
            # Se non siamo alla fine, cerca un punto di interruzione naturale
            if current_end < len(text):
                # Cerca un paragrafo
                paragraph_end = text.rfind("\n\n", current_start, current_end)
                if paragraph_end != -1 and paragraph_end > current_start + max_part_size // 2:
                    current_end = paragraph_end + 2
                else:
                    # Cerca una frase
                    sentence_end = max(
                        text.rfind(". ", current_start, current_end),
                        text.rfind(".\n", current_start, current_end),
                        text.rfind("! ", current_start, current_end),
                        text.rfind("?\n", current_start, current_end)
                    )
                    
                    if sentence_end != -1 and sentence_end > current_start + max_part_size // 2:
                        current_end = sentence_end + 2
            
            # Aggiungi la parte
            parts.append(text[current_start:current_end])
            
            # Aggiorna il punto di inizio
            current_start = current_end
        
        return parts


class HybridChunker:
    """
    Chunker ibrido che combina approcci strutturali e semantici.
    """
    
    def __init__(
        self, 
        semantic_chunker: Optional[SemanticChunker] = None,
        structural_strategy: str = "recursive",
        chunk_size: int = 800,
        chunk_overlap: int = 200,
        min_chunk_size: int = 100,
        max_chunk_size: int = 1500,
        semantic_threshold: int = 2000,
        semantic_enabled: bool = True
    ):
        """
        Inizializza il chunker ibrido.
        
        Args:
            semantic_chunker: Chunker semantico
            structural_strategy: Strategia strutturale ('simple', 'sentence', 'paragraph', 'recursive')
            chunk_size: Dimensione target dei chunk
            chunk_overlap: Sovrapposizione tra chunk consecutivi
            min_chunk_size: Dimensione minima dei chunk
            max_chunk_size: Dimensione massima dei chunk
            semantic_threshold: Soglia per il chunking semantico (in caratteri)
            semantic_enabled: Se True, utilizza il chunking semantico
        """
        self.semantic_chunker = semantic_chunker or SemanticChunker(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            min_chunk_size=min_chunk_size,
            max_chunk_size=max_chunk_size,
            fallback_strategy=structural_strategy,
            fallback_enabled=True
        )
        
        self.structural_strategy = structural_strategy
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        
        self.semantic_threshold = semantic_threshold
        self.semantic_enabled = semantic_enabled
        
        logger.info(f"HybridChunker inizializzato: structural_strategy={structural_strategy}, semantic_enabled={semantic_enabled}")
    
    def create_chunks(
        self, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Crea chunk ibridi da un testo.
        
        Args:
            text: Testo da dividere in chunk
            metadata: Metadati da associare ai chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        if not text:
            logger.warning("Testo vuoto, nessun chunk creato")
            return []
        
        # Dividi il testo in sezioni strutturali
        structural_chunks = self._create_structural_chunks(text, metadata)
        
        # Se il chunking semantico non è abilitato o il testo è troppo corto,
        # restituisci i chunk strutturali
        if not self.semantic_enabled or len(text) < self.semantic_threshold:
            return structural_chunks
        
        # Applica il chunking semantico a ciascun chunk strutturale
        all_chunks = []
        
        for chunk in structural_chunks:
            # Se il chunk è abbastanza grande, applica il chunking semantico
            if len(chunk.text) > self.semantic_threshold:
                semantic_chunks = self.semantic_chunker.create_chunks(chunk.text, chunk.metadata)
                
                # Aggiorna gli indici di inizio e fine
                for semantic_chunk in semantic_chunks:
                    semantic_chunk.start_char += chunk.start_char
                    semantic_chunk.end_char += chunk.start_char
                
                all_chunks.extend(semantic_chunks)
            else:
                # Altrimenti, utilizza il chunk strutturale
                all_chunks.append(chunk)
        
        logger.info(f"Creati {len(all_chunks)} chunk ibridi da un testo di {len(text)} caratteri")
        return all_chunks
    
    def _create_structural_chunks(
        self, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[TextChunk]:
        """
        Crea chunk strutturali da un testo.
        
        Args:
            text: Testo da dividere in chunk
            metadata: Metadati da associare ai chunk
            
        Returns:
            List[TextChunk]: Lista di chunk
        """
        return chunk_text(
            text,
            strategy=self.structural_strategy,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            min_chunk_size=self.min_chunk_size,
            max_chunk_size=self.max_chunk_size,
            metadata=metadata
        )


import re  # Importazione aggiunta per il modulo re utilizzato in _parse_llm_response

def create_semantic_chunks(
    text: str,
    model: str = "llama3:8b",
    host: str = "http://localhost",
    port: int = 11434,
    timeout: int = 60,
    prompt_template: str = "chunk_semantic.txt",
    templates_dir: str = "templates",
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    min_chunk_size: int = 100,
    max_chunk_size: int = 1500,
    fallback_strategy: str = "recursive",
    fallback_enabled: bool = True,
    metadata: Optional[Dict[str, Any]] = None
) -> List[TextChunk]:
    """
    Crea chunk semantici da un testo.
    
    Args:
        text: Testo da dividere in chunk
        model: Modello LLM da utilizzare
        host: Host del server Ollama
        port: Porta del server Ollama
        timeout: Timeout per le richieste
        prompt_template: Template per il prompt
        templates_dir: Directory dei template
        chunk_size: Dimensione target dei chunk
        chunk_overlap: Sovrapposizione tra chunk consecutivi
        min_chunk_size: Dimensione minima dei chunk
        max_chunk_size: Dimensione massima dei chunk
        fallback_strategy: Strategia di fallback ('simple', 'sentence', 'paragraph', 'recursive')
        fallback_enabled: Se True, utilizza la strategia di fallback in caso di errore
        metadata: Metadati da associare ai chunk
        
    Returns:
        List[TextChunk]: Lista di chunk
    """
    chunker = SemanticChunker(
        model=model,
        host=host,
        port=port,
        timeout=timeout,
        prompt_template=prompt_template,
        templates_dir=templates_dir,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        min_chunk_size=min_chunk_size,
        max_chunk_size=max_chunk_size,
        fallback_strategy=fallback_strategy,
        fallback_enabled=fallback_enabled
    )
    
    return chunker.create_chunks(text, metadata)


def create_hybrid_chunks(
    text: str,
    semantic_chunker: Optional[SemanticChunker] = None,
    structural_strategy: str = "recursive",
    chunk_size: int = 800,
    chunk_overlap: int = 200,
    min_chunk_size: int = 100,
    max_chunk_size: int = 1500,
    semantic_threshold: int = 2000,
    semantic_enabled: bool = True,
    metadata: Optional[Dict[str, Any]] = None
) -> List[TextChunk]:
    """
    Crea chunk ibridi da un testo.
    
    Args:
        text: Testo da dividere in chunk
        semantic_chunker: Chunker semantico
        structural_strategy: Strategia strutturale ('simple', 'sentence', 'paragraph', 'recursive')
        chunk_size: Dimensione target dei chunk
        chunk_overlap: Sovrapposizione tra chunk consecutivi
        min_chunk_size: Dimensione minima dei chunk
        max_chunk_size: Dimensione massima dei chunk
        semantic_threshold: Soglia per il chunking semantico (in caratteri)
        semantic_enabled: Se True, utilizza il chunking semantico
        metadata: Metadati da associare ai chunk
        
    Returns:
        List[TextChunk]: Lista di chunk
    """
    chunker = HybridChunker(
        semantic_chunker=semantic_chunker,
        structural_strategy=structural_strategy,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        min_chunk_size=min_chunk_size,
        max_chunk_size=max_chunk_size,
        semantic_threshold=semantic_threshold,
        semantic_enabled=semantic_enabled
    )
    
    return chunker.create_chunks(text, metadata)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Testo di esempio
    text = """
    # Introduzione
    
    Questo è un testo di esempio per il chunking semantico e ibrido. Il chunking è un processo importante per la preparazione dei dati per i modelli di linguaggio.
    
    ## Motivazione
    
    Il chunking è necessario perché i modelli di linguaggio hanno una finestra di contesto limitata. Dividendo il testo in chunk più piccoli, possiamo elaborare documenti più lunghi.
    
    ## Approcci
    
    Esistono diversi approcci al chunking:
    
    1. Chunking semplice: divide il testo in chunk di dimensione fissa.
    2. Chunking con sovrapposizione: divide il testo in chunk di dimensione fissa, ma con sovrapposizione tra chunk consecutivi.
    3. Chunking semantico: divide il testo in base al significato, cercando di mantenere insieme le informazioni correlate.
    4. Chunking ibrido: combina approcci strutturali e semantici.
    
    # Implementazione
    
    In questo modulo, implementiamo diverse strategie di chunking:
    
    - SemanticChunker: utilizza un LLM per identificare confini semantici naturali
    - HybridChunker: combina approcci strutturali e semantici
    
    ## Configurazione
    
    Ogni chunker può essere configurato con i seguenti parametri:
    
    - chunk_size: dimensione target dei chunk
    - chunk_overlap: sovrapposizione tra chunk consecutivi
    - min_chunk_size: dimensione minima dei chunk
    - max_chunk_size: dimensione massima dei chunk
    
    # Conclusioni
    
    Il chunking semantico e ibrido può migliorare significativamente la qualità dei risultati in un sistema RAG (Retrieval-Augmented Generation).
    """
    
    # Crea chunk semantici
    print("\nChunk semantici:")
    semantic_chunks = create_semantic_chunks(text)
    
    for i, chunk in enumerate(semantic_chunks):
        print(f"  Chunk {i+1}: {len(chunk.text)} caratteri")
        print(f"    Titolo: {chunk.title}")
        print(f"    Concetti chiave: {', '.join(chunk.key_concepts)}")
        print(f"    Inizio: {chunk.text[:50]}...")
        print(f"    Fine: ...{chunk.text[-50:]}")
    
    # Crea chunk ibridi
    print("\nChunk ibridi:")
    hybrid_chunks = create_hybrid_chunks(text)
    
    for i, chunk in enumerate(hybrid_chunks):
        print(f"  Chunk {i+1}: {len(chunk.text)} caratteri")
        if chunk.title:
            print(f"    Titolo: {chunk.title}")
        if chunk.key_concepts:
            print(f"    Concetti chiave: {', '.join(chunk.key_concepts)}")
        print(f"    Inizio: {chunk.text[:50]}...")
        print(f"    Fine: ...{chunk.text[-50:]}")
