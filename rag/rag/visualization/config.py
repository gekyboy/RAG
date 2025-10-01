"""
Configuration for visualization components.

Provides Pydantic models for:
- Projection parameters (t-SNE, UMAP, PCA)
- Clustering parameters (K-means, DBSCAN)
- Similarity computation
- Data generation settings
"""

from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class ProjectionConfig(BaseModel):
    """Configurazione projection methods."""

    method: str = Field(default="tsne", description="Metodo projection (tsne/umap/pca)")
    n_components: int = Field(default=2, description="Dimensioni target (2 o 3)", ge=2, le=3)
    cache_enabled: bool = Field(default=True, description="Abilita cache projections")
    cache_dir: Path = Field(default=Path("data/cache/projections"), description="Directory cache")
    cache_ttl_hours: int = Field(default=24, description="TTL cache in ore", ge=1)
    random_state: int = Field(default=42, description="Random seed for reproducibility")

    # t-SNE specific
    tsne_perplexity: float = Field(default=30.0, description="t-SNE perplexity", ge=5, le=50)
    tsne_max_iter: int = Field(default=1000, description="t-SNE max iterazioni", ge=250)
    tsne_learning_rate: float = Field(default=200.0, description="t-SNE learning rate", ge=10)

    # UMAP specific
    umap_n_neighbors: int = Field(default=15, description="UMAP n_neighbors", ge=2, le=100)
    umap_min_dist: float = Field(default=0.1, description="UMAP min_dist", ge=0.0, le=0.99)

    @field_validator("method")
    @classmethod
    def validate_method(cls, v):
        """Valida metodo projection."""
        valid = ["tsne", "umap", "pca"]
        if v not in valid:
            raise ValueError(f"Metodo deve essere uno di: {', '.join(valid)}")
        return v


class ClusteringConfig(BaseModel):
    """Configurazione clustering."""

    method: str = Field(default="kmeans", description="Metodo clustering (kmeans/dbscan/auto)")
    n_clusters: Optional[int] = Field(default=None, description="Numero cluster (None = auto)")
    random_state: int = Field(default=42, description="Random seed for reproducibility")

    # K-means specific
    kmeans_max_iter: int = Field(default=300, description="K-means max iterazioni", ge=10)
    kmeans_n_init: int = Field(default=10, description="K-means n_init", ge=1)

    # DBSCAN specific
    dbscan_eps: float = Field(default=0.5, description="DBSCAN eps", ge=0.01)
    dbscan_min_samples: int = Field(default=5, description="DBSCAN min_samples", ge=2)

    # Topic extraction
    topic_method: str = Field(default="tfidf", description="Metodo topic extraction (tfidf/llm)")
    top_n_terms: int = Field(default=5, description="Numero termini per topic", ge=1, le=20)

    @field_validator("method")
    @classmethod
    def validate_method(cls, v):
        """Valida metodo clustering."""
        valid = ["kmeans", "dbscan", "auto"]
        if v not in valid:
            raise ValueError(f"Metodo deve essere uno di: {', '.join(valid)}")
        return v

    @field_validator("topic_method")
    @classmethod
    def validate_topic_method(cls, v):
        """Valida metodo topic extraction."""
        valid = ["tfidf", "llm"]
        if v not in valid:
            raise ValueError(f"Topic method deve essere uno di: {', '.join(valid)}")
        return v


class SimilarityConfig(BaseModel):
    """Configurazione similarity computation."""

    metric: str = Field(default="cosine", description="Metrica similarità (cosine/euclidean)")
    top_k: int = Field(default=10, description="Top-K documenti simili", ge=1, le=100)
    heatmap_sample_size: int = Field(default=100, description="Sample size per heatmap", ge=10)

    @field_validator("metric")
    @classmethod
    def validate_metric(cls, v):
        """Valida metrica similarità."""
        valid = ["cosine", "euclidean"]
        if v not in valid:
            raise ValueError(f"Metrica deve essere uno di: {', '.join(valid)}")
        return v


class VisualizationConfig(BaseModel):
    """Configurazione completa visualization."""

    projection: ProjectionConfig = Field(default_factory=ProjectionConfig)
    clustering: ClusteringConfig = Field(default_factory=ClusteringConfig)
    similarity: SimilarityConfig = Field(default_factory=SimilarityConfig)

    # General settings
    max_documents: int = Field(default=10000, description="Max documenti da visualizzare", ge=100)
    include_text_preview: bool = Field(default=True, description="Includi preview testo")
    preview_length: int = Field(default=200, description="Lunghezza preview", ge=50, le=1000)

    output_dir: Path = Field(
        default=Path("data/visualization"),
        description="Directory output visualization"
    )
