"""Unit tests for index optimizer."""

import pytest
import numpy as np
from pathlib import Path
import tempfile
import shutil

from rag.optimization.index_optimizer import (
    IndexOptimizer,
    IndexConfig,
    IndexType,
    QuantizationType,
)


class TestIndexOptimizer:
    """Test index optimizer."""

    @pytest.fixture
    def sample_embeddings(self):
        """Create sample embeddings."""
        np.random.seed(42)
        return np.random.randn(100, 1024).astype(np.float32)

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory."""
        temp = Path(tempfile.mkdtemp())
        yield temp
        shutil.rmtree(temp)

    def test_init_default_config(self):
        """Test initialization with default config."""
        optimizer = IndexOptimizer()
        assert optimizer.config is not None
        assert optimizer.index is None
        assert len(optimizer.id_map) == 0

    def test_init_custom_config(self):
        """Test initialization with custom config."""
        config = IndexConfig(
            index_type=IndexType.FLAT,
            quantization=QuantizationType.SQ8,
            dimension=512,
        )
        optimizer = IndexOptimizer(config)
        assert optimizer.config.index_type == IndexType.FLAT
        assert optimizer.config.quantization == QuantizationType.SQ8
        assert optimizer.config.dimension == 512

    def test_build_flat_index(self, sample_embeddings):
        """Test building flat index."""
        config = IndexConfig(
            index_type=IndexType.FLAT,
            quantization=QuantizationType.NONE,
        )
        optimizer = IndexOptimizer(config)

        optimizer.build_index(sample_embeddings)

        assert optimizer.index is not None
        assert len(optimizer.id_map) == len(sample_embeddings)

    def test_build_hnsw_index(self, sample_embeddings):
        """Test building HNSW index."""
        config = IndexConfig(
            index_type=IndexType.HNSW,
            hnsw_m=8,
            hnsw_ef_construction=50,
        )
        optimizer = IndexOptimizer(config)

        optimizer.build_index(sample_embeddings)

        assert optimizer.index is not None
        assert len(optimizer.id_map) == len(sample_embeddings)

    def test_search(self, sample_embeddings):
        """Test search functionality."""
        optimizer = IndexOptimizer()
        optimizer.build_index(sample_embeddings)

        query = sample_embeddings[0]
        doc_ids, scores = optimizer.search(query, top_k=5)

        assert len(doc_ids) == 5
        assert len(scores) == 5
        assert all(isinstance(doc_id, int) for doc_id in doc_ids)
        assert all(isinstance(score, float) for score in scores)

    def test_search_with_2d_query(self, sample_embeddings):
        """Test search with 2D query array."""
        optimizer = IndexOptimizer()
        optimizer.build_index(sample_embeddings)

        query = sample_embeddings[0:1]  # 2D array
        doc_ids, scores = optimizer.search(query, top_k=5)

        assert len(doc_ids) == 5
        assert len(scores) == 5

    def test_add_embeddings(self, sample_embeddings):
        """Test incremental addition of embeddings."""
        optimizer = IndexOptimizer()

        # Build initial index
        initial = sample_embeddings[:50]
        optimizer.build_index(initial)

        # Add more embeddings
        additional = sample_embeddings[50:]
        optimizer.add_embeddings(additional)

        assert len(optimizer.id_map) == len(sample_embeddings)

    def test_save_and_load(self, sample_embeddings, temp_dir):
        """Test saving and loading index."""
        config = IndexConfig(index_type=IndexType.HNSW)
        optimizer = IndexOptimizer(config)
        optimizer.build_index(sample_embeddings)

        # Search before save
        query = sample_embeddings[0]
        doc_ids_before, scores_before = optimizer.search(query, top_k=5)

        # Save
        save_dir = temp_dir / "test_index"
        optimizer.save(save_dir)

        # Load into new optimizer
        new_optimizer = IndexOptimizer()
        new_optimizer.load(save_dir)

        # Search after load
        doc_ids_after, scores_after = new_optimizer.search(query, top_k=5)

        # Results should be the same
        assert doc_ids_before == doc_ids_after
        assert np.allclose(scores_before, scores_after, rtol=1e-5)

    def test_get_optimization_summary(self, sample_embeddings):
        """Test optimization summary."""
        optimizer = IndexOptimizer()
        optimizer.build_index(sample_embeddings)

        summary = optimizer.get_optimization_summary()

        assert "config" in summary
        assert "stats" in summary
        assert "recommendations" in summary
        assert summary["stats"]["num_embeddings"] == len(sample_embeddings)

    @pytest.mark.parametrize("index_type", [
        IndexType.FLAT,
        IndexType.HNSW,
    ])
    def test_different_index_types(self, sample_embeddings, index_type):
        """Test different index types."""
        config = IndexConfig(index_type=index_type)
        optimizer = IndexOptimizer(config)

        optimizer.build_index(sample_embeddings)

        query = sample_embeddings[0]
        doc_ids, scores = optimizer.search(query, top_k=5)

        assert len(doc_ids) == 5
        assert len(scores) == 5

    @pytest.mark.parametrize("quantization", [
        QuantizationType.NONE,
        QuantizationType.SQ8,
    ])
    def test_different_quantizations(self, sample_embeddings, quantization):
        """Test different quantization types."""
        config = IndexConfig(
            index_type=IndexType.FLAT,
            quantization=quantization,
        )
        optimizer = IndexOptimizer(config)

        optimizer.build_index(sample_embeddings)

        query = sample_embeddings[0]
        doc_ids, scores = optimizer.search(query, top_k=5)

        assert len(doc_ids) == 5


def test_normalize_embeddings():
    """Test embedding normalization."""
    optimizer = IndexOptimizer()

    embeddings = np.array([[3.0, 4.0], [1.0, 0.0]])
    normalized = optimizer._normalize_embeddings(embeddings)

    # Check norms are 1
    norms = np.linalg.norm(normalized, axis=1)
    assert np.allclose(norms, 1.0)
