"""
Vector space visualization module.

Provides tools for:
- Dimensionality reduction (t-SNE, UMAP, PCA)
- Document clustering and topic analysis
- Query-document similarity mapping
- Visualization data generation for frontend
"""

from .embedding_projector import EmbeddingProjector
from .cluster_analyzer import ClusterAnalyzer
from .similarity_mapper import SimilarityMapper
from .viz_data_generator import VizDataGenerator

__all__ = [
    "EmbeddingProjector",
    "ClusterAnalyzer",
    "SimilarityMapper",
    "VizDataGenerator",
]
