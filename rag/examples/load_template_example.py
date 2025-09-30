#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Esempio di utilizzo del nuovo sistema di configurazione globale.
Dimostra come caricare un template e utilizzarlo.
"""

import os
import sys
import logging
import json

# Aggiungi la directory del progetto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importa la configurazione globale
from rag.global_config import get_global_config

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_template(template_name):
    """
    Carica un template specifico.
    
    Args:
        template_name: Nome del template
        
    Returns:
        str: Contenuto del template
    """
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    # Ottieni il percorso del template
    try:
        template_path = global_config.get_template_path(template_name)
        logger.info(f"Caricamento template: {template_name} da {template_path}")
        
        # Carica il template
        with open(template_path, "r", encoding="utf-8") as f:
            template = f.read()
        
        logger.info(f"Template caricato: {template_name} ({len(template)} caratteri)")
        return template
    
    except (ValueError, FileNotFoundError) as e:
        logger.error(f"Errore nel caricamento del template: {e}")
        return None

def format_template(template, **kwargs):
    """
    Formatta un template con i valori forniti.
    
    Args:
        template: Template da formattare
        **kwargs: Valori da sostituire nel template
        
    Returns:
        str: Template formattato
    """
    try:
        return template.format(**kwargs)
    except KeyError as e:
        logger.error(f"Errore nella formattazione del template: chiave mancante {e}")
        return None

def main():
    """
    Funzione principale.
    """
    logger.info("Esempio di utilizzo dei template")
    
    # Carica il template per il chunking semantico
    chunk_template = load_template("chunk_semantic")
    if chunk_template:
        logger.info("Template per chunking semantico caricato correttamente")
        logger.info("-" * 50)
    
    # Carica il template per NER
    ner_template = load_template("ner_extraction")
    if ner_template:
        logger.info("Template per NER caricato correttamente")
        logger.info("-" * 50)
    
    # Carica il template per prompt di qualità
    prompt_template = load_template("prompt_quality")
    if prompt_template:
        logger.info("Template per prompt di qualità caricato correttamente")
        
        # Esempio di formattazione del template
        formatted = prompt_template.replace("${query}", "Qual è lo scopo del controllo visivo delle saldature?")
        formatted = formatted.replace("${contexts}", "Contesto 1: Il controllo visivo delle saldature è regolato dalla norma UNI EN ISO 17637.\nContesto 2: Lo scopo è verificare la conformità delle saldature ai requisiti specificati.")
        
        logger.info("Esempio di prompt formattato:")
        logger.info("-" * 50)
        logger.info(formatted[:500] + "..." if len(formatted) > 500 else formatted)
        logger.info("-" * 50)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())



