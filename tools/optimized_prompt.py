#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sistema di generazione di prompt ottimizzati per RAG in italiano.
Crea prompt strutturati che guidano il modello a concentrarsi sui documenti recuperati.
"""

import os
import re
import json
import logging
import argparse
from typing import List, Dict, Any, Optional

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("optimized_prompt.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class PromptGenerator:
    """
    Generatore di prompt ottimizzati per RAG in italiano.
    """
    
    def __init__(self, model: str = "llama3:8b"):
        """
        Inizializza il generatore di prompt.
        
        Args:
            model (str): Nome del modello per cui ottimizzare i prompt
        """
        self.model = model
        
        # Carica i template di prompt
        self.templates = self._load_templates()
    
    def _load_templates(self) -> Dict[str, str]:
        """
        Carica i template di prompt predefiniti.
        
        Returns:
            Dict[str, str]: Dizionario di template
        """
        return {
            "base": """
Rispondi alla seguente domanda in italiano, utilizzando SOLO le informazioni fornite nei contesti.
Se le informazioni nei contesti non sono sufficienti, rispondi "Non ho abbastanza informazioni per rispondere a questa domanda".
Non inventare informazioni che non sono presenti nei contesti.

Domanda: {question}

Contesti:
{contexts}

Risposta:
""",
            "detailed": """
Sei un assistente esperto in documentazione tecnica industriale. Il tuo compito è rispondere a domande specifiche utilizzando ESCLUSIVAMENTE le informazioni fornite nei contesti.

Domanda: {question}

Contesti:
{contexts}

Segui queste istruzioni con attenzione:
1. Basa la tua risposta SOLO sulle informazioni presenti nei contesti forniti
2. Cita specificamente i documenti di origine (es. "Secondo IL-08_21...")
3. Includi tutti i dettagli tecnici rilevanti (norme, valori numerici, codici)
4. Se i contesti contengono informazioni contraddittorie, segnalalo
5. Se i contesti non contengono informazioni sufficienti, rispondi "Non ho abbastanza informazioni per rispondere a questa domanda"
6. NON inventare o dedurre informazioni che non sono esplicitamente presenti nei contesti

Risposta:
""",
            "validation": """
Sei un assistente esperto in documentazione tecnica industriale. Il tuo compito è rispondere a domande specifiche utilizzando ESCLUSIVAMENTE le informazioni fornite nei contesti.

Domanda: {question}

Contesti:
{contexts}

La tua risposta DEVE includere i seguenti termini specifici: {must_include}

Segui queste istruzioni con attenzione:
1. Basa la tua risposta SOLO sulle informazioni presenti nei contesti forniti
2. Includi ESPLICITAMENTE tutti i termini richiesti: {must_include}
3. Cita specificamente i documenti di origine (es. "Secondo IL-08_21...")
4. Se i contesti non contengono informazioni sufficienti sui termini richiesti, segnalalo
5. NON inventare o dedurre informazioni che non sono esplicitamente presenti nei contesti

Risposta:
"""
        }
    
    def format_contexts(self, contexts: List[Dict[str, Any]], max_contexts: int = 5) -> str:
        """
        Formatta i contesti per il prompt.
        
        Args:
            contexts (List[Dict]): Lista di contesti con campi 'text' e 'metadata'
            max_contexts (int): Numero massimo di contesti da includere
            
        Returns:
            str: Contesti formattati
        """
        formatted_contexts = []
        
        for i, context in enumerate(contexts[:max_contexts]):
            text = context.get('text', '')
            metadata = context.get('metadata', {})
            
            # Estrai informazioni dai metadati
            source = metadata.get('source', '')
            if source:
                source = os.path.basename(source)
            
            page = metadata.get('page', '')
            doc_id = metadata.get('doc_id', '')
            
            # Formatta il contesto
            header = f"[Contesto {i+1}"
            if source:
                header += f" - {source}"
            if page:
                header += f", pagina {page}"
            if doc_id:
                header += f", ID: {doc_id}"
            header += "]"
            
            formatted_context = f"{header}\n{text}\n"
            formatted_contexts.append(formatted_context)
        
        return "\n".join(formatted_contexts)
    
    def generate_prompt(self, 
                        question: str, 
                        contexts: List[Dict[str, Any]], 
                        template_name: str = "detailed",
                        must_include: List[str] = None) -> str:
        """
        Genera un prompt ottimizzato.
        
        Args:
            question (str): Domanda dell'utente
            contexts (List[Dict]): Lista di contesti con campi 'text' e 'metadata'
            template_name (str): Nome del template da utilizzare
            must_include (List[str]): Lista di termini che devono essere inclusi nella risposta
            
        Returns:
            str: Prompt ottimizzato
        """
        # Ottieni il template
        template = self.templates.get(template_name, self.templates["base"])
        
        # Formatta i contesti
        formatted_contexts = self.format_contexts(contexts)
        
        # Genera il prompt
        prompt = template.format(
            question=question,
            contexts=formatted_contexts,
            must_include=", ".join(must_include) if must_include else ""
        )
        
        return prompt
    
    def add_template(self, name: str, template: str):
        """
        Aggiunge un nuovo template di prompt.
        
        Args:
            name (str): Nome del template
            template (str): Template di prompt
        """
        self.templates[name] = template
        logger.info(f"Template '{name}' aggiunto")
    
    def get_template_names(self) -> List[str]:
        """
        Restituisce i nomi dei template disponibili.
        
        Returns:
            List[str]: Lista di nomi dei template
        """
        return list(self.templates.keys())
    
    def optimize_for_model(self, prompt: str) -> str:
        """
        Ottimizza il prompt per il modello specifico.
        
        Args:
            prompt (str): Prompt da ottimizzare
            
        Returns:
            str: Prompt ottimizzato
        """
        # Ottimizzazioni specifiche per diversi modelli
        if self.model == "llama3:8b":
            # Ottimizzazioni per llama3:8b
            # Aggiungi un prefisso che aiuta il modello a concentrarsi
            prompt = f"<|system|>\nSei un assistente esperto in documentazione tecnica industriale. Rispondi in italiano utilizzando SOLO le informazioni fornite nei contesti.\n</s>\n\n<|user|>\n{prompt}</s>\n\n<|assistant|>"
        
        elif "llama" in self.model.lower():
            # Ottimizzazioni generiche per modelli llama
            prompt = f"<s>[INST] {prompt} [/INST]"
        
        elif "phi" in self.model.lower():
            # Ottimizzazioni per modelli phi
            prompt = f"<|user|>\n{prompt}\n<|assistant|>"
        
        return prompt

def main():
    parser = argparse.ArgumentParser(description='Generatore di prompt ottimizzati per RAG')
    parser.add_argument('--question', '-q', required=True, help='Domanda dell\'utente')
    parser.add_argument('--contexts', '-c', required=True, help='File JSON contenente i contesti')
    parser.add_argument('--model', '-m', default='llama3:8b', help='Nome del modello')
    parser.add_argument('--template', '-t', default='detailed', help='Nome del template (base, detailed, validation)')
    parser.add_argument('--must-include', '-i', nargs='+', help='Termini che devono essere inclusi nella risposta')
    parser.add_argument('--output', '-o', help='File di output per il prompt')
    
    args = parser.parse_args()
    
    # Carica i contesti
    try:
        with open(args.contexts, 'r', encoding='utf-8') as f:
            contexts = json.load(f)
    except Exception as e:
        logger.error(f"Errore nel caricamento dei contesti: {e}")
        return
    
    # Crea il generatore di prompt
    generator = PromptGenerator(model=args.model)
    
    # Genera il prompt
    prompt = generator.generate_prompt(
        question=args.question,
        contexts=contexts,
        template_name=args.template,
        must_include=args.must_include
    )
    
    # Ottimizza il prompt per il modello
    optimized_prompt = generator.optimize_for_model(prompt)
    
    # Stampa il prompt
    print("\nPrompt ottimizzato:\n")
    print(optimized_prompt)
    
    # Salva il prompt se richiesto
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(optimized_prompt)
            logger.info(f"Prompt salvato in {args.output}")
        except Exception as e:
            logger.error(f"Errore nel salvataggio del prompt: {e}")

if __name__ == "__main__":
    main()
