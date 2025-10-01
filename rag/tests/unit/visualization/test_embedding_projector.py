"""
Unit tests for EmbeddingProjector.

Tests projection methods (t-SNE, PCA, UMAP), caching, and recommendations.
"""

import pytest
import numpy as np
from pathlib import Path
import tempfile
import shutil

from rag.visualization.embedding_projector import EmbeddingProjector, ProjectionError


@pytest.fixture
def sample_embeddings():
    """Create sample embeddings for testing."""
    np.random.seed(42)
    # Create 100 embeddings in 768 dimensions
    return np.random.randn(100, 768).astype(np.float32)


@pytest.fixture
def small_embeddings():
    """Create small embeddings for testing."""
    np.random.seed(42)
    # Create 20 embeddings in 50 dimensions
    return np.random.randn(20, 50).astype(np.float32)


@pytest.fixture
def projector_with_cache():
    """Create projector with temporary cache directory."""
    cache_dir = Path(tempfile.mkdtemp())
    projector = EmbeddingProjector(
        cache_dir=cache_dir,
        cache_ttl_hours=1,
        random_state=42,
    )
    yield projector
    # Cleanup
    if cache_dir.exists():
        shutil.rmtree(cache_dir)


@pytest.fixture
def projector_no_cache():
    """Create projector without caching."""
    return EmbeddingProjector(cache_dir=None, random_state=42)


class TestProjection:
    """Test projection methods."""

    def test_tsne_2d_projection(self, projector_no_cache, sample_embeddings):
        """Test t-SNE 2D projection."""
        projected = projector_no_cache.project(
            sample_embeddings,
            method="tsne",
            n_components=2,
        )

        assert projected.shape == (100, 2)
        assert projected.dtype == np.float64  # sklearn default

    def test_tsne_3d_projection(self, projector_no_cache, sample_embeddings):
        """Test t-SNE 3D projection."""
        projected = projector_no_cache.project(
            sample_embeddings,
            method="tsne",
            n_components=3,
        )

        assert projected.shape == (100, 3)

    def test_pca_2d_projection(self, projector_no_cache, sample_embeddings):
        """Test PCA 2D projection."""
        projected = projector_no_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        assert projected.shape == (100, 2)

    def test_pca_3d_projection(self, projector_no_cache, sample_embeddings):
        """Test PCA 3D projection."""
        projected = projector_no_cache.project(
            sample_embeddings,
            method="pca",
            n_components=3,
        )

        assert projected.shape == (100, 3)

    def test_invalid_method(self, projector_no_cache, sample_embeddings):
        """Test projection with invalid method."""
        with pytest.raises(ValueError, match="Unknown projection method"):
            projector_no_cache.project(
                sample_embeddings,
                method="invalid",
                n_components=2,
            )

    def test_invalid_dimensions(self, projector_no_cache, sample_embeddings):
        """Test projection with invalid n_components."""
        with pytest.raises(ValueError, match="n_components must be 2 or 3"):
            projector_no_cache.project(
                sample_embeddings,
                method="pca",
                n_components=4,
            )

    def test_invalid_input_shape(self, projector_no_cache):
        """Test projection with invalid input shape."""
        invalid_embeddings = np.random.randn(100)  # 1D array

        with pytest.raises(ValueError, match="Embeddings must be 2D array"):
            projector_no_cache.project(
                invalid_embeddings,
                method="pca",
                n_components=2,
            )

    def test_small_dataset_perplexity_adjustment(self, projector_no_cache, small_embeddings):
        """Test that perplexity is adjusted for small datasets."""
        # Should not raise error even with default perplexity=30
        projected = projector_no_cache.project(
            small_embeddings,
            method="tsne",
            n_components=2,
        )

        assert projected.shape == (20, 2)


class TestCaching:
    """Test projection caching."""

    def test_cache_hit(self, projector_with_cache, sample_embeddings):
        """Test that cached projection is returned."""
        # First call - compute
        projected1 = projector_with_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        # Second call - should hit cache
        projected2 = projector_with_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        # Should be identical (from cache)
        np.testing.assert_array_equal(projected1, projected2)

    def test_cache_different_methods(self, projector_with_cache, sample_embeddings):
        """Test that different methods have separate cache entries."""
        projected_pca = projector_with_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        projected_tsne = projector_with_cache.project(
            sample_embeddings,
            method="tsne",
            n_components=2,
            n_iter=250,  # Reduce iterations for speed
        )

        # Should be different projections
        assert not np.array_equal(projected_pca, projected_tsne)

    def test_cache_different_dimensions(self, projector_with_cache, sample_embeddings):
        """Test that different n_components have separate cache entries."""
        projected_2d = projector_with_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        projected_3d = projector_with_cache.project(
            sample_embeddings,
            method="pca",
            n_components=3,
        )

        assert projected_2d.shape == (100, 2)
        assert projected_3d.shape == (100, 3)

    def test_clear_cache(self, projector_with_cache, sample_embeddings):
        """Test cache clearing."""
        # Create some cached projections
        projector_with_cache.project(sample_embeddings, method="pca", n_components=2)
        projector_with_cache.project(sample_embeddings, method="pca", n_components=3)

        # Clear cache
        count = projector_with_cache.clear_cache()

        assert count == 2  # Should have deleted 2 cache files


class TestRecommendations:
    """Test method recommendations."""

    def test_small_dataset_recommendation(self, projector_no_cache):
        """Test recommendation for small dataset."""
        method, params = projector_no_cache.get_recommended_method(
            n_samples=500,
            n_features=768,
        )

        assert method == "tsne"
        assert "perplexity" in params

    def test_medium_dataset_recommendation(self, projector_no_cache):
        """Test recommendation for medium dataset."""
        method, params = projector_no_cache.get_recommended_method(
            n_samples=5000,
            n_features=768,
        )

        # Should recommend UMAP or PCA
        assert method in ["umap", "pca"]

    def test_large_dataset_recommendation(self, projector_no_cache):
        """Test recommendation for large dataset."""
        method, params = projector_no_cache.get_recommended_method(
            n_samples=50000,
            n_features=768,
        )

        # Should recommend UMAP or PCA for scalability
        assert method in ["umap", "pca"]


class TestUMAP:
    """Test UMAP projection (if available)."""

    @pytest.mark.skipif(
        not hasattr(EmbeddingProjector, "_project_umap"),
        reason="UMAP not available"
    )
    def test_umap_projection(self, projector_no_cache, sample_embeddings):
        """Test UMAP 2D projection."""
        try:
            projected = projector_no_cache.project(
                sample_embeddings,
                method="umap",
                n_components=2,
            )

            assert projected.shape == (100, 2)
        except ProjectionError as e:
            if "UMAP not available" in str(e):
                pytest.skip("UMAP not installed")
            else:
                raise


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_very_small_dataset(self, projector_no_cache):
        """Test projection with very small dataset."""
        tiny_embeddings = np.random.randn(5, 10).astype(np.float32)

        # PCA should work
        projected = projector_no_cache.project(
            tiny_embeddings,
            method="pca",
            n_components=2,
        )

        assert projected.shape == (5, 2)

    def test_high_dimensional_embeddings(self, projector_no_cache):
        """Test projection with very high dimensional embeddings."""
        high_dim = np.random.randn(50, 4096).astype(np.float32)

        projected = projector_no_cache.project(
            high_dim,
            method="pca",
            n_components=2,
        )

        assert projected.shape == (50, 2)

    def test_deterministic_projection(self, projector_no_cache, sample_embeddings):
        """Test that PCA is deterministic."""
        projected1 = projector_no_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        projected2 = projector_no_cache.project(
            sample_embeddings,
            method="pca",
            n_components=2,
        )

        # PCA should be deterministic
        np.testing.assert_array_almost_equal(projected1, projected2)
