#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Configurazione globale per il sistema RAG.
Definisce i percorsi base e il mapping dei template.
"""

import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

# Configura il logger
logger = logging.getLogger(__name__)

# Ottieni il percorso base dell'applicazione
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

@dataclass
class GlobalConfig:
    """Configurazione globale per il sistema RAG."""
    
    # Percorsi base
    base_dir: str = BASE_DIR
    data_dir: str = os.path.join(BASE_DIR, "data")
    pdf_dir: str = os.path.join(BASE_DIR, "procedure sistema")
    templates_dir: str = os.path.join(BASE_DIR, "templates")
    configs_dir: str = os.path.join(BASE_DIR, "configs")
    output_dir: str = os.path.join(BASE_DIR, "output")
    logs_dir: str = os.path.join(BASE_DIR, "logs")
    
    # Percorsi specifici
    corpus_jsonl: str = os.path.join(BASE_DIR, "data", "corpus.jsonl")
    embeddings_cache: str = os.path.join(BASE_DIR, "data", "embeddings")
    indices_dir: str = os.path.join(BASE_DIR, "data", "indices")
    
    # Mapping dei template
    template_mapping: Dict[str, str] = field(default_factory=lambda: {
        # Template per il chunking
        "chunk_semantic": "chunk_semantic.txt",
        
        # Template per NER
        "ner_extraction": "ner_extraction_enhanced.txt",
        "ner_extraction.txt": "ner_extraction_enhanced.txt",
        "ner_extraction_enhanced.txt": "ner_extraction_enhanced.txt",
        
        # Template per prompt di generazione
        "prompt_default": "prompt_default.txt",
        "prompt_quality": "prompt_quality_enhanced.txt",
        "prompt_balanced": "prompt_balanced_enhanced.txt",
        "prompt_fast": "prompt_fast_enhanced.txt",
        "prompt_quality_enhanced.txt": "prompt_quality_enhanced.txt",
        "prompt_balanced_enhanced.txt": "prompt_balanced_enhanced.txt",
        "prompt_fast_enhanced.txt": "prompt_fast_enhanced.txt",
        
        # Template per validazione
        "validation": "validation.txt",
        
        # Template per reranking
        "rerank": "rerank.txt"
    })
    
    # Configurazioni predefinite
    config_mapping: Dict[str, str] = field(default_factory=lambda: {
        "high": "high_chroma_optimized.yaml",
        "medium": "medium_qdrant_optimized.yaml",
        "small": "small_faiss_hnsw_optimized.yaml",
        "high_gemma": "high_chroma_gemma_optimized.yaml"
    })
    
    def get_template_path(self, template_name: str) -> str:
        """
        Ottiene il percorso completo di un template.
        
        Args:
            template_name: Nome del template
            
        Returns:
            str: Percorso completo del template
            
        Raises:
            ValueError: Se il template non esiste
        """
        if template_name in self.template_mapping:
            template_file = self.template_mapping[template_name]
            return os.path.join(self.templates_dir, template_file)
        
        # Prova a cercare il file direttamente nella directory dei template
        direct_path = os.path.join(self.templates_dir, template_name)
        if os.path.exists(direct_path):
            return direct_path
        
        raise ValueError(f"Template non trovato: {template_name}")
    
    def get_config_path(self, config_name: str) -> str:
        """
        Ottiene il percorso completo di un file di configurazione.
        
        Args:
            config_name: Nome della configurazione
            
        Returns:
            str: Percorso completo del file di configurazione
            
        Raises:
            ValueError: Se la configurazione non esiste
        """
        if config_name in self.config_mapping:
            config_file = self.config_mapping[config_name]
            return os.path.join(self.configs_dir, config_file)
        
        # Prova a cercare il file direttamente nella directory delle configurazioni
        direct_path = os.path.join(self.configs_dir, f"{config_name}.yaml")
        if os.path.exists(direct_path):
            return direct_path
        
        raise ValueError(f"Configurazione non trovata: {config_name}")
    
    def ensure_directories(self) -> None:
        """
        Assicura che tutte le directory necessarie esistano.
        """
        for dir_path in [
            self.data_dir, 
            self.templates_dir, 
            self.configs_dir, 
            self.output_dir, 
            self.logs_dir,
            self.embeddings_cache,
            self.indices_dir
        ]:
            os.makedirs(dir_path, exist_ok=True)
            logger.debug(f"Directory assicurata: {dir_path}")
    
    def validate(self) -> bool:
        """
        Valida la configurazione globale.
        
        Returns:
            bool: True se la configurazione è valida
        """
        # Verifica che le directory esistano
        self.ensure_directories()
        
        # Verifica che i template esistano
        all_templates_valid = True
        for template_name, template_file in self.template_mapping.items():
            template_path = os.path.join(self.templates_dir, template_file)
            if not os.path.exists(template_path):
                logger.warning(f"Template non trovato: {template_path}")
                all_templates_valid = False
        
        # Verifica che le configurazioni esistano
        all_configs_valid = True
        for config_name, config_file in self.config_mapping.items():
            config_path = os.path.join(self.configs_dir, config_file)
            if not os.path.exists(config_path):
                logger.warning(f"Configurazione non trovata: {config_path}")
                all_configs_valid = False
        
        return all_templates_valid and all_configs_valid


# Istanza globale della configurazione
GLOBAL_CONFIG = GlobalConfig()


def get_global_config() -> GlobalConfig:
    """
    Ottiene l'istanza globale della configurazione.
    
    Returns:
        GlobalConfig: Istanza globale della configurazione
    """
    return GLOBAL_CONFIG


def update_global_config(config_dict: Dict[str, Any]) -> None:
    """
    Aggiorna l'istanza globale della configurazione.
    
    Args:
        config_dict: Dizionario con i valori da aggiornare
    """
    for key, value in config_dict.items():
        if hasattr(GLOBAL_CONFIG, key):
            setattr(GLOBAL_CONFIG, key, value)
    
    # Rivalidare la configurazione
    GLOBAL_CONFIG.validate()


if __name__ == "__main__":
    # Configura il logging
    logging.basicConfig(level=logging.INFO)
    
    # Ottieni la configurazione globale
    config = get_global_config()
    
    # Valida la configurazione
    if config.validate():
        logger.info("Configurazione globale valida")
        
        # Stampa i percorsi
        logger.info(f"Base dir: {config.base_dir}")
        logger.info(f"Data dir: {config.data_dir}")
        logger.info(f"PDF dir: {config.pdf_dir}")
        logger.info(f"Templates dir: {config.templates_dir}")
        logger.info(f"Configs dir: {config.configs_dir}")
        
        # Stampa i template
        for template_name, template_file in config.template_mapping.items():
            template_path = os.path.join(config.templates_dir, template_file)
            logger.info(f"Template {template_name}: {template_path}")
        
        # Stampa le configurazioni
        for config_name, config_file in config.config_mapping.items():
            config_path = os.path.join(config.configs_dir, config_file)
            logger.info(f"Configurazione {config_name}: {config_path}")
    else:
        logger.error("Configurazione globale non valida")