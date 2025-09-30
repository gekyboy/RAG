#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la gestione dei prompt per la generazione di risposte.
Implementa template di prompt ottimizzati per diversi modelli e casi d'uso.
"""

import os
import re
import logging
from string import Template
from typing import List, Dict, Any, Optional, Union, Tuple

from rag.core.logger import get_component_logger
from rag.retrieval.hybrid_search import SearchResult
from rag.retrieval.citation import CitationManager

logger = get_component_logger("generation.prompt")

class PromptTemplate:
    """
    Template di prompt per la generazione di risposte.
    """
    
    def __init__(
        self, 
        template: str,
        context_prefix: str = "CONTESTI:",
        context_separator: str = "\n\n",
        max_contexts: int = 5,
        max_context_length: int = 1500,
        include_metadata: bool = True
    ):
        """
        Inizializza il template di prompt.
        
        Args:
            template: Template del prompt
            context_prefix: Prefisso per i contesti
            context_separator: Separatore tra i contesti
            max_contexts: Numero massimo di contesti da includere
            max_context_length: Lunghezza massima di ogni contesto
            include_metadata: Se True, include i metadati nei contesti
        """
        self.template = template
        self.context_prefix = context_prefix
        self.context_separator = context_separator
        self.max_contexts = max_contexts
        self.max_context_length = max_context_length
        self.include_metadata = include_metadata
        
        logger.info(f"PromptTemplate inizializzato: max_contexts={max_contexts}, max_context_length={max_context_length}")
    
    def format(
        self, 
        query: str, 
        contexts: List[Dict[str, Any]],
        additional_vars: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Formatta il prompt con la query e i contesti.
        
        Args:
            query: Query di ricerca
            contexts: Lista di contesti
            additional_vars: Variabili aggiuntive per il template
            
        Returns:
            str: Prompt formattato
        """
        # Formatta i contesti
        formatted_contexts = self._format_contexts(contexts)
        
        # Prepara le variabili per il template
        vars_dict = {
            "query": query,
            "question": query,  # Alias per compatibilità
            "contexts": formatted_contexts
        }
        
        # Aggiungi le variabili aggiuntive
        if additional_vars:
            vars_dict.update(additional_vars)
        
        # Formatta il template
        try:
            template = Template(self.template)
            prompt = template.safe_substitute(vars_dict)
        except Exception as e:
            logger.error(f"Errore nella formattazione del template: {e}")
            # Fallback a un template semplice
            prompt = f"Query: {query}\n\n{self.context_prefix}\n{formatted_contexts}"
        
        return prompt
    
    def _format_contexts(self, contexts: List[Dict[str, Any]]) -> str:
        """
        Formatta i contesti per il prompt.
        
        Args:
            contexts: Lista di contesti
            
        Returns:
            str: Contesti formattati
        """
        # Limita il numero di contesti
        limited_contexts = contexts[:min(len(contexts), self.max_contexts)]
        
        # Formatta ogni contesto
        formatted_contexts = []
        
        for i, context in enumerate(limited_contexts):
            # Estrai il testo e i metadati
            text = context.get("text", "")
            metadata = context.get("metadata", {})
            
            # Limita la lunghezza del testo
            if len(text) > self.max_context_length:
                text = text[:self.max_context_length] + "..."
            
            # Formatta il contesto
            if self.include_metadata:
                # Estrai i metadati rilevanti
                source = metadata.get("source", "")
                if source:
                    source = os.path.basename(source)
                
                page = metadata.get("page", "")
                doc_code = metadata.get("doc_code", "")
                
                # Formatta il contesto con i metadati
                formatted_context = f"[{i+1}] "
                
                if doc_code:
                    formatted_context += f"{doc_code}"
                elif source:
                    formatted_context += f"{source}"
                
                if page:
                    formatted_context += f" (p. {page})"
                
                formatted_context += f":\n{text}"
            else:
                # Formatta il contesto senza metadati
                formatted_context = f"[{i+1}] {text}"
            
            formatted_contexts.append(formatted_context)
        
        # Unisci i contesti
        return self.context_separator.join(formatted_contexts)


class PromptManager:
    """
    Gestore di prompt per la generazione di risposte.
    """
    
    def __init__(
        self, 
        templates_dir: str = "templates",
        default_template: str = "prompt_default.txt",
        citation_manager: Optional[CitationManager] = None
    ):
        """
        Inizializza il gestore di prompt.
        
        Args:
            templates_dir: Directory dei template
            default_template: Nome del template predefinito
            citation_manager: Gestore di citazioni
        """
        self.templates_dir = templates_dir
        self.default_template = default_template
        self.citation_manager = citation_manager or CitationManager()
        
        # Cache dei template
        self.template_cache = {}
        
        logger.info(f"PromptManager inizializzato: templates_dir={templates_dir}, default_template={default_template}")
    
    def get_prompt(
        self, 
        query: str, 
        results: List[SearchResult],
        template_name: Optional[str] = None,
        additional_vars: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Ottiene un prompt per la generazione di risposte.
        
        Args:
            query: Query di ricerca
            results: Lista di risultati di ricerca
            template_name: Nome del template da utilizzare
            additional_vars: Variabili aggiuntive per il template
            
        Returns:
            str: Prompt formattato
        """
        # Carica il template
        template = self._load_template(template_name or self.default_template)
        
        # Converti i risultati in contesti
        contexts = []
        
        for result in results:
            context = {
                "text": result.text,
                "metadata": result.metadata,
                "score": result.score
            }
            contexts.append(context)
        
        # Formatta il prompt
        prompt = template.format(query, contexts, additional_vars)
        
        return prompt
    
    def _load_template(self, template_name: str) -> PromptTemplate:
        """
        Carica un template di prompt.
        
        Args:
            template_name: Nome del template
            
        Returns:
            PromptTemplate: Template di prompt
        """
        # Controlla se il template è già in cache
        if template_name in self.template_cache:
            return self.template_cache[template_name]
        
        # Carica il template dal file
        template_path = os.path.join(self.templates_dir, template_name)
        
        try:
            with open(template_path, "r", encoding="utf-8") as f:
                template_text = f.read()
            
            # Crea il template
            template = PromptTemplate(template_text)
            
            # Aggiungi il template alla cache
            self.template_cache[template_name] = template
            
            return template
        
        except Exception as e:
            logger.error(f"Errore nel caricamento del template {template_name}: {e}")
            
            # Fallback a un template predefinito
            fallback_template = """
            <|system|>
            Sei un assistente esperto in documentazione tecnica industriale di OVV. Rispondi alle domande in italiano in modo chiaro e preciso, basandoti esclusivamente sui contesti forniti.

            CONTESTI:
            ${contexts}

            Quando rispondi:
            1. Usa solo le informazioni presenti nei contesti
            2. Se i contesti non contengono informazioni sufficienti, ammettilo onestamente
            3. Cita norme tecniche specifiche quando rilevanti
            4. Menziona valori numerici precisi quando disponibili
            5. Non inventare o inferire informazioni non presenti nei contesti
            </s>

            <|user|>
            ${query}
            </s>

            <|assistant|>
            """
            
            template = PromptTemplate(fallback_template)
            self.template_cache[template_name] = template
            
            return template


def load_prompt_template(template_path: str) -> str:
    """
    Carica un template di prompt da un file.
    
    Args:
        template_path: Percorso del file del template
        
    Returns:
        str: Template di prompt
    """
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Errore nel caricamento del template {template_path}: {e}")
        return ""


def format_prompt(
    template: str, 
    variables: Dict[str, Any]
) -> str:
    """
    Formatta un template di prompt con le variabili specificate.
    
    Args:
        template: Template di prompt
        variables: Dizionario di variabili
        
    Returns:
        str: Prompt formattato
    """
    try:
        template_obj = Template(template)
        return template_obj.safe_substitute(variables)
    except Exception as e:
        logger.error(f"Errore nella formattazione del template: {e}")
        return template


def create_prompt_manager(
    templates_dir: str = "templates",
    default_template: str = "prompt_default.txt"
) -> PromptManager:
    """
    Crea un gestore di prompt.
    
    Args:
        templates_dir: Directory dei template
        default_template: Nome del template predefinito
        
    Returns:
        PromptManager: Gestore di prompt
    """
    return PromptManager(
        templates_dir=templates_dir,
        default_template=default_template
    )


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea alcuni risultati di esempio
    results = [
        SearchResult(
            id="1",
            text="Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx.",
            metadata={"source": "IL-08_21", "page": 1, "doc_code": "IL-08_21"},
            score=0.9,
            source="dense",
            dense_score=0.9,
            sparse_score=0.0
        ),
        SearchResult(
            id="2",
            text="La temperatura ambiente deve essere compresa tra 10°C e 40°C per il controllo con liquidi penetranti.",
            metadata={"source": "IL-08_22", "page": 1, "doc_code": "IL-08_22"},
            score=0.8,
            source="dense",
            dense_score=0.8,
            sparse_score=0.0
        )
    ]
    
    # Crea un template di prompt
    template = PromptTemplate(
        template="""
        <|system|>
        Sei un assistente esperto in documentazione tecnica industriale. Rispondi alle domande in italiano in modo chiaro e preciso, basandoti esclusivamente sui contesti forniti.

        CONTESTI:
        ${contexts}

        Quando rispondi:
        1. Usa solo le informazioni presenti nei contesti
        2. Se i contesti non contengono informazioni sufficienti, ammettilo onestamente
        3. Cita norme tecniche specifiche quando rilevanti
        4. Menziona valori numerici precisi quando disponibili
        </s>

        <|user|>
        ${query}
        </s>

        <|assistant|>
        """
    )
    
    # Formatta il prompt
    prompt = template.format(
        query="Qual è il limite di luminosità per il controllo visivo?",
        contexts=[
            {
                "text": result.text,
                "metadata": result.metadata,
                "score": result.score
            }
            for result in results
        ]
    )
    
    print("Prompt formattato:")
    print(prompt)
    
    # Crea un gestore di prompt
    manager = create_prompt_manager()
    
    # Ottieni un prompt
    prompt = manager.get_prompt(
        query="Qual è il limite di luminosità per il controllo visivo?",
        results=results
    )
    
    print("\nPrompt dal gestore:")
    print(prompt)
