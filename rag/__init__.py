"""
RAG - Sistema di Retrieval-Augmented Generation ottimizzato per documentazione tecnica.

Questo pacchetto implementa un sistema RAG completo e modulare con supporto per:
- Multiple vector store (ChromaDB, FAISS-HNSW, Qdrant)
- Modelli di embedding (bge-m3, EmbeddingGemma)
- Chunking avanzato (ibrido, semantico)
- Named Entity Recognition
- Knowledge Graph
- Retrieval ibrido (dense + sparse)
- Validazione risposte
"""

__version__ = "1.0.0"
__author__ = "OVV"

# Importazioni principali per facilitare l'uso
from rag.core.config import load_config, AppConfig, save_config, create_profile_config
