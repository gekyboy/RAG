#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sistema di logging centralizzato per il framework RAG.
Fornisce configurazione e gestione dei log per tutti i moduli.
"""

import os
import sys
import logging
import logging.handlers
from typing import Optional, Dict, Any, List
from datetime import datetime

# Formati di logging predefiniti
DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DETAILED_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s"
SIMPLE_FORMAT = "%(levelname)s - %(message)s"

# Livelli di logging
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL
}


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None,
    log_format: str = DEFAULT_FORMAT,
    log_to_console: bool = True,
    log_to_file: bool = True,
    log_file_max_bytes: int = 10 * 1024 * 1024,  # 10 MB
    log_file_backup_count: int = 5,
    module_levels: Optional[Dict[str, str]] = None
) -> None:
    """
    Configura il sistema di logging.
    
    Args:
        log_level: Livello di logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Nome del file di log (se None, viene generato automaticamente)
        log_dir: Directory per i file di log (se None, viene usata la directory corrente)
        log_format: Formato dei messaggi di log
        log_to_console: Se True, i log vengono stampati anche sulla console
        log_to_file: Se True, i log vengono salvati su file
        log_file_max_bytes: Dimensione massima del file di log
        log_file_backup_count: Numero massimo di file di backup
        module_levels: Dizionario di livelli di logging specifici per modulo
    """
    # Converti il livello di logging
    level = LOG_LEVELS.get(log_level.upper(), logging.INFO)
    
    # Configura il logger root
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Rimuovi tutti gli handler esistenti
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Crea il formatter
    formatter = logging.Formatter(log_format)
    
    # Aggiungi l'handler per la console
    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        root_logger.addHandler(console_handler)
    
    # Aggiungi l'handler per il file
    if log_to_file:
        # Crea la directory di log se non esiste
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        
        # Genera il nome del file di log se non specificato
        if not log_file:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_file = f"rag_{timestamp}.log"
        
        # Percorso completo del file di log
        log_path = os.path.join(log_dir, log_file) if log_dir else log_file
        
        # Crea l'handler per il file con rotazione
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=log_file_max_bytes,
            backupCount=log_file_backup_count,
            encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        root_logger.addHandler(file_handler)
    
    # Configura livelli specifici per modulo
    if module_levels:
        for module, module_level in module_levels.items():
            if module_level.upper() in LOG_LEVELS:
                module_logger = logging.getLogger(module)
                module_logger.setLevel(LOG_LEVELS[module_level.upper()])
    
    # Log di avvio
    logging.info(f"Logging configurato con livello {log_level}")


def get_logger(name: str) -> logging.Logger:
    """
    Ottiene un logger con il nome specificato.
    
    Args:
        name: Nome del logger
        
    Returns:
        logging.Logger: Logger configurato
    """
    return logging.getLogger(name)


class LoggerAdapter(logging.LoggerAdapter):
    """Adapter per aggiungere contesto ai log."""
    
    def __init__(self, logger: logging.Logger, extra: Dict[str, Any] = None):
        """
        Inizializza l'adapter.
        
        Args:
            logger: Logger da adattare
            extra: Dizionario di dati extra da aggiungere ai log
        """
        super().__init__(logger, extra or {})
    
    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
        """
        Processa il messaggio di log aggiungendo contesto.
        
        Args:
            msg: Messaggio di log
            kwargs: Argomenti aggiuntivi
            
        Returns:
            tuple: Messaggio elaborato e kwargs
        """
        extra = kwargs.get("extra", {})
        extra.update(self.extra)
        kwargs["extra"] = extra
        
        # Aggiungi prefissi al messaggio se presenti nell'extra
        prefixes = []
        if "component" in self.extra:
            prefixes.append(f"[{self.extra['component']}]")
        if "session_id" in self.extra:
            prefixes.append(f"[{self.extra['session_id']}]")
        
        prefix_str = " ".join(prefixes)
        if prefix_str:
            msg = f"{prefix_str} {msg}"
        
        return msg, kwargs


def get_component_logger(component: str, session_id: Optional[str] = None) -> LoggerAdapter:
    """
    Ottiene un logger con contesto di componente.
    
    Args:
        component: Nome del componente
        session_id: ID della sessione (opzionale)
        
    Returns:
        LoggerAdapter: Logger con contesto
    """
    logger = logging.getLogger(f"rag.{component}")
    extra = {"component": component}
    if session_id:
        extra["session_id"] = session_id
    return LoggerAdapter(logger, extra)


def log_exception(logger: logging.Logger, exc: Exception, context: Optional[Dict[str, Any]] = None) -> None:
    """
    Registra un'eccezione con contesto aggiuntivo.
    
    Args:
        logger: Logger da utilizzare
        exc: Eccezione da registrare
        context: Contesto aggiuntivo
    """
    msg = f"Eccezione: {type(exc).__name__}: {str(exc)}"
    if context:
        context_str = ", ".join(f"{k}={v}" for k, v in context.items())
        msg = f"{msg} (Contesto: {context_str})"
    logger.exception(msg)


def log_method_call(logger: logging.Logger, method_name: str, args: List[Any] = None, kwargs: Dict[str, Any] = None) -> None:
    """
    Registra una chiamata di metodo.
    
    Args:
        logger: Logger da utilizzare
        method_name: Nome del metodo
        args: Argomenti posizionali
        kwargs: Argomenti nominali
    """
    args_str = ", ".join(repr(arg) for arg in (args or []))
    kwargs_str = ", ".join(f"{k}={repr(v)}" for k, v in (kwargs or {}).items())
    params = []
    if args_str:
        params.append(args_str)
    if kwargs_str:
        params.append(kwargs_str)
    params_str = ", ".join(params)
    logger.debug(f"Chiamata: {method_name}({params_str})")


if __name__ == "__main__":
    # Esempio di utilizzo
    setup_logging(
        log_level="DEBUG",
        log_dir="logs",
        log_format=DETAILED_FORMAT,
        module_levels={
            "rag.vectorstores": "INFO",
            "rag.ingest": "DEBUG"
        }
    )
    
    # Logger standard
    logger = get_logger("rag.example")
    logger.debug("Questo è un messaggio di debug")
    logger.info("Questo è un messaggio informativo")
    logger.warning("Questo è un avviso")
    
    # Logger con contesto
    component_logger = get_component_logger("vectorstore", "session-123")
    component_logger.info("Inizializzazione vector store")
    
    try:
        # Genera un'eccezione di esempio
        raise ValueError("Esempio di errore")
    except Exception as e:
        log_exception(logger, e, {"operation": "example", "status": "failed"})
