"""
Gerarchia di eccezioni personalizzate per il sistema RAG.

Fornisce eccezioni specifiche per ogni componente del sistema, rendendo
più facile la gestione degli errori e il debugging.
"""

from typing import Optional, Any, Dict


class RAGException(Exception):
    """
    Eccezione base per tutti gli errori del sistema RAG.

    Attributes:
        message: Messaggio di errore
        details: Dettagli aggiuntivi sull'errore
    """

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        """
        Inizializza l'eccezione RAG.

        Args:
            message: Messaggio di errore
            details: Dettagli aggiuntivi (opzionale)
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        """Rappresentazione stringa dell'eccezione."""
        if self.details:
            details_str = ", ".join(f"{k}={v}" for k, v in self.details.items())
            return f"{self.message} | Details: {details_str}"
        return self.message


class ConfigurationError(RAGException):
    """
    Eccezione sollevata per errori di configurazione.

    Usata quando:
    - File di configurazione non trovato
    - Configurazione invalida
    - Parametri mancanti o incorretti
    """
    pass


class OllamaError(RAGException):
    """
    Eccezione sollevata per errori di comunicazione con Ollama.

    Usata quando:
    - Ollama non è raggiungibile
    - Timeout nella richiesta
    - Modello non disponibile
    - Errore nella risposta API
    """
    pass


class RetrievalError(RAGException):
    """
    Eccezione sollevata per errori nel retrieval dei documenti.

    Usata quando:
    - Indice non trovato
    - Query malformata
    - Errore nel calcolo delle similarità
    - Nessun documento trovato
    """
    pass


class EnrichmentError(RAGException):
    """
    Eccezione sollevata per errori nell'arricchimento dei metadati.

    Usata quando:
    - Errore nell'estrazione NER
    - Errore nella costruzione del grafo
    - Errore nell'estrazione metadati strutturali
    """
    pass


class GenerationError(RAGException):
    """
    Eccezione sollevata per errori nella generazione delle risposte.

    Usata quando:
    - Errore nel prompt building
    - Errore nella generazione LLM
    - Risposta invalida o vuota
    - Errore nella validazione
    """
    pass


class VectorStoreError(RAGException):
    """
    Eccezione sollevata per errori con il vector store.

    Usata quando:
    - Errore nella connessione al database vettoriale
    - Errore nell'indicizzazione
    - Errore nella ricerca
    - Indice corrotto o incompatibile
    """
    pass


class IngestError(RAGException):
    """
    Eccezione sollevata per errori nell'ingest dei documenti.

    Usata quando:
    - File non trovato
    - Formato file non supportato
    - Errore nell'estrazione testo
    - Errore nel chunking
    """
    pass


class ValidationError(RAGException):
    """
    Eccezione sollevata per errori di validazione.

    Usata quando:
    - Input non valido
    - Schema non rispettato
    - Constraint violato
    """
    pass
