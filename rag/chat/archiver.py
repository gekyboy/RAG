#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per l'archiviazione delle risposte della chat.
Implementa la logica per salvare e recuperare le risposte generate.
"""

import os
import json
import logging
import uuid
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime

from rag.core.logger import get_component_logger

logger = get_component_logger("chat.archiver")

@dataclass
class ArchivedResponse:
    """Risposta archiviata."""
    timestamp: str
    question: str
    answer: str
    profile: str
    contexts: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))


class ResponseArchiver:
    """
    Archiviazione delle risposte della chat.
    """
    
    def __init__(self, archive_dir: str = "chat_results"):
        """
        Inizializza l'archiviatore di risposte.
        
        Args:
            archive_dir: Directory di archiviazione
        """
        self.archive_dir = archive_dir
        
        # Crea la directory se non esiste
        os.makedirs(archive_dir, exist_ok=True)
        
        logger.info(f"ResponseArchiver inizializzato: archive_dir={archive_dir}")
    
    def archive_response(
        self, 
        question: str, 
        answer: str, 
        contexts: List[Dict[str, Any]],
        profile: str = "default",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Archivia una risposta.
        
        Args:
            question: Domanda dell'utente
            answer: Risposta generata
            contexts: Contesti utilizzati per generare la risposta
            profile: Profilo di configurazione utilizzato
            metadata: Metadati aggiuntivi
            
        Returns:
            str: ID della risposta archiviata
        """
        # Crea la risposta archiviata
        timestamp = datetime.now().isoformat()
        response_id = str(uuid.uuid4())
        
        archived_response = ArchivedResponse(
            id=response_id,
            timestamp=timestamp,
            question=question,
            answer=answer,
            profile=profile,
            contexts=contexts,
            metadata=metadata or {}
        )
        
        # Crea il nome del file
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"risposta_{timestamp_str}.json"
        file_path = os.path.join(self.archive_dir, filename)
        
        # Salva la risposta
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(asdict(archived_response), f, ensure_ascii=False, indent=2)
            
            logger.info(f"Risposta archiviata: {file_path}")
            return response_id
        
        except Exception as e:
            logger.error(f"Errore nell'archiviazione della risposta: {e}")
            return ""
    
    def get_response(self, response_id: str) -> Optional[ArchivedResponse]:
        """
        Ottiene una risposta archiviata.
        
        Args:
            response_id: ID della risposta
            
        Returns:
            Optional[ArchivedResponse]: Risposta archiviata o None se non trovata
        """
        # Cerca la risposta in tutti i file
        for filename in os.listdir(self.archive_dir):
            if not filename.endswith(".json"):
                continue
            
            file_path = os.path.join(self.archive_dir, filename)
            
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                if data.get("id") == response_id:
                    return ArchivedResponse(**data)
            
            except Exception as e:
                logger.error(f"Errore nella lettura del file {file_path}: {e}")
        
        return None
    
    def get_all_responses(self) -> List[ArchivedResponse]:
        """
        Ottiene tutte le risposte archiviate.
        
        Returns:
            List[ArchivedResponse]: Lista di risposte archiviate
        """
        responses = []
        
        for filename in os.listdir(self.archive_dir):
            if not filename.endswith(".json"):
                continue
            
            file_path = os.path.join(self.archive_dir, filename)
            
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                responses.append(ArchivedResponse(**data))
            
            except Exception as e:
                logger.error(f"Errore nella lettura del file {file_path}: {e}")
        
        # Ordina le risposte per timestamp
        responses.sort(key=lambda r: r.timestamp, reverse=True)
        
        return responses
    
    def search_responses(
        self, 
        query: str,
        limit: int = 10,
        offset: int = 0
    ) -> List[ArchivedResponse]:
        """
        Cerca risposte archiviate.
        
        Args:
            query: Query di ricerca
            limit: Numero massimo di risultati
            offset: Offset per la paginazione
            
        Returns:
            List[ArchivedResponse]: Lista di risposte archiviate
        """
        # Ottieni tutte le risposte
        all_responses = self.get_all_responses()
        
        # Filtra le risposte
        filtered_responses = []
        
        for response in all_responses:
            # Cerca nella domanda e nella risposta
            if (query.lower() in response.question.lower() or
                query.lower() in response.answer.lower()):
                filtered_responses.append(response)
        
        # Applica paginazione
        paginated_responses = filtered_responses[offset:offset + limit]
        
        return paginated_responses
    
    def delete_response(self, response_id: str) -> bool:
        """
        Elimina una risposta archiviata.
        
        Args:
            response_id: ID della risposta
            
        Returns:
            bool: True se la risposta è stata eliminata, False altrimenti
        """
        # Cerca la risposta in tutti i file
        for filename in os.listdir(self.archive_dir):
            if not filename.endswith(".json"):
                continue
            
            file_path = os.path.join(self.archive_dir, filename)
            
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                if data.get("id") == response_id:
                    # Elimina il file
                    os.remove(file_path)
                    logger.info(f"Risposta eliminata: {file_path}")
                    return True
            
            except Exception as e:
                logger.error(f"Errore nella lettura del file {file_path}: {e}")
        
        return False


def create_response_archiver(archive_dir: str = "chat_results") -> ResponseArchiver:
    """
    Crea un archiviatore di risposte.
    
    Args:
        archive_dir: Directory di archiviazione
        
    Returns:
        ResponseArchiver: Archiviatore di risposte
    """
    return ResponseArchiver(archive_dir=archive_dir)


def archive_response(
    question: str, 
    answer: str, 
    contexts: List[Dict[str, Any]],
    profile: str = "default",
    metadata: Optional[Dict[str, Any]] = None,
    archive_dir: str = "chat_results"
) -> str:
    """
    Archivia una risposta.
    
    Args:
        question: Domanda dell'utente
        answer: Risposta generata
        contexts: Contesti utilizzati per generare la risposta
        profile: Profilo di configurazione utilizzato
        metadata: Metadati aggiuntivi
        archive_dir: Directory di archiviazione
        
    Returns:
        str: ID della risposta archiviata
    """
    archiver = create_response_archiver(archive_dir=archive_dir)
    return archiver.archive_response(
        question=question,
        answer=answer,
        contexts=contexts,
        profile=profile,
        metadata=metadata
    )


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea un archiviatore
    archiver = create_response_archiver(archive_dir="chat_results")
    
    # Archivia una risposta
    response_id = archiver.archive_response(
        question="Qual è il limite di luminosità per il controllo visivo delle saldature?",
        answer="Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.",
        contexts=[
            {
                "text": "Il controllo visivo delle saldature deve essere eseguito con una illuminazione minima di 500 lx. La misura deve essere effettuata con un luxometro calibrato.",
                "metadata": {"source": "IL-08_21", "page": 1}
            }
        ],
        profile="quality",
        metadata={"session_id": "test-session"}
    )
    
    print(f"Risposta archiviata con ID: {response_id}")
    
    # Ottieni la risposta
    response = archiver.get_response(response_id)
    
    if response:
        print("\nRisposta recuperata:")
        print(f"Domanda: {response.question}")
        print(f"Risposta: {response.answer}")
        print(f"Profilo: {response.profile}")
        print(f"Timestamp: {response.timestamp}")
    
    # Cerca risposte
    search_results = archiver.search_responses("luminosità")
    
    print("\nRisultati della ricerca:")
    for result in search_results:
        print(f"- {result.question} ({result.timestamp})")
