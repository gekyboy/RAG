"""
Unit tests for visualization components.

Tests:
- EmbeddingProjector (t-SNE, UMAP, PCA)
- ClusterAnalyzer (K-means, DBSCAN)
- SimilarityMapper (query mapping, heatmaps)
- VizDataGenerator (data formatting)
"""

import pytest
import numpy as np
from pathlib import Path
import json
import tempfile

from rag.visualization.embedding_projector import EmbeddingProjector
from rag.visualization.cluster_analyzer import ClusterAnalyzer
from rag.visualization.similarity_mapper import SimilarityMapper
from rag.visualization.viz_data_generator import VizDataGenerator


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def sample_embeddings():
    """Generate sample embeddings."""
    np.random.seed(42)
    # Create 3 clusters in high-dimensional space
    cluster1 = np.random.randn(30, 768) + np.array([5, 5] + [0] * 766)
    cluster2 = np.random.randn(30, 768) + np.array([-5, 5] + [0] * 766)
    cluster3 = np.random.randn(30, 768) + np.array([0, -5] + [0] * 766)
    embeddings = np.vstack([cluster1, cluster2, cluster3])
    # Normalize
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / np.where(norms == 0, 1, norms)
    return embeddings.astype(np.float32)


@pytest.fixture
def sample_documents():
    """Generate sample documents."""
    documents = []
    for i in range(90):
        cluster = i // 30
        documents.append({
            "doc_id": f"doc_{i}",
            "text": f"This is sample document {i} from cluster {cluster}. " * 10,
            "filename": f"file_{i}.txt",
            "chapter": f"Chapter {cluster + 1}",
            "metadata": {"cluster": cluster},
        })
    return documents


# ============================================================================
# EmbeddingProjector Tests
# ============================================================================


class TestEmbeddingProjector:
    """Test EmbeddingProjector functionality."""

    def test_pca_projection_2d(self, sample_embeddings):
        """Test PCA projection to 2D."""
        projector = EmbeddingProjector(cache_dir=None)

        coords = projector.project(
            sample_embeddings,
            method="pca",
            n_components=2
        )

        assert coords.shape == (90, 2)
        assert not np.any(np.isnan(coords))
        assert not np.any(np.isinf(coords))

    def test_pca_projection_3d(self, sample_embeddings):
        """Test PCA projection to 3D."""
        projector = EmbeddingProjector(cache_dir=None)

        coords = projector.project(
            sample_embeddings,
            method="pca",
            n_components=3
        )

        assert coords.shape == (90, 3)
        assert not np.any(np.isnan(coords))

    def test_tsne_projection_2d(self, sample_embeddings):
        """Test t-SNE projection to 2D."""
        projector = EmbeddingProjector(cache_dir=None, random_state=42)

        coords = projector.project(
            sample_embeddings,
            method="tsne",
            n_components=2,
            perplexity=20,
            max_iter=250,  # Reduce for speed
        )

        assert coords.shape == (90, 2)
        assert not np.any(np.isnan(coords))

    def test_projection_caching(self, sample_embeddings):
        """Test projection caching mechanism."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir)
            projector = EmbeddingProjector(cache_dir=cache_dir, cache_ttl_hours=24)

            # First projection (uncached)
            coords1 = projector.project(
                sample_embeddings,
                method="pca",
                n_components=2
            )

            # Check cache file exists
            cache_files = list(cache_dir.glob("*.pkl"))
            assert len(cache_files) == 1

            # Second projection (should use cache)
            coords2 = projector.project(
                sample_embeddings,
                method="pca",
                n_components=2
            )

            # Should be identical (from cache)
            np.testing.assert_array_equal(coords1, coords2)

    def test_clear_cache(self, sample_embeddings):
        """Test cache clearing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir)
            projector = EmbeddingProjector(cache_dir=cache_dir)

            # Create cached projection
            projector.project(sample_embeddings, method="pca", n_components=2)

            # Clear cache
            count = projector.clear_cache()
            assert count == 1

            # Check no cache files remain
            cache_files = list(cache_dir.glob("*.pkl"))
            assert len(cache_files) == 0

    def test_invalid_dimensions(self, sample_embeddings):
        """Test error handling for invalid dimensions."""
        projector = EmbeddingProjector(cache_dir=None)

        with pytest.raises(ValueError, match="n_components must be 2 or 3"):
            projector.project(sample_embeddings, method="pca", n_components=4)

    def test_recommended_method(self):
        """Test recommended method selection."""
        projector = EmbeddingProjector(cache_dir=None)

        # Small dataset -> t-SNE
        method, params = projector.get_recommended_method(500, 768)
        assert method == "tsne"
        assert "perplexity" in params


# ============================================================================
# ClusterAnalyzer Tests
# ============================================================================


class TestClusterAnalyzer:
    """Test ClusterAnalyzer functionality."""

    def test_kmeans_clustering(self, sample_embeddings, sample_documents):
        """Test K-means clustering."""
        analyzer = ClusterAnalyzer(random_state=42)

        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3
        )

        assert clusters["n_clusters"] == 3
        assert len(clusters["labels"]) == 90
        assert "metrics" in clusters
        assert "silhouette_score" in clusters["metrics"]

    def test_auto_cluster_detection(self, sample_embeddings, sample_documents):
        """Test automatic cluster detection."""
        analyzer = ClusterAnalyzer(random_state=42)

        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=None  # Auto-detect
        )

        assert clusters["n_clusters"] >= 2
        assert clusters["n_clusters"] <= 20

    def test_topic_extraction_tfidf(self, sample_embeddings, sample_documents):
        """Test TF-IDF topic extraction."""
        analyzer = ClusterAnalyzer(random_state=42)

        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3
        )

        topics = analyzer.extract_topics(
            clusters,
            sample_documents,
            method="tfidf",
            top_n=5
        )

        assert len(topics) == 3  # 3 clusters
        for cluster_id, topic_info in topics.items():
            assert "terms" in topic_info
            assert "size" in topic_info
            assert len(topic_info["terms"]) <= 5

    def test_outlier_detection(self, sample_embeddings):
        """Test outlier detection within clusters."""
        analyzer = ClusterAnalyzer(random_state=42)

        # Add some outliers
        embeddings_with_outliers = np.vstack([
            sample_embeddings,
            np.random.randn(5, 768) * 10  # Far outliers
        ])

        labels = np.array([0] * 30 + [1] * 30 + [2] * 30 + [0] * 5)

        outliers = analyzer.detect_outliers(
            embeddings_with_outliers,
            labels,
            threshold=2.0
        )

        assert len(outliers) > 0

    def test_clustering_quality_metrics(self, sample_embeddings, sample_documents):
        """Test clustering quality metrics."""
        analyzer = ClusterAnalyzer(random_state=42)

        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3
        )

        metrics = clusters["metrics"]

        # Silhouette score should be between -1 and 1
        assert -1 <= metrics["silhouette_score"] <= 1

        # Davies-Bouldin score should be positive (lower is better)
        assert metrics["davies_bouldin_score"] > 0


# ============================================================================
# SimilarityMapper Tests
# ============================================================================


class TestSimilarityMapper:
    """Test SimilarityMapper functionality."""

    def test_compute_similarities_cosine(self, sample_embeddings):
        """Test cosine similarity computation."""
        mapper = SimilarityMapper(metric="cosine")

        query_embedding = sample_embeddings[0]  # Use first doc as query
        similarities = mapper._compute_similarities(query_embedding, sample_embeddings)

        assert len(similarities) == 90
        assert similarities[0] >= 0.99  # Should be very similar to itself
        assert np.all((similarities >= -1) & (similarities <= 1))

    def test_compute_similarities_euclidean(self, sample_embeddings):
        """Test Euclidean similarity computation."""
        mapper = SimilarityMapper(metric="euclidean")

        query_embedding = sample_embeddings[0]
        similarities = mapper._compute_similarities(query_embedding, sample_embeddings)

        assert len(similarities) == 90
        assert similarities[0] >= 0.9  # Should be similar to itself
        assert np.all((similarities >= 0) & (similarities <= 1))

    def test_similarity_matrix(self, sample_embeddings):
        """Test similarity matrix computation."""
        mapper = SimilarityMapper(metric="cosine")

        sim_matrix = mapper.compute_similarity_matrix(
            sample_embeddings,
            sample_size=None  # Use all
        )

        assert sim_matrix.shape == (90, 90)
        # Matrix should be symmetric
        np.testing.assert_array_almost_equal(sim_matrix, sim_matrix.T, decimal=5)
        # Diagonal should be ~1 (each doc similar to itself)
        diagonal = np.diag(sim_matrix)
        assert np.all(diagonal > 0.99)

    def test_similarity_matrix_sampling(self, sample_embeddings):
        """Test similarity matrix with sampling."""
        mapper = SimilarityMapper(metric="cosine")

        sim_matrix = mapper.compute_similarity_matrix(
            sample_embeddings,
            sample_size=30
        )

        assert sim_matrix.shape == (30, 30)

    def test_find_similar_pairs(self, sample_embeddings, sample_documents):
        """Test finding similar document pairs."""
        mapper = SimilarityMapper(metric="cosine")

        pairs = mapper.find_similar_pairs(
            sample_embeddings,
            sample_documents,
            threshold=0.8,
            max_pairs=10
        )

        assert len(pairs) <= 10
        for pair in pairs:
            assert "doc1" in pair
            assert "doc2" in pair
            assert "similarity" in pair
            assert pair["similarity"] >= 0.8

    def test_nearest_neighbors(self, sample_embeddings, sample_documents):
        """Test nearest neighbor search."""
        mapper = SimilarityMapper(metric="cosine")

        neighbors = mapper.get_nearest_neighbors(
            doc_index=0,
            embeddings=sample_embeddings,
            documents=sample_documents,
            k=5
        )

        assert len(neighbors) == 5
        # Neighbors should be from same cluster (cluster 0)
        # Check that first few are from same cluster
        assert neighbors[0]["metadata"]["cluster"] == 0


# ============================================================================
# VizDataGenerator Tests
# ============================================================================


class TestVizDataGenerator:
    """Test VizDataGenerator functionality."""

    def test_generate_scatter_plot_2d(self, sample_embeddings, sample_documents):
        """Test 2D scatter plot generation."""
        # Create 2D coordinates
        coords_2d = np.random.randn(90, 2).astype(np.float32)

        generator = VizDataGenerator()
        scatter_data = generator.generate_scatter_plot(
            coords_2d,
            sample_documents,
            metadata_fields=["doc_id", "filename"]
        )

        assert scatter_data["type"] == "scatter_plot"
        assert scatter_data["dimensions"] == 2
        assert len(scatter_data["points"]) == 90

        # Check point structure
        point = scatter_data["points"][0]
        assert "x" in point
        assert "y" in point
        assert "doc_id" in point
        assert "filename" in point

    def test_generate_scatter_plot_3d(self, sample_embeddings, sample_documents):
        """Test 3D scatter plot generation."""
        coords_3d = np.random.randn(90, 3).astype(np.float32)

        generator = VizDataGenerator()
        scatter_data = generator.generate_scatter_plot(
            coords_3d,
            sample_documents
        )

        assert scatter_data["dimensions"] == 3
        assert "z" in scatter_data["points"][0]

    def test_generate_cluster_graph(self, sample_documents):
        """Test cluster graph generation."""
        clusters = {
            "labels": [0] * 30 + [1] * 30 + [2] * 30,
            "n_clusters": 3,
        }

        topics = {
            0: {"description": "Topic A", "terms": ["term1", "term2"]},
            1: {"description": "Topic B", "terms": ["term3", "term4"]},
            2: {"description": "Topic C", "terms": ["term5", "term6"]},
        }

        generator = VizDataGenerator()
        graph_data = generator.generate_cluster_graph(
            clusters,
            topics,
            sample_documents
        )

        assert graph_data["type"] == "cluster_graph"
        assert len(graph_data["nodes"]) == 3
        assert len(graph_data["documents"]) == 90

    def test_generate_heatmap(self, sample_documents):
        """Test heatmap generation."""
        # Create sample similarity matrix
        sim_matrix = np.random.rand(30, 30).astype(np.float32)
        sim_matrix = (sim_matrix + sim_matrix.T) / 2  # Make symmetric

        generator = VizDataGenerator()
        heatmap_data = generator.generate_similarity_heatmap(
            sim_matrix,
            sample_documents[:30]
        )

        assert heatmap_data["type"] == "heatmap"
        assert len(heatmap_data["matrix"]) == 30
        assert len(heatmap_data["labels"]) == 30

    def test_export_json(self, sample_documents):
        """Test JSON export."""
        data = {
            "type": "test",
            "points": [{"x": 1.0, "y": 2.0}],
            "metadata": {"count": 1}
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test.json"

            generator = VizDataGenerator()
            generator.export_json(data, output_path, indent=2)

            # Verify file exists and is valid JSON
            assert output_path.exists()

            with open(output_path) as f:
                loaded_data = json.load(f)

            assert loaded_data["type"] == "test"
            assert len(loaded_data["points"]) == 1

    def test_export_d3_force_graph(self, sample_documents):
        """Test D3 force graph export."""
        clusters = {
            "labels": [0] * 30 + [1] * 30 + [2] * 30,
        }

        topics = {
            0: {"description": "Topic A"},
            1: {"description": "Topic B"},
            2: {"description": "Topic C"},
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "force_graph.json"

            generator = VizDataGenerator()
            generator.export_d3_force_graph(
                clusters,
                topics,
                sample_documents,
                output_path
            )

            # Verify file exists
            assert output_path.exists()

            # Load and verify structure
            with open(output_path) as f:
                graph_data = json.load(f)

            assert "nodes" in graph_data
            assert "links" in graph_data
            assert len(graph_data["nodes"]) == 90

    def test_numpy_type_conversion(self):
        """Test numpy type conversion for JSON serialization."""
        generator = VizDataGenerator()

        data = {
            "int32": np.int32(42),
            "float32": np.float32(3.14),
            "array": np.array([1, 2, 3]),
            "bool": np.bool_(True),
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "numpy_test.json"

            # Should not raise TypeError
            generator.export_json(data, output_path)

            # Verify data is readable
            with open(output_path) as f:
                loaded = json.load(f)

            assert loaded["int32"] == 42
            assert abs(loaded["float32"] - 3.14) < 0.01
            assert loaded["array"] == [1, 2, 3]
            assert loaded["bool"] is True


# ============================================================================
# Integration Tests
# ============================================================================


class TestVisualizationIntegration:
    """Test integration of visualization components."""

    def test_complete_visualization_workflow(self, sample_embeddings, sample_documents):
        """Test complete visualization workflow."""
        # 1. Project embeddings
        projector = EmbeddingProjector(cache_dir=None, random_state=42)
        coords_2d = projector.project(
            sample_embeddings,
            method="pca",
            n_components=2
        )

        # 2. Cluster documents
        analyzer = ClusterAnalyzer(random_state=42)
        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3
        )

        # 3. Extract topics
        topics = analyzer.extract_topics(
            clusters,
            sample_documents,
            method="tfidf",
            top_n=5
        )

        # 4. Generate visualization data
        generator = VizDataGenerator()
        scatter_data = generator.generate_scatter_plot(
            coords_2d,
            sample_documents,
            clusters=clusters
        )

        # Verify complete workflow
        assert scatter_data["dimensions"] == 2
        assert len(scatter_data["points"]) == 90
        assert "clusters" in scatter_data

        # All clusters should be represented
        cluster_ids = {point["cluster"] for point in scatter_data["points"]}
        assert len(cluster_ids) == 3

    def test_query_visualization_workflow(self, sample_embeddings, sample_documents):
        """Test query visualization workflow."""
        # 1. Project embeddings
        projector = EmbeddingProjector(cache_dir=None, random_state=42)
        coords_2d = projector.project(
            sample_embeddings,
            method="pca",
            n_components=2
        )

        # 2. Map query (using first document as pseudo-query)
        mapper = SimilarityMapper(metric="cosine")

        # Note: In real scenario, would use OllamaClient to embed query
        # Here we use a document embedding as proxy
        query_embedding = sample_embeddings[0]

        # Manually construct query result
        similarities = mapper._compute_similarities(query_embedding, sample_embeddings)
        top_indices = np.argsort(similarities)[::-1][:10]

        similar_docs = []
        for idx in top_indices:
            doc = sample_documents[idx].copy()
            doc["similarity_score"] = float(similarities[idx])
            doc["coords"] = coords_2d[idx].tolist()
            similar_docs.append(doc)

        # Project query
        query_coords = mapper._project_query(
            query_embedding,
            sample_embeddings,
            coords_2d,
            top_indices[:5]
        )

        query_result = {
            "query": "test query",
            "query_coords": query_coords.tolist(),
            "similar_docs": similar_docs,
            "similarity_distribution": {
                "mean": float(similarities.mean()),
                "std": float(similarities.std()),
            },
            "metric": "cosine"
        }

        # 3. Generate visualization
        generator = VizDataGenerator()
        query_viz = generator.generate_query_visualization(query_result)

        # Verify structure
        assert query_viz["type"] == "query_visualization"
        assert query_viz["query"] == "test query"
        assert len(query_viz["similar_docs"]) == 10
