"""
Interfacce base per enrichers.

Definisce abstract base class per tutti gli enrichers, fornendo
un'interfaccia consistente per l'arricchimento dei metadati.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List
from pathlib import Path


class BaseEnricher(ABC):
    """
    Abstract base class per tutti gli enrichers.

    Gli enrichers arricchiscono i metadati dei documenti con informazioni
    aggiuntive come entità, relazioni, metadati strutturali, ecc.
    """

    @abstractmethod
    def enrich(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Arricchisce i metadati di un documento.

        Args:
            document: Documento con campi 'text' e 'metadata'

        Returns:
            Documento con metadati arricchiti

        Example:
            >>> enricher = ConcreteEnricher()
            >>> doc = {"text": "...", "metadata": {...}}
            >>> enriched = enricher.enrich(doc)
        """
        pass

    @abstractmethod
    def enrich_batch(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Arricchisce i metadati di una lista di documenti.

        Args:
            documents: Lista di documenti

        Returns:
            Lista di documenti arricchiti

        Example:
            >>> enricher = ConcreteEnricher()
            >>> docs = [{"text": "...", "metadata": {...}}, ...]
            >>> enriched_docs = enricher.enrich_batch(docs)
        """
        pass

    def __call__(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """
        Permette di usare l'enricher come callable.

        Args:
            document: Documento da arricchire

        Returns:
            Documento arricchito

        Example:
            >>> enricher = ConcreteEnricher()
            >>> enriched = enricher(document)
        """
        return self.enrich(document)
