"""
Ingest module - Elaborazione e chunking documenti.

Fornisce estrattori PDF e strategie di chunking per documenti tecnici.
"""

from .base import BaseProcessor
from .pdf_processor import PDFProcessor
from .chunker import Chunker, ChunkingStrategy

__all__ = [
    "BaseProcessor",
    "PDFProcessor",
    "Chunker",
    "ChunkingStrategy",
]
