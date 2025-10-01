"""
Similarity mapper for query-document similarity visualization.

Maps queries to document embedding space and visualizes:
- Query position in 2D/3D space
- Most similar documents
- Similarity heatmaps
- Distance distributions
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from scipy.spatial.distance import cosine, euclidean
from sklearn.metrics.pairwise import cosine_similarity

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig
from ..core.exceptions import RAGException

logger = get_logger(__name__)


class SimilarityError(RAGException):
    """Raised when similarity computation fails."""
    pass


class SimilarityMapper:
    """
    Maps queries to document embedding space and computes similarities.

    Supports:
    - Query vector projection to document space
    - Top-N most similar documents
    - Similarity score computation (cosine, euclidean)
    - Similarity matrix/heatmap generation

    Example:
        >>> mapper = SimilarityMapper(ollama_config)
        >>> # Map query to document space
        >>> result = mapper.map_query(
        ...     query="How to use SpaghettiChart?",
        ...     doc_embeddings=embeddings,
        ...     documents=documents,
        ...     top_k=10
        ... )
        >>> print(f"Query position: {result['query_coords']}")
        >>> print(f"Top match: {result['similar_docs'][0]}")
    """

    def __init__(
        self,
        ollama_config: Optional[OllamaConfig] = None,
        metric: str = "cosine",
    ):
        """
        Initialize similarity mapper.

        Args:
            ollama_config: Ollama config for embedding queries
            metric: Distance metric (cosine/euclidean)
        """
        self.ollama_client = OllamaClient(ollama_config) if ollama_config else None
        self.metric = metric

        if metric not in ["cosine", "euclidean"]:
            raise ValueError(f"Unknown metric: {metric}. Use 'cosine' or 'euclidean'")

    def map_query(
        self,
        query: str,
        doc_embeddings: np.ndarray,
        documents: List[Dict[str, Any]],
        top_k: int = 10,
        projected_coords: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """
        Map query to document space and find similar documents.

        Args:
            query: Query text
            doc_embeddings: Document embeddings (n_docs, n_features)
            documents: Document metadata
            top_k: Number of similar documents to return
            projected_coords: Optional 2D/3D document coordinates for visualization

        Returns:
            Dict with:
                - query_embedding: Query embedding vector
                - query_coords: Query position in 2D/3D (if projected_coords provided)
                - similar_docs: Top-K similar documents with scores
                - similarity_distribution: Statistics about similarities
                - metric: Distance metric used

        Raises:
            SimilarityError: If mapping fails

        Example:
            >>> result = mapper.map_query(
            ...     "SpaghettiChart analysis",
            ...     embeddings,
            ...     documents,
            ...     top_k=5,
            ...     projected_coords=coords_2d
            ... )
            >>> # Visualize query at result['query_coords']
            >>> # Show similar docs from result['similar_docs']
        """
        if not self.ollama_client:
            raise SimilarityError("Ollama client required for query embedding")

        if doc_embeddings.shape[0] != len(documents):
            raise ValueError(
                f"Embeddings ({doc_embeddings.shape[0]}) and documents ({len(documents)}) "
                "count mismatch"
            )

        try:
            # Embed query
            logger.debug(f"Embedding query: {query[:50]}...")
            query_embedding = self.ollama_client.embed([query])[0]
            query_embedding = np.array(query_embedding, dtype=np.float32)

            # Normalize for cosine similarity
            if self.metric == "cosine":
                query_embedding = query_embedding / np.linalg.norm(query_embedding)

            # Compute similarities
            similarities = self._compute_similarities(query_embedding, doc_embeddings)

            # Get top-K similar documents
            top_indices = np.argsort(similarities)[::-1][:top_k]
            similar_docs = []

            for idx in top_indices:
                doc = documents[idx].copy()
                doc["similarity_score"] = float(similarities[idx])
                doc["rank"] = len(similar_docs) + 1

                if projected_coords is not None:
                    doc["coords"] = projected_coords[idx].tolist()

                similar_docs.append(doc)

            # Project query to 2D/3D if document projections provided
            query_coords = None
            if projected_coords is not None:
                query_coords = self._project_query(
                    query_embedding,
                    doc_embeddings,
                    projected_coords,
                    top_indices[:5],  # Use top-5 for projection
                )

            # Compute similarity statistics
            sim_stats = {
                "mean": float(similarities.mean()),
                "std": float(similarities.std()),
                "min": float(similarities.min()),
                "max": float(similarities.max()),
                "median": float(np.median(similarities)),
            }

            result = {
                "query": query,
                "query_embedding": query_embedding.tolist(),
                "query_coords": query_coords.tolist() if query_coords is not None else None,
                "similar_docs": similar_docs,
                "similarity_distribution": sim_stats,
                "metric": self.metric,
            }

            logger.info(
                f"Query mapped: top similarity={similarities[top_indices[0]]:.3f}, "
                f"mean={sim_stats['mean']:.3f}"
            )

            return result

        except Exception as e:
            raise SimilarityError(f"Query mapping failed: {str(e)}") from e

    def _compute_similarities(
        self,
        query_embedding: np.ndarray,
        doc_embeddings: np.ndarray,
    ) -> np.ndarray:
        """
        Compute similarity scores between query and documents.

        Args:
            query_embedding: Query embedding (n_features,)
            doc_embeddings: Document embeddings (n_docs, n_features)

        Returns:
            Similarity scores (n_docs,)
        """
        if self.metric == "cosine":
            # Cosine similarity (higher = more similar)
            # Normalize documents
            norms = np.linalg.norm(doc_embeddings, axis=1, keepdims=True)
            doc_embeddings_norm = doc_embeddings / np.where(norms == 0, 1, norms)

            similarities = np.dot(doc_embeddings_norm, query_embedding)

        elif self.metric == "euclidean":
            # Euclidean distance (convert to similarity: lower distance = higher similarity)
            distances = np.linalg.norm(doc_embeddings - query_embedding, axis=1)
            # Convert to similarity (0-1 range)
            max_dist = distances.max()
            similarities = 1.0 - (distances / max_dist if max_dist > 0 else distances)

        return similarities

    def _project_query(
        self,
        query_embedding: np.ndarray,
        doc_embeddings: np.ndarray,
        projected_coords: np.ndarray,
        nearest_indices: np.ndarray,
    ) -> np.ndarray:
        """
        Project query to 2D/3D space using nearest neighbors.

        Uses weighted average of nearest document positions.

        Args:
            query_embedding: Query embedding
            doc_embeddings: Document embeddings
            projected_coords: 2D/3D document coordinates
            nearest_indices: Indices of nearest documents

        Returns:
            Projected query coordinates
        """
        # Get embeddings and coords of nearest neighbors
        nearest_embeddings = doc_embeddings[nearest_indices]
        nearest_coords = projected_coords[nearest_indices]

        # Compute weights based on similarity
        if self.metric == "cosine":
            similarities = np.dot(nearest_embeddings, query_embedding)
        else:
            distances = np.linalg.norm(nearest_embeddings - query_embedding, axis=1)
            similarities = 1.0 / (1.0 + distances)

        # Normalize weights
        weights = similarities / similarities.sum()

        # Weighted average of coordinates
        query_coords = np.average(nearest_coords, axis=0, weights=weights)

        return query_coords

    def compute_similarity_matrix(
        self,
        embeddings: np.ndarray,
        sample_size: Optional[int] = None,
    ) -> np.ndarray:
        """
        Compute pairwise similarity matrix for documents.

        Args:
            embeddings: Document embeddings (n_docs, n_features)
            sample_size: Subsample to this size (None = use all)

        Returns:
            Similarity matrix (n_docs, n_docs) or (sample_size, sample_size)

        Example:
            >>> # Compute similarity matrix for heatmap
            >>> sim_matrix = mapper.compute_similarity_matrix(
            ...     embeddings,
            ...     sample_size=100  # Sample 100 docs for visualization
            ... )
            >>> # Use sim_matrix for heatmap visualization
        """
        # Subsample if requested
        if sample_size is not None and sample_size < embeddings.shape[0]:
            indices = np.random.choice(
                embeddings.shape[0],
                size=sample_size,
                replace=False,
            )
            embeddings = embeddings[indices]

        logger.info(f"Computing {embeddings.shape[0]}x{embeddings.shape[0]} similarity matrix")

        if self.metric == "cosine":
            # Use sklearn for efficient computation
            sim_matrix = cosine_similarity(embeddings)
        else:
            # Euclidean distance matrix
            n = embeddings.shape[0]
            sim_matrix = np.zeros((n, n))

            for i in range(n):
                distances = np.linalg.norm(embeddings - embeddings[i], axis=1)
                max_dist = distances.max()
                sim_matrix[i] = 1.0 - (distances / max_dist if max_dist > 0 else distances)

        return sim_matrix

    def analyze_similarity_distribution(
        self,
        query_embedding: np.ndarray,
        doc_embeddings: np.ndarray,
        bins: int = 20,
    ) -> Dict[str, Any]:
        """
        Analyze distribution of similarities between query and documents.

        Args:
            query_embedding: Query embedding
            doc_embeddings: Document embeddings
            bins: Number of histogram bins

        Returns:
            Dict with:
                - histogram: Bin counts
                - bin_edges: Bin edge values
                - statistics: Mean, std, percentiles

        Example:
            >>> dist = mapper.analyze_similarity_distribution(
            ...     query_emb,
            ...     doc_embs,
            ...     bins=20
            ... )
            >>> # Plot histogram: dist['histogram'] vs dist['bin_edges']
        """
        similarities = self._compute_similarities(query_embedding, doc_embeddings)

        # Compute histogram
        hist, bin_edges = np.histogram(similarities, bins=bins)

        # Compute statistics
        stats = {
            "mean": float(similarities.mean()),
            "std": float(similarities.std()),
            "min": float(similarities.min()),
            "max": float(similarities.max()),
            "median": float(np.median(similarities)),
            "q25": float(np.percentile(similarities, 25)),
            "q75": float(np.percentile(similarities, 75)),
        }

        return {
            "histogram": hist.tolist(),
            "bin_edges": bin_edges.tolist(),
            "statistics": stats,
        }

    def find_similar_pairs(
        self,
        embeddings: np.ndarray,
        documents: List[Dict[str, Any]],
        threshold: float = 0.9,
        max_pairs: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        Find pairs of highly similar documents.

        Useful for detecting duplicates or near-duplicates.

        Args:
            embeddings: Document embeddings
            documents: Document metadata
            threshold: Minimum similarity to consider (0-1)
            max_pairs: Maximum pairs to return

        Returns:
            List of similar pairs with:
                - doc1: First document
                - doc2: Second document
                - similarity: Similarity score

        Example:
            >>> # Find near-duplicate documents
            >>> pairs = mapper.find_similar_pairs(
            ...     embeddings,
            ...     documents,
            ...     threshold=0.95,
            ...     max_pairs=50
            ... )
            >>> for pair in pairs:
            ...     print(f"{pair['doc1']['doc_id']} ≈ {pair['doc2']['doc_id']}")
        """
        logger.info(f"Finding similar pairs (threshold={threshold})")

        if self.metric == "cosine":
            sim_matrix = cosine_similarity(embeddings)
        else:
            # Compute euclidean similarity matrix
            n = embeddings.shape[0]
            sim_matrix = np.zeros((n, n))
            for i in range(n):
                distances = np.linalg.norm(embeddings - embeddings[i], axis=1)
                max_dist = distances.max()
                sim_matrix[i] = 1.0 - (distances / max_dist if max_dist > 0 else distances)

        # Find pairs above threshold (excluding diagonal)
        pairs = []
        n = sim_matrix.shape[0]

        for i in range(n):
            for j in range(i + 1, n):  # Upper triangle only
                if sim_matrix[i, j] >= threshold:
                    pairs.append({
                        "doc1": documents[i].copy(),
                        "doc2": documents[j].copy(),
                        "similarity": float(sim_matrix[i, j]),
                    })

                if len(pairs) >= max_pairs:
                    break

            if len(pairs) >= max_pairs:
                break

        # Sort by similarity (descending)
        pairs.sort(key=lambda x: x["similarity"], reverse=True)

        logger.info(f"Found {len(pairs)} similar pairs")
        return pairs

    def get_nearest_neighbors(
        self,
        doc_index: int,
        embeddings: np.ndarray,
        documents: List[Dict[str, Any]],
        k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Get K nearest neighbors for a specific document.

        Args:
            doc_index: Index of target document
            embeddings: Document embeddings
            documents: Document metadata
            k: Number of neighbors

        Returns:
            List of K nearest neighbors with similarity scores

        Example:
            >>> # Find similar documents to doc #42
            >>> neighbors = mapper.get_nearest_neighbors(
            ...     doc_index=42,
            ...     embeddings=embeddings,
            ...     documents=documents,
            ...     k=5
            ... )
        """
        doc_embedding = embeddings[doc_index]
        similarities = self._compute_similarities(doc_embedding, embeddings)

        # Exclude the document itself
        similarities[doc_index] = -np.inf

        # Get top-K
        top_indices = np.argsort(similarities)[::-1][:k]

        neighbors = []
        for idx in top_indices:
            neighbor = documents[idx].copy()
            neighbor["similarity_score"] = float(similarities[idx])
            neighbor["distance_rank"] = len(neighbors) + 1
            neighbors.append(neighbor)

        return neighbors
