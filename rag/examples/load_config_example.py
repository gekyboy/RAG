#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Esempio di utilizzo del nuovo sistema di configurazione globale.
Dimostra come caricare una configurazione e utilizzare i percorsi.
"""

import os
import sys
import logging

# Aggiungi la directory del progetto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importa la configurazione globale
from rag.global_config import get_global_config
from rag.core.config import load_config

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_configuration(profile="high"):
    """
    Carica una configurazione specifica.
    
    Args:
        profile: Nome del profilo di configurazione
        
    Returns:
        AppConfig: Configurazione caricata
    """
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    # Ottieni il percorso della configurazione
    try:
        config_path = global_config.get_config_path(profile)
        logger.info(f"Caricamento configurazione: {profile} da {config_path}")
        
        # Carica la configurazione
        config = load_config(config_path)
        
        logger.info(f"Configurazione caricata: {profile}")
        logger.info(f"Profilo: {config.profile}")
        logger.info(f"Modello embedding: {config.embedding.model}")
        logger.info(f"Vector store: {config.vectorstore.type}")
        
        return config
    
    except ValueError as e:
        logger.error(f"Errore nel caricamento della configurazione: {e}")
        return None

def print_paths():
    """
    Stampa i percorsi definiti nella configurazione globale.
    """
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    logger.info("Percorsi definiti nella configurazione globale:")
    logger.info(f"Base dir: {global_config.base_dir}")
    logger.info(f"Data dir: {global_config.data_dir}")
    logger.info(f"PDF dir: {global_config.pdf_dir}")
    logger.info(f"Templates dir: {global_config.templates_dir}")
    logger.info(f"Configs dir: {global_config.configs_dir}")
    logger.info(f"Output dir: {global_config.output_dir}")
    logger.info(f"Logs dir: {global_config.logs_dir}")
    logger.info(f"Corpus JSONL: {global_config.corpus_jsonl}")
    logger.info(f"Embeddings cache: {global_config.embeddings_cache}")
    logger.info(f"Indices dir: {global_config.indices_dir}")

def print_templates():
    """
    Stampa i template definiti nella configurazione globale.
    """
    # Ottieni la configurazione globale
    global_config = get_global_config()
    
    logger.info("Template definiti nella configurazione globale:")
    for template_name, template_file in global_config.template_mapping.items():
        template_path = os.path.join(global_config.templates_dir, template_file)
        if os.path.exists(template_path):
            logger.info(f"✓ {template_name}: {template_path}")
        else:
            logger.warning(f"✗ {template_name}: {template_path} (non esiste)")

def main():
    """
    Funzione principale.
    """
    logger.info("Esempio di utilizzo del nuovo sistema di configurazione globale")
    
    # Stampa i percorsi
    print_paths()
    
    # Stampa i template
    print_templates()
    
    # Carica le configurazioni
    for profile in ["high", "medium", "small", "high_gemma"]:
        config = load_configuration(profile)
        if config:
            logger.info(f"Configurazione {profile} caricata correttamente")
            logger.info("-" * 50)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())



