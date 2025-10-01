"""
Chat module - Gestione sessioni chat e archiviazione.

Fornisce session manager e archiver per conversazioni RAG.
"""

from .session import ChatSession
from .archiver import ResponseArchiver

__all__ = [
    "ChatSession",
    "ResponseArchiver",
]
