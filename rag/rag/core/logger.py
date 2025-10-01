"""
Sistema di logging centralizzato per il sistema RAG.

Fornisce logging configurabile con supporto per file e console,
formattazione rich e livelli di log personalizzabili.
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from logging.handlers import RotatingFileHandler


# Formato log standard
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Livelli di log disponibili
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# Logger cache per evitare configurazioni multiple
_loggers = {}


def setup_logging(
    level: str = "INFO",
    log_file: Optional[Path] = None,
    log_dir: Optional[Path] = None,
    max_bytes: int = 10 * 1024 * 1024,  # 10 MB
    backup_count: int = 5,
    console: bool = True,
) -> None:
    """
    Configura il sistema di logging globale.

    Args:
        level: Livello di log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path al file di log (opzionale)
        log_dir: Directory per i log (opzionale, alternativa a log_file)
        max_bytes: Dimensione massima del file di log prima della rotazione
        backup_count: Numero di backup da mantenere
        console: Se True, logga anche su console

    Example:
        >>> setup_logging(level="DEBUG", log_file=Path("logs/rag.log"))
        >>> setup_logging(level="INFO", log_dir=Path("logs"), console=True)
    """
    # Valida il livello di log
    if level.upper() not in LOG_LEVELS:
        raise ValueError(
            f"Livello log non valido: {level}. "
            f"Valori accettati: {', '.join(LOG_LEVELS.keys())}"
        )

    log_level = LOG_LEVELS[level.upper()]

    # Configura root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Rimuovi handler esistenti per evitare duplicati
    root_logger.handlers.clear()

    # Crea formatter
    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    # Console handler
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # File handler con rotazione
    if log_file or log_dir:
        # Determina il path del log file
        if log_dir:
            log_dir = Path(log_dir)
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = log_dir / "rag.log"
        else:
            log_file = Path(log_file)
            log_file.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            filename=log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


def get_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    """
    Ottiene un logger per un modulo specifico.

    Args:
        name: Nome del logger (solitamente __name__)
        level: Livello di log specifico per questo logger (opzionale)

    Returns:
        Logger configurato per il modulo

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Messaggio di log")
        >>> logger = get_logger(__name__, level="DEBUG")
    """
    # Usa cache per evitare riconfigurazioni
    if name in _loggers and level is None:
        return _loggers[name]

    logger = logging.getLogger(name)

    if level:
        if level.upper() not in LOG_LEVELS:
            raise ValueError(
                f"Livello log non valido: {level}. "
                f"Valori accettati: {', '.join(LOG_LEVELS.keys())}"
            )
        logger.setLevel(LOG_LEVELS[level.upper()])

    _loggers[name] = logger
    return logger


def log_exception(logger: logging.Logger, exception: Exception, context: str = "") -> None:
    """
    Logga un'eccezione con stack trace completo.

    Args:
        logger: Logger da utilizzare
        exception: Eccezione da loggare
        context: Contesto aggiuntivo (opzionale)

    Example:
        >>> try:
        ...     risky_operation()
        ... except Exception as e:
        ...     log_exception(logger, e, "Durante l'elaborazione")
    """
    if context:
        logger.exception(f"{context}: {str(exception)}")
    else:
        logger.exception(str(exception))


def set_log_level(logger: logging.Logger, level: str) -> None:
    """
    Modifica il livello di log di un logger esistente.

    Args:
        logger: Logger da modificare
        level: Nuovo livello di log

    Example:
        >>> logger = get_logger(__name__)
        >>> set_log_level(logger, "DEBUG")
    """
    if level.upper() not in LOG_LEVELS:
        raise ValueError(
            f"Livello log non valido: {level}. "
            f"Valori accettati: {', '.join(LOG_LEVELS.keys())}"
        )
    logger.setLevel(LOG_LEVELS[level.upper()])


class LoggerContext:
    """
    Context manager per log temporaneo a un livello specifico.

    Example:
        >>> logger = get_logger(__name__)
        >>> with LoggerContext(logger, "DEBUG"):
        ...     # Log dettagliato solo in questo blocco
        ...     logger.debug("Dettagli debug")
    """

    def __init__(self, logger: logging.Logger, level: str):
        """
        Inizializza il context manager.

        Args:
            logger: Logger da modificare
            level: Livello di log temporaneo
        """
        self.logger = logger
        self.new_level = LOG_LEVELS[level.upper()]
        self.old_level = logger.level

    def __enter__(self):
        """Imposta il nuovo livello di log."""
        self.logger.setLevel(self.new_level)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Ripristina il vecchio livello di log."""
        self.logger.setLevel(self.old_level)
        return False
