"""
Visualization API endpoints for FastAPI server.

Provides endpoints for:
- Document projection to 2D/3D space
- Cluster analysis and visualization
- Query-document similarity mapping
- Similarity heatmaps

All endpoints support caching for expensive operations.
"""

from pathlib import Path
from typing import Optional, Dict, Any, List, Literal
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
import numpy as np

from ..core.logger import get_logger
from ..core.config import OllamaConfig
from ..visualization.embedding_projector import EmbeddingProjector
from ..visualization.cluster_analyzer import ClusterAnalyzer
from ..visualization.similarity_mapper import SimilarityMapper
from ..visualization.viz_data_generator import VizDataGenerator
from ..visualization.config import VisualizationConfig

logger = get_logger(__name__)

router = APIRouter(prefix="/api/viz", tags=["visualization"])


# ============================================================================
# Request/Response Models
# ============================================================================


class ProjectionRequest(BaseModel):
    """Request for embedding projection."""

    method: Literal["tsne", "umap", "pca"] = Field(default="tsne", description="Projection method")
    n_components: Literal[2, 3] = Field(default=2, description="Target dimensions")
    n_documents: Optional[int] = Field(default=None, description="Sample size (None = all)")
    # Method-specific parameters
    perplexity: Optional[float] = Field(default=30.0, description="t-SNE perplexity")
    n_neighbors: Optional[int] = Field(default=15, description="UMAP n_neighbors")


class ClusterRequest(BaseModel):
    """Request for clustering analysis."""

    method: Literal["kmeans", "dbscan", "auto"] = Field(default="kmeans", description="Clustering method")
    n_clusters: Optional[int] = Field(default=None, description="Number of clusters (None = auto)")
    topic_method: Literal["tfidf", "llm"] = Field(default="tfidf", description="Topic extraction method")
    top_n_terms: int = Field(default=5, description="Number of terms per topic", ge=1, le=20)


class QueryMapRequest(BaseModel):
    """Request for query-document mapping."""

    query: str = Field(description="Query text")
    top_k: int = Field(default=10, description="Number of similar documents", ge=1, le=100)
    include_distribution: bool = Field(default=True, description="Include similarity distribution")


class HeatmapRequest(BaseModel):
    """Request for similarity heatmap."""

    sample_size: int = Field(default=100, description="Sample size for heatmap", ge=10, le=500)


# ============================================================================
# Global State (managed by server initialization)
# ============================================================================


class VisualizationState:
    """Holds visualization components and cached data."""

    def __init__(self):
        self.config = VisualizationConfig()
        self.projector: Optional[EmbeddingProjector] = None
        self.cluster_analyzer: Optional[ClusterAnalyzer] = None
        self.similarity_mapper: Optional[SimilarityMapper] = None
        self.viz_generator: Optional[VizDataGenerator] = None

        # Cached retriever data
        self.embeddings: Optional[np.ndarray] = None
        self.documents: Optional[List[Dict[str, Any]]] = None

        # Cached visualization data
        self.cached_projection: Optional[np.ndarray] = None
        self.cached_clusters: Optional[Dict[str, Any]] = None
        self.cached_topics: Optional[Dict[int, Dict[str, Any]]] = None


viz_state = VisualizationState()


# ============================================================================
# Dependency Functions
# ============================================================================


async def get_viz_state() -> VisualizationState:
    """Get visualization state."""
    return viz_state


async def ensure_initialized(state: VisualizationState = Depends(get_viz_state)):
    """Ensure visualization components are initialized."""
    if state.embeddings is None or state.documents is None:
        raise HTTPException(
            status_code=503,
            detail="Visualization not initialized. Load corpus first via /api/initialize"
        )
    return state


# ============================================================================
# Initialization Endpoint
# ============================================================================


@router.post("/initialize")
async def initialize_visualization(
    corpus_path: str = Query(description="Path to corpus JSONL file"),
    state: VisualizationState = Depends(get_viz_state),
):
    """
    Initialize visualization with corpus data.

    Loads documents and embeddings from corpus file.
    Should be called before other visualization endpoints.

    Args:
        corpus_path: Path to corpus JSONL file

    Returns:
        Initialization status
    """
    try:
        logger.info(f"Initializing visualization with corpus: {corpus_path}")

        # Initialize components
        config = state.config

        state.projector = EmbeddingProjector(
            cache_dir=config.projection.cache_dir if config.projection.cache_enabled else None,
            cache_ttl_hours=config.projection.cache_ttl_hours,
            random_state=config.projection.random_state,
        )

        state.cluster_analyzer = ClusterAnalyzer(
            random_state=config.clustering.random_state,
        )

        state.similarity_mapper = SimilarityMapper(
            metric=config.similarity.metric,
        )

        state.viz_generator = VizDataGenerator(
            max_documents=config.max_documents,
            include_text_preview=config.include_text_preview,
            preview_length=config.preview_length,
        )

        # Load corpus (simplified - in production, use retriever's data)
        import json

        documents = []
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                doc = json.loads(line)
                documents.append(doc)

        # For now, we'll need embeddings from retriever
        # In production, this should be integrated with retriever
        logger.warning("Embeddings should be loaded from retriever. Using placeholder.")

        state.documents = documents
        # state.embeddings = ... # Should come from retriever

        logger.info(f"Visualization initialized with {len(documents)} documents")

        return {
            "status": "initialized",
            "num_documents": len(documents),
            "components": {
                "projector": True,
                "cluster_analyzer": True,
                "similarity_mapper": True,
                "viz_generator": True,
            },
        }

    except Exception as e:
        logger.error(f"Visualization initialization failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Projection Endpoints
# ============================================================================


@router.post("/projection")
async def get_projection(
    request: ProjectionRequest,
    state: VisualizationState = Depends(ensure_initialized),
):
    """
    Project document embeddings to 2D or 3D space.

    Uses caching to avoid recomputation of expensive projections.

    Args:
        request: Projection parameters

    Returns:
        Projection data with coordinates for each document
    """
    try:
        logger.info(f"Computing {request.method} projection to {request.n_components}D")

        embeddings = state.embeddings
        documents = state.documents

        # Sample if requested
        if request.n_documents and request.n_documents < len(documents):
            indices = np.random.choice(len(documents), size=request.n_documents, replace=False)
            embeddings = embeddings[indices]
            documents = [documents[i] for i in indices]

        # Build method kwargs
        method_kwargs = {}
        if request.method == "tsne" and request.perplexity:
            method_kwargs["perplexity"] = request.perplexity
        elif request.method == "umap" and request.n_neighbors:
            method_kwargs["n_neighbors"] = request.n_neighbors

        # Compute projection
        coordinates = state.projector.project(
            embeddings,
            method=request.method,
            n_components=request.n_components,
            **method_kwargs,
        )

        # Cache projection
        state.cached_projection = coordinates

        # Generate visualization data
        scatter_data = state.viz_generator.generate_scatter_plot(
            coordinates,
            documents,
            clusters=state.cached_clusters,
            metadata_fields=["doc_id", "filename", "chapter"],
        )

        # Transform to frontend format
        frontend_response = {
            "documents": [
                {
                    "id": str(point["id"]),
                    "coords": [point["x"], point["y"]] + ([point["z"]] if "z" in point else []),
                    "text": point.get("preview", point.get("text", "")),
                    "metadata": {k: v for k, v in point.items()
                                if k not in ["id", "x", "y", "z", "preview", "cluster", "text"]},
                    "cluster": point.get("cluster", 0)
                }
                for point in scatter_data.get("points", [])
            ],
            "clusters": len(set(p.get("cluster", 0) for p in scatter_data.get("points", []))),
            "method": request.method
        }

        # Add query_point if exists
        if "query_point" in scatter_data:
            qp = scatter_data["query_point"]
            frontend_response["query_point"] = {
                "id": str(qp.get("id", "query")),
                "coords": [qp["x"], qp["y"]] + ([qp["z"]] if "z" in qp else []),
                "text": qp.get("query_text", qp.get("text", "")),
                "cluster": qp.get("cluster"),
                "metadata": {}
            }

        return frontend_response

    except Exception as e:
        logger.error(f"Projection failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/projection/methods")
async def get_projection_methods():
    """
    Get available projection methods and recommended parameters.

    Returns:
        Dict of available methods with descriptions and parameters
    """
    return {
        "methods": {
            "tsne": {
                "name": "t-SNE",
                "description": "t-Distributed Stochastic Neighbor Embedding - great for visualization",
                "parameters": {
                    "perplexity": {
                        "type": "float",
                        "default": 30.0,
                        "range": [5, 50],
                        "description": "Balance between local and global structure",
                    },
                    "n_iter": {
                        "type": "int",
                        "default": 1000,
                        "range": [250, 5000],
                        "description": "Number of optimization iterations",
                    },
                },
                "pros": ["Excellent visualization", "Preserves local structure"],
                "cons": ["Slow on large datasets", "Non-deterministic"],
            },
            "umap": {
                "name": "UMAP",
                "description": "Uniform Manifold Approximation and Projection - faster than t-SNE",
                "parameters": {
                    "n_neighbors": {
                        "type": "int",
                        "default": 15,
                        "range": [2, 100],
                        "description": "Number of neighbors to consider",
                    },
                    "min_dist": {
                        "type": "float",
                        "default": 0.1,
                        "range": [0.0, 0.99],
                        "description": "Minimum distance between points",
                    },
                },
                "pros": ["Fast", "Preserves global + local structure", "Scalable"],
                "cons": ["Requires umap-learn package"],
            },
            "pca": {
                "name": "PCA",
                "description": "Principal Component Analysis - fast linear projection",
                "parameters": {},
                "pros": ["Very fast", "Deterministic", "Interpretable"],
                "cons": ["Linear only", "May not capture complex structure"],
            },
        }
    }


# ============================================================================
# Clustering Endpoints
# ============================================================================


@router.post("/clusters")
async def get_clusters(
    request: ClusterRequest,
    state: VisualizationState = Depends(ensure_initialized),
):
    """
    Perform clustering analysis on documents.

    Args:
        request: Clustering parameters

    Returns:
        Clustering results with cluster assignments and topics
    """
    try:
        logger.info(f"Clustering documents using {request.method}")

        embeddings = state.embeddings
        documents = state.documents

        # Perform clustering
        clusters = state.cluster_analyzer.cluster(
            embeddings,
            documents,
            method=request.method,
            n_clusters=request.n_clusters,
        )

        # Extract topics
        topics = state.cluster_analyzer.extract_topics(
            clusters,
            documents,
            method=request.topic_method,
            top_n=request.top_n_terms,
        )

        # Cache results
        state.cached_clusters = clusters
        state.cached_topics = topics

        # Generate visualization data
        cluster_graph = state.viz_generator.generate_cluster_graph(
            clusters,
            topics,
            documents,
        )

        return {
            "clusters": clusters,
            "topics": topics,
            "visualization": cluster_graph,
        }

    except Exception as e:
        logger.error(f"Clustering failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Query Mapping Endpoints
# ============================================================================


@router.post("/query-map")
async def map_query(
    request: QueryMapRequest,
    state: VisualizationState = Depends(ensure_initialized),
):
    """
    Map query to document embedding space.

    Shows query position and most similar documents.

    Args:
        request: Query mapping parameters

    Returns:
        Query mapping result with position and similar documents
    """
    try:
        logger.info(f"Mapping query to vector space: {request.query[:50]}")

        embeddings = state.embeddings
        documents = state.documents

        # Map query
        query_result = state.similarity_mapper.map_query(
            request.query,
            embeddings,
            documents,
            top_k=request.top_k,
            projected_coords=state.cached_projection,
        )

        # Generate visualization
        query_viz = state.viz_generator.generate_query_visualization(
            query_result,
            include_distribution=request.include_distribution,
        )

        return query_viz

    except Exception as e:
        logger.error(f"Query mapping failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Heatmap Endpoints
# ============================================================================


@router.post("/similarity-heatmap")
async def get_similarity_heatmap(
    request: HeatmapRequest,
    state: VisualizationState = Depends(ensure_initialized),
):
    """
    Generate similarity heatmap for documents.

    Computes pairwise similarities and returns heatmap data.

    Args:
        request: Heatmap parameters

    Returns:
        Heatmap data with similarity matrix
    """
    try:
        logger.info(f"Generating similarity heatmap (sample_size={request.sample_size})")

        embeddings = state.embeddings
        documents = state.documents

        # Compute similarity matrix
        sim_matrix = state.similarity_mapper.compute_similarity_matrix(
            embeddings,
            sample_size=request.sample_size,
        )

        # Generate heatmap data
        heatmap_data = state.viz_generator.generate_similarity_heatmap(
            sim_matrix,
            documents,
            sample_size=request.sample_size,
        )

        return heatmap_data

    except Exception as e:
        logger.error(f"Heatmap generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Export Endpoints
# ============================================================================


@router.post("/export")
async def export_visualization(
    output_dir: str = Query(description="Output directory for visualization files"),
    state: VisualizationState = Depends(ensure_initialized),
):
    """
    Export complete visualization data pack.

    Generates all visualization files:
    - scatter_plot.json
    - cluster_graph.json
    - heatmap.json
    - force_graph.json

    Args:
        output_dir: Output directory path

    Returns:
        Dict of generated file paths
    """
    try:
        logger.info(f"Exporting visualization pack to {output_dir}")

        output_path = Path(output_dir)

        # Generate complete pack
        files = state.viz_generator.generate_complete_visualization_pack(
            coordinates=state.cached_projection,
            embeddings=state.embeddings,
            documents=state.documents,
            clusters=state.cached_clusters or {"labels": [0] * len(state.documents)},
            topics=state.cached_topics or {},
            output_dir=output_path,
        )

        # Convert Path objects to strings
        files_str = {name: str(path) for name, path in files.items()}

        return {
            "status": "exported",
            "output_dir": str(output_path),
            "files": files_str,
        }

    except Exception as e:
        logger.error(f"Export failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Cache Management
# ============================================================================


@router.delete("/cache")
async def clear_cache(
    state: VisualizationState = Depends(get_viz_state),
):
    """
    Clear all cached visualization data.

    Returns:
        Number of cache files deleted
    """
    try:
        count = 0

        if state.projector:
            count += state.projector.clear_cache()

        # Clear in-memory cache
        state.cached_projection = None
        state.cached_clusters = None
        state.cached_topics = None

        logger.info(f"Cleared {count} cached projections")

        return {
            "status": "cleared",
            "files_deleted": count,
        }

    except Exception as e:
        logger.error(f"Cache clearing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
