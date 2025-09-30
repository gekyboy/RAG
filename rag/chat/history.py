#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Modulo per la gestione della cronologia delle conversazioni.
Implementa la logica per memorizzare e recuperare i messaggi della chat.
"""

import enum
import time
import json
import logging
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime

from rag.core.logger import get_component_logger

logger = get_component_logger("chat.history")

class MessageRole(enum.Enum):
    """Ruoli dei messaggi nella chat."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass
class Message:
    """Messaggio nella chat."""
    role: MessageRole
    content: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


class ChatHistory:
    """
    Gestione della cronologia della chat.
    """
    
    def __init__(self, max_messages: int = 100):
        """
        Inizializza la cronologia della chat.
        
        Args:
            max_messages: Numero massimo di messaggi da memorizzare
        """
        self.max_messages = max_messages
        self.messages = []
        
        logger.info(f"ChatHistory inizializzata: max_messages={max_messages}")
    
    def add_message(self, message: Message) -> None:
        """
        Aggiunge un messaggio alla cronologia.
        
        Args:
            message: Messaggio da aggiungere
        """
        self.messages.append(message)
        
        # Limita il numero di messaggi
        if len(self.messages) > self.max_messages:
            self.messages.pop(0)
    
    def get_messages(self) -> List[Message]:
        """
        Ottiene tutti i messaggi nella cronologia.
        
        Returns:
            List[Message]: Lista di messaggi
        """
        return self.messages
    
    def get_last_message(self) -> Optional[Message]:
        """
        Ottiene l'ultimo messaggio nella cronologia.
        
        Returns:
            Optional[Message]: Ultimo messaggio o None se la cronologia è vuota
        """
        if not self.messages:
            return None
        
        return self.messages[-1]
    
    def clear(self) -> None:
        """Cancella la cronologia."""
        self.messages = []
    
    def to_list(self) -> List[Dict[str, Any]]:
        """
        Converte la cronologia in una lista di dizionari.
        
        Returns:
            List[Dict[str, Any]]: Lista di dizionari
        """
        return [
            {
                "role": message.role.value,
                "content": message.content,
                "timestamp": message.timestamp,
                **message.metadata
            }
            for message in self.messages
        ]
    
    def to_json(self) -> str:
        """
        Converte la cronologia in JSON.
        
        Returns:
            str: Rappresentazione JSON della cronologia
        """
        return json.dumps(self.to_list(), ensure_ascii=False)
    
    @classmethod
    def from_list(cls, messages_list: List[Dict[str, Any]], max_messages: int = 100) -> "ChatHistory":
        """
        Crea una cronologia da una lista di dizionari.
        
        Args:
            messages_list: Lista di dizionari
            max_messages: Numero massimo di messaggi
            
        Returns:
            ChatHistory: Cronologia della chat
        """
        history = cls(max_messages=max_messages)
        
        for message_dict in messages_list:
            role_str = message_dict.pop("role", "user")
            content = message_dict.pop("content", "")
            timestamp = message_dict.pop("timestamp", datetime.now().isoformat())
            
            # Converti la stringa del ruolo in enum
            try:
                role = MessageRole(role_str)
            except ValueError:
                role = MessageRole.USER
            
            # Crea il messaggio
            message = Message(
                role=role,
                content=content,
                timestamp=timestamp,
                metadata=message_dict
            )
            
            history.add_message(message)
        
        return history
    
    @classmethod
    def from_json(cls, json_str: str, max_messages: int = 100) -> "ChatHistory":
        """
        Crea una cronologia da JSON.
        
        Args:
            json_str: Rappresentazione JSON della cronologia
            max_messages: Numero massimo di messaggi
            
        Returns:
            ChatHistory: Cronologia della chat
        """
        try:
            messages_list = json.loads(json_str)
            return cls.from_list(messages_list, max_messages)
        except json.JSONDecodeError:
            logger.error("Errore nella decodifica del JSON")
            return cls(max_messages=max_messages)


def create_chat_history(max_messages: int = 100) -> ChatHistory:
    """
    Crea una cronologia della chat.
    
    Args:
        max_messages: Numero massimo di messaggi
        
    Returns:
        ChatHistory: Cronologia della chat
    """
    return ChatHistory(max_messages=max_messages)


if __name__ == "__main__":
    # Esempio di utilizzo
    from rag.core.logger import setup_logging
    
    # Configura il logging
    setup_logging(log_level="INFO")
    
    # Crea una cronologia
    history = create_chat_history(max_messages=5)
    
    # Aggiungi alcuni messaggi
    history.add_message(Message(
        role=MessageRole.USER,
        content="Ciao, come stai?"
    ))
    
    history.add_message(Message(
        role=MessageRole.ASSISTANT,
        content="Ciao! Sono un assistente AI, quindi non ho sentimenti, ma sono qui per aiutarti. Come posso esserti utile oggi?"
    ))
    
    history.add_message(Message(
        role=MessageRole.USER,
        content="Qual è la capitale dell'Italia?"
    ))
    
    history.add_message(Message(
        role=MessageRole.ASSISTANT,
        content="La capitale dell'Italia è Roma."
    ))
    
    # Stampa la cronologia
    print("Cronologia della chat:")
    for message in history.get_messages():
        print(f"{message.role.value}: {message.content}")
    
    # Converti in JSON
    json_str = history.to_json()
    print("\nJSON:")
    print(json_str)
    
    # Crea una nuova cronologia dal JSON
    new_history = ChatHistory.from_json(json_str)
    
    print("\nNuova cronologia:")
    for message in new_history.get_messages():
        print(f"{message.role.value}: {message.content}")
