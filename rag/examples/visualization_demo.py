"""
Visualization Demo Script.

Demonstrates the visualization capabilities:
1. Embedding projection (t-SNE, UMAP, PCA)
2. Document clustering (K-means, DBSCAN)
3. Topic extraction
4. Query-document similarity mapping
5. Complete visualization pack generation

Generates example output JSON files in data/visualization/examples/
"""

import numpy as np
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.visualization.embedding_projector import EmbeddingProjector
from rag.visualization.cluster_analyzer import ClusterAnalyzer
from rag.visualization.similarity_mapper import SimilarityMapper
from rag.visualization.viz_data_generator import VizDataGenerator
from rag.visualization.config import VisualizationConfig
from rag.core.logger import get_logger

logger = get_logger(__name__)


def create_sample_data(n_docs=200, n_features=768):
    """
    Create sample embeddings and documents with natural clusters.

    Args:
        n_docs: Number of documents
        n_features: Embedding dimensions

    Returns:
        Tuple of (embeddings, documents)
    """
    np.random.seed(42)

    logger.info(f"Creating {n_docs} sample documents with {n_features}D embeddings")

    # Create 4 distinct clusters with different topics
    cluster_size = n_docs // 4

    clusters_info = [
        {"center": np.array([10, 0] + [0] * (n_features - 2)), "topic": "Technical Documentation"},
        {"center": np.array([0, 10] + [0] * (n_features - 2)), "topic": "Safety Procedures"},
        {"center": np.array([-10, 0] + [0] * (n_features - 2)), "topic": "Quality Standards"},
        {"center": np.array([0, -10] + [0] * (n_features - 2)), "topic": "Process Analysis"},
    ]

    embeddings_list = []
    documents = []

    for i, cluster_info in enumerate(clusters_info):
        # Generate cluster embeddings
        cluster_embeddings = np.random.randn(cluster_size, n_features) * 2 + cluster_info["center"]
        embeddings_list.append(cluster_embeddings)

        # Generate cluster documents
        topic = cluster_info["topic"]
        for j in range(cluster_size):
            doc_id = f"doc_{i}_{j:03d}"
            documents.append({
                "doc_id": doc_id,
                "text": f"This is a document about {topic}. It contains relevant information "
                        f"and details specific to this topic area. Document ID: {doc_id}. "
                        f"Additional content to make the text longer and more realistic. "
                        f"Keywords: {topic.lower()}, documentation, technical, procedures.",
                "filename": f"chapter{i+1}/document_{j:03d}.txt",
                "chapter": f"{i+1}",
                "topic": topic,
            })

    embeddings = np.vstack(embeddings_list).astype(np.float32)

    # Normalize embeddings
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / np.where(norms == 0, 1, norms)

    logger.info(f"Created embeddings: {embeddings.shape}")
    return embeddings, documents


def demo_projection(embeddings, documents, config):
    """
    Demonstrate embedding projection.

    Args:
        embeddings: Document embeddings
        documents: Document metadata
        config: Visualization config
    """
    logger.info("=== Projection Demo ===")

    projector = EmbeddingProjector(
        cache_dir=config.projection.cache_dir if config.projection.cache_enabled else None,
        cache_ttl_hours=config.projection.cache_ttl_hours,
        random_state=config.projection.random_state,
    )

    # Get recommendation
    method, params = projector.get_recommended_method(
        n_samples=embeddings.shape[0],
        n_features=embeddings.shape[1],
    )
    logger.info(f"Recommended method: {method} with params: {params}")

    # Project with multiple methods
    methods = ["pca", "tsne"]

    projections = {}
    for method in methods:
        logger.info(f"Projecting with {method.upper()}...")

        # Adjust parameters for demo (faster)
        method_kwargs = {}
        if method == "tsne":
            method_kwargs["max_iter"] = 250  # Reduce for demo speed
            method_kwargs["perplexity"] = 30

        coords = projector.project(
            embeddings,
            method=method,
            n_components=2,
            **method_kwargs,
        )

        projections[method] = coords
        logger.info(f"{method.upper()} projection complete: {coords.shape}")

    return projections


def demo_clustering(embeddings, documents, config):
    """
    Demonstrate document clustering.

    Args:
        embeddings: Document embeddings
        documents: Document metadata
        config: Visualization config
    """
    logger.info("=== Clustering Demo ===")

    analyzer = ClusterAnalyzer(
        random_state=config.clustering.random_state,
    )

    # Cluster with K-means
    logger.info("Clustering with K-means (auto-detect clusters)...")
    clusters = analyzer.cluster(
        embeddings,
        documents,
        method="kmeans",
        n_clusters=None,  # Auto-detect
    )

    logger.info(f"Found {clusters['n_clusters']} clusters")
    logger.info(f"Cluster sizes: {clusters['cluster_sizes']}")
    logger.info(f"Silhouette score: {clusters['metrics'].get('silhouette_score', 'N/A'):.3f}")

    # Extract topics
    logger.info("Extracting topics with TF-IDF...")
    topics = analyzer.extract_topics(
        clusters,
        documents,
        method="tfidf",
        top_n=5,
    )

    for cluster_id, topic_info in topics.items():
        logger.info(f"Cluster {cluster_id}: {', '.join(topic_info['terms'][:3])}")

    return clusters, topics


def demo_similarity(embeddings, documents, config):
    """
    Demonstrate similarity mapping.

    Args:
        embeddings: Document embeddings
        documents: Document metadata
        config: Visualization config
    """
    logger.info("=== Similarity Mapping Demo ===")

    mapper = SimilarityMapper(metric=config.similarity.metric)

    # Sample queries
    queries = [
        "Technical documentation and procedures",
        "Safety and quality standards",
        "Process analysis and optimization",
    ]

    query_results = []

    for query in queries:
        logger.info(f"Mapping query: '{query}'")

        # For demo, create query embedding (in production, use Ollama)
        # Simulate query embedding as average of similar documents
        query_embedding = embeddings[:10].mean(axis=0)

        # Compute similarities directly
        similarities = np.dot(embeddings, query_embedding)
        top_indices = np.argsort(similarities)[::-1][:config.similarity.top_k]

        result = {
            "query": query,
            "query_embedding": query_embedding.tolist(),
            "similar_docs": [
                {
                    **documents[idx],
                    "similarity_score": float(similarities[idx]),
                    "rank": i + 1,
                }
                for i, idx in enumerate(top_indices)
            ],
            "metric": config.similarity.metric,
        }

        query_results.append(result)
        logger.info(f"Top match: {documents[top_indices[0]]['doc_id']} "
                   f"(score: {similarities[top_indices[0]]:.3f})")

    return query_results


def demo_visualization_generation(
    embeddings,
    documents,
    projections,
    clusters,
    topics,
    query_results,
    config,
):
    """
    Demonstrate visualization data generation.

    Args:
        embeddings: Document embeddings
        documents: Document metadata
        projections: Dict of projection results
        clusters: Clustering results
        topics: Topic extraction results
        query_results: Query mapping results
        config: Visualization config
    """
    logger.info("=== Visualization Data Generation Demo ===")

    generator = VizDataGenerator(
        max_documents=config.max_documents,
        include_text_preview=config.include_text_preview,
        preview_length=config.preview_length,
    )

    output_dir = config.output_dir / "examples"
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate scatter plot
    logger.info("Generating scatter plot data...")
    scatter_data = generator.generate_scatter_plot(
        projections["pca"],  # Use PCA projection
        documents,
        clusters=clusters,
        metadata_fields=["doc_id", "filename", "chapter", "topic"],
    )
    generator.export_json(scatter_data, output_dir / "scatter_plot.json")

    # 2. Generate cluster graph
    logger.info("Generating cluster graph data...")
    cluster_graph = generator.generate_cluster_graph(clusters, topics, documents)
    generator.export_json(cluster_graph, output_dir / "cluster_graph.json")

    # 3. Generate similarity heatmap
    logger.info("Generating similarity heatmap...")
    sim_matrix = np.dot(embeddings[:50], embeddings[:50].T)  # Sample 50 docs
    heatmap_data = generator.generate_similarity_heatmap(
        sim_matrix,
        documents[:50],
        sample_size=50,
    )
    generator.export_json(heatmap_data, output_dir / "heatmap.json")

    # 4. Generate query visualization
    logger.info("Generating query visualization...")
    for i, query_result in enumerate(query_results):
        query_viz = generator.generate_query_visualization(
            query_result,
            include_distribution=True,
        )
        generator.export_json(query_viz, output_dir / f"query_viz_{i+1}.json")

    # 5. Generate D3 force graph
    logger.info("Generating D3 force graph...")
    generator.export_d3_force_graph(
        clusters,
        topics,
        documents,
        output_dir / "force_graph.json",
    )

    logger.info(f"All visualization files generated in: {output_dir}")

    return output_dir


def main():
    """Run visualization demo."""
    logger.info("=== Starting Visualization Demo ===")

    # Load config
    config = VisualizationConfig()

    # Create sample data
    embeddings, documents = create_sample_data(n_docs=200, n_features=768)

    # Run demos
    projections = demo_projection(embeddings, documents, config)
    clusters, topics = demo_clustering(embeddings, documents, config)
    query_results = demo_similarity(embeddings, documents, config)

    # Generate visualization files
    output_dir = demo_visualization_generation(
        embeddings,
        documents,
        projections,
        clusters,
        topics,
        query_results,
        config,
    )

    logger.info("=== Demo Complete ===")
    logger.info(f"Example visualization files available in: {output_dir}")
    logger.info("\nGenerated files:")
    for file_path in sorted(output_dir.glob("*.json")):
        logger.info(f"  - {file_path.name}")


if __name__ == "__main__":
    main()
