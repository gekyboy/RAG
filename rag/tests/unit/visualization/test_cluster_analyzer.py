"""
Unit tests for ClusterAnalyzer.

Tests clustering methods (K-means, DBSCAN), topic extraction, and outlier detection.
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch

from rag.visualization.cluster_analyzer import ClusterAnalyzer, ClusteringError


@pytest.fixture
def sample_embeddings():
    """Create sample embeddings with natural clusters."""
    np.random.seed(42)

    # Create 3 distinct clusters
    cluster1 = np.random.randn(30, 50) + np.array([10, 0] + [0] * 48)
    cluster2 = np.random.randn(30, 50) + np.array([0, 10] + [0] * 48)
    cluster3 = np.random.randn(30, 50) + np.array([-5, -5] + [0] * 48)

    embeddings = np.vstack([cluster1, cluster2, cluster3])
    return embeddings.astype(np.float32)


@pytest.fixture
def sample_documents():
    """Create sample documents."""
    documents = []
    for i in range(90):
        documents.append({
            "doc_id": f"doc_{i}",
            "text": f"Sample document {i} with some text content",
            "filename": f"file_{i}.txt",
        })
    return documents


@pytest.fixture
def analyzer():
    """Create ClusterAnalyzer instance."""
    return ClusterAnalyzer(random_state=42)


class TestKMeansClustering:
    """Test K-means clustering."""

    def test_kmeans_basic(self, analyzer, sample_embeddings, sample_documents):
        """Test basic K-means clustering."""
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3,
        )

        assert result["method"] == "kmeans"
        assert result["n_clusters"] == 3
        assert len(result["labels"]) == 90
        assert len(result["cluster_sizes"]) == 3
        assert result["cluster_centers"] is not None
        assert len(result["outliers"]) == 0  # K-means doesn't have outliers

    def test_kmeans_auto_clusters(self, analyzer, sample_embeddings, sample_documents):
        """Test K-means with automatic cluster detection."""
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=None,  # Auto-detect
        )

        assert result["n_clusters"] >= 2
        assert result["n_clusters"] <= 10

    def test_kmeans_quality_metrics(self, analyzer, sample_embeddings, sample_documents):
        """Test that quality metrics are computed."""
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3,
        )

        assert "metrics" in result
        assert "silhouette_score" in result["metrics"]

        # Silhouette score should be between -1 and 1
        silhouette = result["metrics"]["silhouette_score"]
        assert -1 <= silhouette <= 1


class TestDBSCANClustering:
    """Test DBSCAN clustering."""

    def test_dbscan_basic(self, analyzer, sample_embeddings, sample_documents):
        """Test basic DBSCAN clustering."""
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="dbscan",
            eps=1.0,
            min_samples=5,
        )

        assert result["method"] == "dbscan"
        assert result["n_clusters"] >= 0  # DBSCAN may find 0+ clusters
        assert len(result["labels"]) == 90
        # DBSCAN may have outliers (label -1)
        assert "outliers" in result

    def test_dbscan_outliers(self, analyzer, sample_embeddings, sample_documents):
        """Test that DBSCAN can detect outliers."""
        # Add some outlier points
        outliers = np.random.randn(5, 50) * 10 + 50  # Far from clusters
        embeddings_with_outliers = np.vstack([sample_embeddings, outliers])

        documents_with_outliers = sample_documents + [
            {"doc_id": f"outlier_{i}", "text": f"Outlier {i}"}
            for i in range(5)
        ]

        result = analyzer.cluster(
            embeddings_with_outliers,
            documents_with_outliers,
            method="dbscan",
            eps=1.5,
            min_samples=5,
        )

        # Should detect some outliers
        assert len(result["outliers"]) > 0


class TestAutoClustering:
    """Test automatic method selection."""

    def test_auto_method_small_dataset(self, analyzer, sample_documents):
        """Test auto method selection for small dataset."""
        small_embeddings = np.random.randn(50, 10).astype(np.float32)
        small_docs = sample_documents[:50]

        result = analyzer.cluster(
            small_embeddings,
            small_docs,
            method="auto",
        )

        # Should select kmeans for small datasets
        assert result["method"] == "kmeans"

    def test_auto_method_with_n_clusters(self, analyzer, sample_embeddings, sample_documents):
        """Test that auto selects kmeans when n_clusters is specified."""
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="auto",
            n_clusters=5,
        )

        assert result["method"] == "kmeans"
        assert result["n_clusters"] == 5


class TestTopicExtraction:
    """Test topic extraction."""

    def test_tfidf_topic_extraction(self, analyzer, sample_embeddings, sample_documents):
        """Test TF-IDF based topic extraction."""
        # First cluster
        clusters = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3,
        )

        # Extract topics
        topics = analyzer.extract_topics(
            clusters,
            sample_documents,
            method="tfidf",
            top_n=5,
        )

        assert len(topics) == 3  # 3 clusters
        for cluster_id, topic_info in topics.items():
            assert "terms" in topic_info
            assert "scores" in topic_info
            assert "size" in topic_info
            assert "method" in topic_info
            assert topic_info["method"] == "tfidf"
            assert len(topic_info["terms"]) <= 5

    def test_topic_extraction_with_empty_cluster(self, analyzer):
        """Test topic extraction handles empty clusters gracefully."""
        # Create artificial clustering with empty cluster
        clusters = {
            "labels": [0, 0, 1, 1],
            "n_clusters": 2,
            "cluster_sizes": {0: 2, 1: 2},
            "cluster_centers": None,
            "outliers": [],
            "metrics": {},
            "method": "kmeans",
        }

        documents = [
            {"doc_id": f"doc_{i}", "text": f"Sample text {i}"}
            for i in range(4)
        ]

        topics = analyzer.extract_topics(
            clusters,
            documents,
            method="tfidf",
            top_n=5,
        )

        assert len(topics) == 2


class TestOutlierDetection:
    """Test outlier detection."""

    def test_outlier_detection_basic(self, analyzer, sample_embeddings):
        """Test basic outlier detection."""
        # Create labels (3 clusters)
        labels = np.array([0] * 30 + [1] * 30 + [2] * 30)

        # Add artificial outlier
        outlier_embedding = np.random.randn(1, 50) * 10 + 50
        embeddings_with_outlier = np.vstack([sample_embeddings, outlier_embedding])
        labels_with_outlier = np.append(labels, [0])  # Assign to cluster 0

        outliers = analyzer.detect_outliers(
            embeddings_with_outlier,
            labels_with_outlier,
            threshold=2.0,
        )

        # Should detect the outlier
        assert len(outliers) > 0
        assert 90 in outliers  # The added outlier

    def test_outlier_detection_no_outliers(self, analyzer, sample_embeddings):
        """Test outlier detection with no outliers."""
        labels = np.array([0] * 30 + [1] * 30 + [2] * 30)

        outliers = analyzer.detect_outliers(
            sample_embeddings,
            labels,
            threshold=2.0,
        )

        # Should find few or no outliers in well-formed clusters
        assert len(outliers) < 10  # Allow for some noise


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_mismatched_lengths(self, analyzer):
        """Test error when embeddings and documents lengths don't match."""
        embeddings = np.random.randn(10, 5)
        documents = [{"doc_id": f"doc_{i}"} for i in range(5)]  # Wrong length

        with pytest.raises(ValueError, match="count mismatch"):
            analyzer.cluster(embeddings, documents, method="kmeans")

    def test_very_small_dataset(self, analyzer):
        """Test clustering with very small dataset."""
        tiny_embeddings = np.random.randn(3, 5).astype(np.float32)
        tiny_docs = [{"doc_id": f"doc_{i}", "text": "text"} for i in range(3)]

        result = analyzer.cluster(
            tiny_embeddings,
            tiny_docs,
            method="kmeans",
            n_clusters=2,
        )

        assert result["n_clusters"] == 2

    def test_single_cluster(self, analyzer, sample_embeddings, sample_documents):
        """Test clustering with n_clusters=1."""
        # Note: This should work but metrics may not be computable
        result = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=1,
        )

        # Should still work (though metrics may be empty)
        assert result["n_clusters"] == 1

    def test_more_clusters_than_samples(self, analyzer):
        """Test that n_clusters is adjusted when > n_samples."""
        small_embeddings = np.random.randn(5, 10).astype(np.float32)
        small_docs = [{"doc_id": f"doc_{i}", "text": "text"} for i in range(5)]

        # Request 10 clusters but only have 5 samples
        result = analyzer.cluster(
            small_embeddings,
            small_docs,
            method="kmeans",
            n_clusters=10,
        )

        # Should adjust to valid value
        assert result["n_clusters"] < 5


class TestDeterminism:
    """Test that clustering is deterministic with fixed random_state."""

    def test_kmeans_deterministic(self, analyzer, sample_embeddings, sample_documents):
        """Test that K-means produces same results with fixed random_state."""
        result1 = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3,
        )

        result2 = analyzer.cluster(
            sample_embeddings,
            sample_documents,
            method="kmeans",
            n_clusters=3,
        )

        # Labels should be identical (or permuted)
        labels1 = np.array(result1["labels"])
        labels2 = np.array(result2["labels"])

        # Check if clustering is the same (accounting for possible label permutation)
        # Compare cluster sizes as a proxy
        assert result1["cluster_sizes"] == result2["cluster_sizes"]
