"""
Embedding projector for dimensionality reduction visualization.

Supports multiple projection methods:
- t-SNE: Great for visualization, preserves local structure
- UMAP: Faster than t-SNE, preserves global + local structure
- PCA: Fast baseline, linear projection

Includes caching to avoid expensive recomputation.
"""

import numpy as np
import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional, Literal, Tuple
from datetime import datetime, timedelta
import hashlib

from sklearn.manifold import TSNE
from sklearn.decomposition import PCA

from ..core.logger import get_logger
from ..core.exceptions import RAGException

logger = get_logger(__name__)

# Optional UMAP support
try:
    from umap import UMAP
    UMAP_AVAILABLE = True
except ImportError:
    UMAP_AVAILABLE = False
    logger.warning("UMAP not available. Install with: pip install umap-learn")


class ProjectionError(RAGException):
    """Raised when projection fails."""
    pass


class EmbeddingProjector:
    """
    Projects high-dimensional embeddings to 2D/3D for visualization.

    Uses caching to avoid expensive recomputation. Cache key is based on:
    - Embeddings hash
    - Projection method and parameters

    Example:
        >>> projector = EmbeddingProjector(cache_dir="data/cache")
        >>> # Project to 2D using t-SNE
        >>> coords_2d = projector.project(
        ...     embeddings,
        ...     method="tsne",
        ...     n_components=2
        ... )
        >>> # Project to 3D using UMAP
        >>> coords_3d = projector.project(
        ...     embeddings,
        ...     method="umap",
        ...     n_components=3
        ... )
    """

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        cache_ttl_hours: int = 24,
        random_state: int = 42,
    ):
        """
        Initialize embedding projector.

        Args:
            cache_dir: Directory for caching projections. None = no caching
            cache_ttl_hours: Cache validity in hours
            random_state: Random seed for reproducibility
        """
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.cache_ttl = timedelta(hours=cache_ttl_hours)
        self.random_state = random_state

        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Projection cache enabled: {self.cache_dir}")

    def project(
        self,
        embeddings: np.ndarray,
        method: Literal["tsne", "umap", "pca"] = "tsne",
        n_components: Literal[2, 3] = 2,
        **method_kwargs,
    ) -> np.ndarray:
        """
        Project embeddings to lower dimensions.

        Args:
            embeddings: High-dimensional embeddings (n_samples, n_features)
            method: Projection method (tsne/umap/pca)
            n_components: Target dimensions (2 or 3)
            **method_kwargs: Additional parameters for projection method

        Returns:
            Projected coordinates (n_samples, n_components)

        Raises:
            ProjectionError: If projection fails
            ValueError: If method not supported

        Example:
            >>> # t-SNE with custom perplexity
            >>> coords = projector.project(
            ...     embeddings,
            ...     method="tsne",
            ...     n_components=2,
            ...     perplexity=50
            ... )
        """
        if embeddings.ndim != 2:
            raise ValueError(f"Embeddings must be 2D array, got {embeddings.ndim}D")

        if n_components not in (2, 3):
            raise ValueError(f"n_components must be 2 or 3, got {n_components}")

        # Check cache
        cache_key = self._compute_cache_key(embeddings, method, n_components, method_kwargs)
        cached = self._load_from_cache(cache_key)
        if cached is not None:
            logger.info(f"Loaded projection from cache: {method}/{n_components}D")
            return cached

        # Perform projection
        logger.info(
            f"Projecting {embeddings.shape[0]} embeddings "
            f"from {embeddings.shape[1]}D to {n_components}D using {method.upper()}"
        )

        try:
            if method == "tsne":
                projected = self._project_tsne(embeddings, n_components, **method_kwargs)
            elif method == "umap":
                projected = self._project_umap(embeddings, n_components, **method_kwargs)
            elif method == "pca":
                projected = self._project_pca(embeddings, n_components, **method_kwargs)
            else:
                raise ValueError(f"Unknown projection method: {method}")

            # Save to cache
            self._save_to_cache(cache_key, projected)

            logger.info(f"Projection complete: {projected.shape}")
            return projected

        except Exception as e:
            raise ProjectionError(f"Projection failed with {method}: {str(e)}") from e

    def _project_tsne(
        self,
        embeddings: np.ndarray,
        n_components: int,
        perplexity: float = 30.0,
        max_iter: int = 1000,
        learning_rate: float = 200.0,
        **kwargs,
    ) -> np.ndarray:
        """
        Project using t-SNE.

        Args:
            embeddings: Input embeddings
            n_components: Target dimensions
            perplexity: Perplexity parameter (5-50 typical)
            max_iter: Number of iterations
            learning_rate: Learning rate
            **kwargs: Additional t-SNE parameters

        Returns:
            Projected coordinates
        """
        # Adjust perplexity if dataset is too small
        n_samples = embeddings.shape[0]
        max_perplexity = (n_samples - 1) / 3
        if perplexity > max_perplexity:
            perplexity = max(5, int(max_perplexity))
            logger.warning(f"Adjusted perplexity to {perplexity} for {n_samples} samples")

        tsne = TSNE(
            n_components=n_components,
            perplexity=perplexity,
            max_iter=max_iter,
            learning_rate=learning_rate,
            random_state=self.random_state,
            **kwargs,
        )

        return tsne.fit_transform(embeddings)

    def _project_umap(
        self,
        embeddings: np.ndarray,
        n_components: int,
        n_neighbors: int = 15,
        min_dist: float = 0.1,
        **kwargs,
    ) -> np.ndarray:
        """
        Project using UMAP.

        Args:
            embeddings: Input embeddings
            n_components: Target dimensions
            n_neighbors: Number of neighbors (5-50 typical)
            min_dist: Minimum distance between points (0.0-0.99)
            **kwargs: Additional UMAP parameters

        Returns:
            Projected coordinates

        Raises:
            ProjectionError: If UMAP not installed
        """
        if not UMAP_AVAILABLE:
            raise ProjectionError(
                "UMAP not available. Install with: pip install umap-learn"
            )

        # Adjust n_neighbors if dataset is too small
        n_samples = embeddings.shape[0]
        if n_neighbors >= n_samples:
            n_neighbors = max(2, n_samples - 1)
            logger.warning(f"Adjusted n_neighbors to {n_neighbors} for {n_samples} samples")

        umap = UMAP(
            n_components=n_components,
            n_neighbors=n_neighbors,
            min_dist=min_dist,
            random_state=self.random_state,
            **kwargs,
        )

        return umap.fit_transform(embeddings)

    def _project_pca(
        self,
        embeddings: np.ndarray,
        n_components: int,
        **kwargs,
    ) -> np.ndarray:
        """
        Project using PCA (fast baseline).

        Args:
            embeddings: Input embeddings
            n_components: Target dimensions
            **kwargs: Additional PCA parameters

        Returns:
            Projected coordinates
        """
        pca = PCA(
            n_components=n_components,
            random_state=self.random_state,
            **kwargs,
        )

        projected = pca.fit_transform(embeddings)

        # Log explained variance
        explained_var = pca.explained_variance_ratio_.sum()
        logger.info(f"PCA explained variance: {explained_var:.2%}")

        return projected

    def _compute_cache_key(
        self,
        embeddings: np.ndarray,
        method: str,
        n_components: int,
        method_kwargs: Dict[str, Any],
    ) -> str:
        """
        Compute cache key for projection.

        Cache key includes:
        - Hash of embeddings
        - Method and parameters

        Args:
            embeddings: Input embeddings
            method: Projection method
            n_components: Target dimensions
            method_kwargs: Method parameters

        Returns:
            Cache key string
        """
        # Hash embeddings (sample if large)
        if embeddings.shape[0] > 1000:
            # Sample 100 rows for hashing
            sample_indices = np.linspace(0, embeddings.shape[0] - 1, 100, dtype=int)
            sample = embeddings[sample_indices]
        else:
            sample = embeddings

        emb_hash = hashlib.md5(sample.tobytes()).hexdigest()[:16]

        # Create parameter string
        param_str = f"{method}_{n_components}d"
        for key, value in sorted(method_kwargs.items()):
            param_str += f"_{key}={value}"

        cache_key = f"{emb_hash}_{param_str}"
        return cache_key

    def _load_from_cache(self, cache_key: str) -> Optional[np.ndarray]:
        """
        Load projection from cache.

        Args:
            cache_key: Cache key

        Returns:
            Cached projection or None if not found/expired
        """
        if not self.cache_dir:
            return None

        cache_file = self.cache_dir / f"{cache_key}.pkl"

        if not cache_file.exists():
            return None

        # Check if expired
        mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
        if datetime.now() - mtime > self.cache_ttl:
            logger.debug(f"Cache expired: {cache_key}")
            cache_file.unlink()
            return None

        try:
            with open(cache_file, "rb") as f:
                projected = pickle.load(f)
            return projected
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
            return None

    def _save_to_cache(self, cache_key: str, projected: np.ndarray) -> None:
        """
        Save projection to cache.

        Args:
            cache_key: Cache key
            projected: Projected coordinates
        """
        if not self.cache_dir:
            return

        cache_file = self.cache_dir / f"{cache_key}.pkl"

        try:
            with open(cache_file, "wb") as f:
                pickle.dump(projected, f)
            logger.debug(f"Saved projection to cache: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")

    def clear_cache(self) -> int:
        """
        Clear all cached projections.

        Returns:
            Number of cache files deleted
        """
        if not self.cache_dir:
            return 0

        count = 0
        for cache_file in self.cache_dir.glob("*.pkl"):
            cache_file.unlink()
            count += 1

        logger.info(f"Cleared {count} cached projections")
        return count

    def get_recommended_method(
        self,
        n_samples: int,
        n_features: int,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Get recommended projection method based on data size.

        Args:
            n_samples: Number of samples
            n_features: Number of features

        Returns:
            Tuple of (method, default_params)

        Example:
            >>> method, params = projector.get_recommended_method(5000, 768)
            >>> coords = projector.project(embeddings, method=method, **params)
        """
        # Small datasets: t-SNE with good defaults
        if n_samples < 1000:
            return "tsne", {"perplexity": min(30, n_samples // 3)}

        # Medium datasets: UMAP if available, else PCA
        elif n_samples < 10000:
            if UMAP_AVAILABLE:
                return "umap", {"n_neighbors": 15, "min_dist": 0.1}
            else:
                return "pca", {}

        # Large datasets: PCA (fast) or UMAP with adjusted params
        else:
            if UMAP_AVAILABLE:
                return "umap", {"n_neighbors": 30, "min_dist": 0.0}
            else:
                return "pca", {}
