#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Script per testare la configurazione globale e verificare i riferimenti.
"""

import os
import sys
import logging
from typing import Dict, List, Any

# Aggiungi la directory del progetto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Importa la configurazione globale
from rag.global_config import get_global_config, GLOBAL_CONFIG
from rag.core.config import load_config

# Configura il logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_global_config():
    """
    Testa la configurazione globale.
    """
    logger.info("Test della configurazione globale...")
    
    # Ottieni la configurazione globale
    config = get_global_config()
    
    # Valida la configurazione
    if not config.validate():
        logger.error("La configurazione globale non è valida!")
        return False
    
    logger.info("Configurazione globale valida.")
    
    # Verifica i percorsi
    logger.info(f"Base dir: {config.base_dir}")
    logger.info(f"Data dir: {config.data_dir}")
    logger.info(f"PDF dir: {config.pdf_dir}")
    logger.info(f"Templates dir: {config.templates_dir}")
    logger.info(f"Configs dir: {config.configs_dir}")
    
    # Verifica che le directory esistano
    for dir_name, dir_path in [
        ("Base", config.base_dir),
        ("Data", config.data_dir),
        ("PDF", config.pdf_dir),
        ("Templates", config.templates_dir),
        ("Configs", config.configs_dir)
    ]:
        if os.path.exists(dir_path):
            logger.info(f"✓ {dir_name} directory esiste: {dir_path}")
        else:
            logger.error(f"✗ {dir_name} directory non esiste: {dir_path}")
            return False
    
    return True

def test_template_references():
    """
    Testa i riferimenti ai template.
    """
    logger.info("Test dei riferimenti ai template...")
    
    # Ottieni la configurazione globale
    config = get_global_config()
    
    # Verifica che tutti i template esistano
    all_valid = True
    for template_name, template_path in config.template_mapping.items():
        if os.path.exists(template_path):
            logger.info(f"✓ Template {template_name} esiste: {template_path}")
        else:
            logger.error(f"✗ Template {template_name} non esiste: {template_path}")
            all_valid = False
    
    return all_valid

def test_config_references():
    """
    Testa i riferimenti alle configurazioni.
    """
    logger.info("Test dei riferimenti alle configurazioni...")
    
    # Ottieni la configurazione globale
    config = get_global_config()
    
    # Verifica che tutte le configurazioni esistano
    all_valid = True
    for config_name, config_path in config.config_mapping.items():
        if os.path.exists(config_path):
            logger.info(f"✓ Configurazione {config_name} esiste: {config_path}")
            
            # Prova a caricare la configurazione
            try:
                app_config = load_config(config_path)
                logger.info(f"✓ Configurazione {config_name} caricata correttamente")
                
                # Verifica i riferimenti ai template nella configurazione
                if hasattr(app_config, "ingest") and hasattr(app_config.ingest, "chunking_params"):
                    template_name = app_config.ingest.chunking_params.get("semantic_prompt_template")
                    if template_name:
                        try:
                            template_path = config.get_template_path(template_name)
                            if os.path.exists(template_path):
                                logger.info(f"✓ Template {template_name} referenziato in {config_name} esiste")
                            else:
                                logger.warning(f"✗ Template {template_name} referenziato in {config_name} non esiste")
                        except ValueError:
                            logger.warning(f"✗ Template {template_name} referenziato in {config_name} non è mappato")
                
                if hasattr(app_config, "enrichment") and hasattr(app_config.enrichment, "ner_params"):
                    template_name = app_config.enrichment.ner_params.get("prompt_template")
                    if template_name:
                        try:
                            template_path = config.get_template_path(template_name)
                            if os.path.exists(template_path):
                                logger.info(f"✓ Template {template_name} referenziato in {config_name} esiste")
                            else:
                                logger.warning(f"✗ Template {template_name} referenziato in {config_name} non esiste")
                        except ValueError:
                            logger.warning(f"✗ Template {template_name} referenziato in {config_name} non è mappato")
                
                if hasattr(app_config, "generation"):
                    template_name = app_config.generation.prompt_template
                    if template_name:
                        try:
                            template_path = config.get_template_path(template_name)
                            if os.path.exists(template_path):
                                logger.info(f"✓ Template {template_name} referenziato in {config_name} esiste")
                            else:
                                logger.warning(f"✗ Template {template_name} referenziato in {config_name} non esiste")
                        except ValueError:
                            logger.warning(f"✗ Template {template_name} referenziato in {config_name} non è mappato")
                
            except Exception as e:
                logger.error(f"✗ Errore nel caricamento della configurazione {config_name}: {e}")
                all_valid = False
        else:
            logger.error(f"✗ Configurazione {config_name} non esiste: {config_path}")
            all_valid = False
    
    return all_valid

def test_ingest_with_subset():
    """
    Testa l'ingestione con un sottoinsieme di dati.
    """
    logger.info("Test dell'ingestione con un sottoinsieme di dati...")
    
    # Ottieni la configurazione globale
    config = get_global_config()
    
    # Verifica che la directory dei PDF esista
    if not os.path.exists(config.pdf_dir):
        logger.error(f"✗ Directory dei PDF non esiste: {config.pdf_dir}")
        return False
    
    # Trova tutti i file PDF nella directory
    pdf_files = []
    for root, _, files in os.walk(config.pdf_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                pdf_files.append(os.path.join(root, file))
    
    if not pdf_files:
        logger.error(f"✗ Nessun file PDF trovato in {config.pdf_dir}")
        return False
    
    logger.info(f"Trovati {len(pdf_files)} file PDF")
    
    # Seleziona un sottoinsieme di file (massimo 5)
    subset = pdf_files[:min(5, len(pdf_files))]
    
    logger.info(f"Test con {len(subset)} file PDF:")
    for pdf_file in subset:
        logger.info(f"  - {os.path.basename(pdf_file)}")
    
    # Importa il modulo di ingestione
    try:
        from rag.ingest.pdf_processor import extract_text_from_pdf
        
        # Processa ogni file PDF
        for pdf_file in subset:
            try:
                result = extract_text_from_pdf(pdf_file)
                logger.info(f"✓ PDF processato: {os.path.basename(pdf_file)} - {len(result['pages'])} pagine")
            except Exception as e:
                logger.error(f"✗ Errore nel processamento di {os.path.basename(pdf_file)}: {e}")
                return False
        
        logger.info("Test di ingestione completato con successo")
        return True
    
    except ImportError as e:
        logger.error(f"✗ Errore nell'importazione del modulo di ingestione: {e}")
        return False

def main():
    """
    Funzione principale.
    """
    logger.info("Inizio dei test di configurazione...")
    
    # Test della configurazione globale
    if not test_global_config():
        logger.error("Test della configurazione globale fallito!")
        return 1
    
    # Test dei riferimenti ai template
    if not test_template_references():
        logger.error("Test dei riferimenti ai template fallito!")
        return 1
    
    # Test dei riferimenti alle configurazioni
    if not test_config_references():
        logger.error("Test dei riferimenti alle configurazioni fallito!")
        return 1
    
    # Test dell'ingestione con un sottoinsieme di dati
    if not test_ingest_with_subset():
        logger.error("Test dell'ingestione fallito!")
        return 1
    
    logger.info("Tutti i test completati con successo!")
    return 0

if __name__ == "__main__":
    sys.exit(main())



