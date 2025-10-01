"""
Interfacce base per retrievers.

Definisce abstract base class per tutti i retrievers, fornendo
un'interfaccia consistente per il recupero documenti.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional


class BaseRetriever(ABC):
    """
    Abstract base class per tutti i retrievers.

    I retrievers recuperano documenti rilevanti data una query,
    restituendo risultati ordinati per score di rilevanza.
    """

    @abstractmethod
    def add_documents(self, documents: List[Dict[str, Any]]) -> None:
        """
        Aggiungi documenti all'indice del retriever.

        Args:
            documents: Lista documenti con 'text' e 'metadata'

        Example:
            >>> retriever = ConcreteRetriever()
            >>> docs = [{"text": "...", "metadata": {...}}, ...]
            >>> retriever.add_documents(docs)
        """
        pass

    @abstractmethod
    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Cerca documenti rilevanti per la query.

        Args:
            query: Query di ricerca
            top_k: Numero massimo risultati
            filters: Filtri metadati (opzionale)

        Returns:
            Lista documenti ordinati per rilevanza con score

        Example:
            >>> retriever = ConcreteRetriever()
            >>> results = retriever.search("query text", top_k=5)
            >>> results[0]['score']
            0.95
        """
        pass

    def __call__(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Permette di usare il retriever come callable.

        Args:
            query: Query di ricerca
            top_k: Numero massimo risultati
            filters: Filtri metadati

        Returns:
            Lista risultati

        Example:
            >>> retriever = ConcreteRetriever()
            >>> results = retriever("query text")
        """
        return self.search(query, top_k, filters)

    @property
    @abstractmethod
    def num_documents(self) -> int:
        """
        Numero di documenti nell'indice.

        Returns:
            Conteggio documenti

        Example:
            >>> retriever = ConcreteRetriever()
            >>> retriever.num_documents
            100
        """
        pass

    def clear(self) -> None:
        """
        Svuota l'indice del retriever.

        Example:
            >>> retriever = ConcreteRetriever()
            >>> retriever.clear()
        """
        pass
