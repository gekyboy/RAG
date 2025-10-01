"""
Cluster analyzer for document clustering and topic extraction.

Supports:
- K-means clustering (fixed number of clusters)
- DBSCAN clustering (automatic cluster detection)
- Topic extraction using TF-IDF or LLM
- Cluster quality metrics
- Outlier detection
"""

import numpy as np
from typing import List, Dict, Any, Optional, Literal, Tuple
from collections import Counter, defaultdict
from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import silhouette_score, davies_bouldin_score
from sklearn.feature_extraction.text import TfidfVectorizer

from ..core.logger import get_logger
from ..core.ollama_client import OllamaClient
from ..core.config import OllamaConfig
from ..core.exceptions import RAGException

logger = get_logger(__name__)


class ClusteringError(RAGException):
    """Raised when clustering fails."""
    pass


class ClusterAnalyzer:
    """
    Analyzes document clusters in embedding space.

    Performs automatic clustering and extracts topics/themes for each cluster.

    Example:
        >>> analyzer = ClusterAnalyzer()
        >>> # Automatic clustering with K-means
        >>> clusters = analyzer.cluster(
        ...     embeddings,
        ...     documents,
        ...     method="kmeans",
        ...     n_clusters=5
        ... )
        >>> # Extract topics for each cluster
        >>> topics = analyzer.extract_topics(clusters, use_llm=True)
    """

    def __init__(
        self,
        ollama_config: Optional[OllamaConfig] = None,
        random_state: int = 42,
    ):
        """
        Initialize cluster analyzer.

        Args:
            ollama_config: Ollama config for LLM-based topic extraction
            random_state: Random seed for reproducibility
        """
        self.ollama_client = OllamaClient(ollama_config) if ollama_config else None
        self.random_state = random_state

    def cluster(
        self,
        embeddings: np.ndarray,
        documents: List[Dict[str, Any]],
        method: Literal["kmeans", "dbscan", "auto"] = "auto",
        n_clusters: Optional[int] = None,
        **method_kwargs,
    ) -> Dict[str, Any]:
        """
        Cluster documents based on embeddings.

        Args:
            embeddings: Document embeddings (n_samples, n_features)
            documents: Document metadata (must match embeddings order)
            method: Clustering method (kmeans/dbscan/auto)
            n_clusters: Number of clusters for kmeans (auto-detect if None)
            **method_kwargs: Additional parameters for clustering method

        Returns:
            Dict with:
                - labels: Cluster assignments (n_samples,)
                - n_clusters: Number of clusters found
                - cluster_sizes: Size of each cluster
                - cluster_centers: Cluster centroids (if applicable)
                - outliers: List of outlier document indices
                - metrics: Quality metrics
                - method: Method used

        Raises:
            ClusteringError: If clustering fails
            ValueError: If inputs invalid

        Example:
            >>> clusters = analyzer.cluster(
            ...     embeddings,
            ...     documents,
            ...     method="kmeans",
            ...     n_clusters=8
            ... )
            >>> print(f"Found {clusters['n_clusters']} clusters")
        """
        if embeddings.shape[0] != len(documents):
            raise ValueError(
                f"Embeddings ({embeddings.shape[0]}) and documents ({len(documents)}) "
                "count mismatch"
            )

        n_samples = embeddings.shape[0]

        # Auto-select method
        if method == "auto":
            method = self._select_clustering_method(n_samples, n_clusters)
            logger.info(f"Auto-selected clustering method: {method}")

        # Perform clustering
        try:
            if method == "kmeans":
                labels, centers = self._cluster_kmeans(
                    embeddings, n_clusters, **method_kwargs
                )
            elif method == "dbscan":
                labels, centers = self._cluster_dbscan(embeddings, **method_kwargs)
            else:
                raise ValueError(f"Unknown clustering method: {method}")

            # Compute statistics
            unique_labels = np.unique(labels[labels >= 0])  # Exclude outliers (-1)
            n_clusters_found = len(unique_labels)
            cluster_sizes = Counter(labels[labels >= 0])

            # Find outliers
            outliers = np.where(labels == -1)[0].tolist()

            # Compute quality metrics
            metrics = self._compute_metrics(embeddings, labels)

            result = {
                "labels": labels.tolist(),
                "n_clusters": n_clusters_found,
                "cluster_sizes": dict(cluster_sizes),
                "cluster_centers": centers.tolist() if centers is not None else None,
                "outliers": outliers,
                "metrics": metrics,
                "method": method,
            }

            logger.info(
                f"Clustering complete: {n_clusters_found} clusters, "
                f"{len(outliers)} outliers, "
                f"silhouette={metrics.get('silhouette_score', 'N/A'):.3f}"
            )

            return result

        except Exception as e:
            raise ClusteringError(f"Clustering failed with {method}: {str(e)}") from e

    def _cluster_kmeans(
        self,
        embeddings: np.ndarray,
        n_clusters: Optional[int] = None,
        **kwargs,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Cluster using K-means.

        Args:
            embeddings: Input embeddings
            n_clusters: Number of clusters (auto-detect if None)
            **kwargs: Additional K-means parameters

        Returns:
            Tuple of (labels, cluster_centers)
        """
        n_samples = embeddings.shape[0]

        # Auto-detect optimal number of clusters
        if n_clusters is None:
            n_clusters = self._estimate_n_clusters(embeddings)
            logger.info(f"Auto-detected optimal clusters: {n_clusters}")

        # Ensure valid n_clusters
        n_clusters = max(2, min(n_clusters, n_samples - 1))

        kmeans = KMeans(
            n_clusters=n_clusters,
            random_state=self.random_state,
            n_init=10,
            **kwargs,
        )

        labels = kmeans.fit_predict(embeddings)
        centers = kmeans.cluster_centers_

        return labels, centers

    def _cluster_dbscan(
        self,
        embeddings: np.ndarray,
        eps: float = 0.5,
        min_samples: int = 5,
        **kwargs,
    ) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Cluster using DBSCAN (density-based).

        Args:
            embeddings: Input embeddings
            eps: Maximum distance between samples
            min_samples: Minimum samples in neighborhood
            **kwargs: Additional DBSCAN parameters

        Returns:
            Tuple of (labels, None) - DBSCAN doesn't compute centers
        """
        dbscan = DBSCAN(
            eps=eps,
            min_samples=min_samples,
            **kwargs,
        )

        labels = dbscan.fit_predict(embeddings)

        return labels, None

    def _estimate_n_clusters(
        self,
        embeddings: np.ndarray,
        max_clusters: int = 20,
    ) -> int:
        """
        Estimate optimal number of clusters using elbow method.

        Args:
            embeddings: Input embeddings
            max_clusters: Maximum clusters to try

        Returns:
            Estimated optimal number of clusters
        """
        n_samples = embeddings.shape[0]
        max_k = min(max_clusters, n_samples // 2)

        if max_k < 2:
            return 2

        # Try different k values
        inertias = []
        k_range = range(2, max_k + 1)

        for k in k_range:
            kmeans = KMeans(n_clusters=k, random_state=self.random_state, n_init=5)
            kmeans.fit(embeddings)
            inertias.append(kmeans.inertia_)

        # Find elbow using simple heuristic
        # Calculate rate of change
        if len(inertias) < 3:
            return 2

        diffs = np.diff(inertias)
        diffs2 = np.diff(diffs)

        # Find point with maximum second derivative (elbow)
        elbow_idx = np.argmax(np.abs(diffs2)) + 2  # +2 because of double diff

        optimal_k = list(k_range)[min(elbow_idx, len(k_range) - 1)]

        return optimal_k

    def _compute_metrics(
        self,
        embeddings: np.ndarray,
        labels: np.ndarray,
    ) -> Dict[str, float]:
        """
        Compute clustering quality metrics.

        Args:
            embeddings: Input embeddings
            labels: Cluster assignments

        Returns:
            Dict of metrics
        """
        metrics = {}

        # Exclude outliers for metric computation
        mask = labels >= 0
        if mask.sum() < 2:
            return metrics

        embeddings_clean = embeddings[mask]
        labels_clean = labels[mask]

        # Need at least 2 clusters
        if len(np.unique(labels_clean)) < 2:
            return metrics

        try:
            # Silhouette score (-1 to 1, higher is better)
            silhouette = silhouette_score(embeddings_clean, labels_clean)
            metrics["silhouette_score"] = float(silhouette)
        except Exception as e:
            logger.warning(f"Failed to compute silhouette score: {e}")

        try:
            # Davies-Bouldin index (lower is better)
            db_score = davies_bouldin_score(embeddings_clean, labels_clean)
            metrics["davies_bouldin_score"] = float(db_score)
        except Exception as e:
            logger.warning(f"Failed to compute Davies-Bouldin score: {e}")

        return metrics

    def _select_clustering_method(
        self,
        n_samples: int,
        n_clusters: Optional[int],
    ) -> str:
        """
        Select clustering method based on data characteristics.

        Args:
            n_samples: Number of samples
            n_clusters: Desired number of clusters (None = unknown)

        Returns:
            Recommended method name
        """
        # If specific n_clusters requested, use K-means
        if n_clusters is not None:
            return "kmeans"

        # Small datasets: K-means with auto-detection
        if n_samples < 1000:
            return "kmeans"

        # Medium to large: K-means (DBSCAN can be slow)
        return "kmeans"

    def extract_topics(
        self,
        clusters: Dict[str, Any],
        documents: List[Dict[str, Any]],
        method: Literal["tfidf", "llm"] = "tfidf",
        top_n: int = 5,
    ) -> Dict[int, Dict[str, Any]]:
        """
        Extract topics/themes for each cluster.

        Args:
            clusters: Clustering result from cluster()
            documents: Document metadata
            method: Topic extraction method (tfidf/llm)
            top_n: Number of top terms/topics per cluster

        Returns:
            Dict mapping cluster_id to topic info:
                - terms: Top terms for this cluster
                - description: Human-readable description (if LLM)
                - size: Number of documents in cluster
                - representative_docs: Sample document IDs

        Example:
            >>> topics = analyzer.extract_topics(
            ...     clusters,
            ...     documents,
            ...     method="llm",
            ...     top_n=5
            ... )
            >>> for cluster_id, info in topics.items():
            ...     print(f"Cluster {cluster_id}: {info['description']}")
        """
        labels = np.array(clusters["labels"])
        cluster_ids = np.unique(labels[labels >= 0])

        topics = {}

        for cluster_id in cluster_ids:
            # Get documents in this cluster
            cluster_mask = labels == cluster_id
            cluster_docs = [doc for i, doc in enumerate(documents) if cluster_mask[i]]

            if not cluster_docs:
                continue

            # Extract topics
            if method == "tfidf":
                topic_info = self._extract_topics_tfidf(cluster_docs, top_n)
            elif method == "llm":
                topic_info = self._extract_topics_llm(cluster_docs, top_n)
            else:
                raise ValueError(f"Unknown topic extraction method: {method}")

            # Add cluster metadata
            topic_info["size"] = len(cluster_docs)
            topic_info["cluster_id"] = int(cluster_id)

            # Sample representative documents
            sample_size = min(3, len(cluster_docs))
            topic_info["representative_docs"] = [
                doc.get("doc_id", f"doc_{i}")
                for i, doc in enumerate(cluster_docs[:sample_size])
            ]

            topics[int(cluster_id)] = topic_info

        logger.info(f"Extracted topics for {len(topics)} clusters using {method}")
        return topics

    def _extract_topics_tfidf(
        self,
        cluster_docs: List[Dict[str, Any]],
        top_n: int,
    ) -> Dict[str, Any]:
        """
        Extract topics using TF-IDF.

        Args:
            cluster_docs: Documents in cluster
            top_n: Number of top terms

        Returns:
            Topic info with terms and scores
        """
        texts = [doc.get("text", "") for doc in cluster_docs]

        if not any(texts):
            return {"terms": [], "scores": [], "method": "tfidf"}

        # Compute TF-IDF
        vectorizer = TfidfVectorizer(
            max_features=100,
            stop_words="english",
            ngram_range=(1, 2),
        )

        try:
            tfidf_matrix = vectorizer.fit_transform(texts)
            feature_names = vectorizer.get_feature_names_out()

            # Average TF-IDF scores across documents
            avg_scores = np.asarray(tfidf_matrix.mean(axis=0)).flatten()

            # Get top terms
            top_indices = np.argsort(avg_scores)[::-1][:top_n]
            top_terms = [feature_names[i] for i in top_indices]
            top_scores = [float(avg_scores[i]) for i in top_indices]

            return {
                "terms": top_terms,
                "scores": top_scores,
                "method": "tfidf",
            }

        except Exception as e:
            logger.warning(f"TF-IDF extraction failed: {e}")
            return {"terms": [], "scores": [], "method": "tfidf"}

    def _extract_topics_llm(
        self,
        cluster_docs: List[Dict[str, Any]],
        top_n: int,
    ) -> Dict[str, Any]:
        """
        Extract topics using LLM.

        Args:
            cluster_docs: Documents in cluster
            top_n: Number of top topics

        Returns:
            Topic info with description and themes
        """
        if not self.ollama_client:
            logger.warning("LLM topic extraction requested but no Ollama client available")
            return self._extract_topics_tfidf(cluster_docs, top_n)

        # Sample documents for analysis (avoid token limits)
        sample_size = min(5, len(cluster_docs))
        sample_docs = cluster_docs[:sample_size]

        # Build prompt
        texts = [doc.get("text", "")[:500] for doc in sample_docs]  # Limit length
        texts_str = "\n\n---\n\n".join(f"Document {i+1}:\n{text}" for i, text in enumerate(texts))

        prompt = f"""Analyze these {len(sample_docs)} documents from a cluster and identify their common themes.

{texts_str}

Provide:
1. A brief description (1-2 sentences) of what this cluster is about
2. Top {top_n} key themes or topics

Format your response as:
DESCRIPTION: <description>
THEMES: <theme1>, <theme2>, ..., <theme{top_n}>
"""

        try:
            response = self.ollama_client.generate(
                prompt=prompt,
                temperature=0.3,
            )

            # Parse response
            description = ""
            themes = []

            for line in response.split("\n"):
                if line.startswith("DESCRIPTION:"):
                    description = line.replace("DESCRIPTION:", "").strip()
                elif line.startswith("THEMES:"):
                    themes_str = line.replace("THEMES:", "").strip()
                    themes = [t.strip() for t in themes_str.split(",")][:top_n]

            return {
                "description": description,
                "themes": themes,
                "method": "llm",
            }

        except Exception as e:
            logger.warning(f"LLM topic extraction failed: {e}")
            return self._extract_topics_tfidf(cluster_docs, top_n)

    def detect_outliers(
        self,
        embeddings: np.ndarray,
        labels: np.ndarray,
        threshold: float = 2.0,
    ) -> List[int]:
        """
        Detect outlier documents within clusters.

        Uses distance from cluster center to identify outliers.

        Args:
            embeddings: Document embeddings
            labels: Cluster assignments
            threshold: Standard deviations from mean to consider outlier

        Returns:
            List of outlier document indices

        Example:
            >>> outliers = analyzer.detect_outliers(embeddings, labels, threshold=2.5)
            >>> print(f"Found {len(outliers)} outlier documents")
        """
        outliers = []

        for cluster_id in np.unique(labels):
            if cluster_id == -1:  # Skip noise cluster
                continue

            cluster_mask = labels == cluster_id
            cluster_embeddings = embeddings[cluster_mask]
            cluster_indices = np.where(cluster_mask)[0]

            if len(cluster_embeddings) < 3:  # Skip small clusters
                continue

            # Compute cluster center
            center = cluster_embeddings.mean(axis=0)

            # Compute distances to center
            distances = np.linalg.norm(cluster_embeddings - center, axis=1)

            # Find outliers (> threshold * std from mean)
            mean_dist = distances.mean()
            std_dist = distances.std()

            outlier_mask = distances > (mean_dist + threshold * std_dist)
            cluster_outliers = cluster_indices[outlier_mask]

            outliers.extend(cluster_outliers.tolist())

        return outliers
