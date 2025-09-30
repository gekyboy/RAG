"""
Vector store - Implementazioni di diversi backend per vector store.

Questo modulo contiene le implementazioni di diversi backend per vector store:
- ChromaDB: Ottimizzato per qualità
- FAISS-HNSW: Ottimizzato per performance
- Qdrant: Bilanciato tra qualità e performance
"""

from rag.core.vectorstore import VectorStore, VectorStoreFactory
