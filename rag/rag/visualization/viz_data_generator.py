"""
Visualization data generator for frontend consumption.

Generates JSON data compatible with:
- D3.js (force-directed graphs, scatter plots)
- Plotly (3D scatter, heatmaps)
- Recharts (charts, graphs)

Handles:
- Data sampling for large corpora
- Format conversion
- Metadata enrichment
- Size optimization
"""

import json
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime

from ..core.logger import get_logger

logger = get_logger(__name__)




def convert_numpy_types(obj):
    """Recursively convert numpy types to Python types."""
    if isinstance(obj, (np.integer, np.int32, np.int64)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float32, np.float64)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, dict):
        return {convert_numpy_types(k): convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_numpy_types(item) for item in obj]
    else:
        return obj

class NumpyEncoder(json.JSONEncoder):
    """Custom JSON encoder for numpy types."""

    def default(self, obj):
        if isinstance(obj, (np.integer, np.int32, np.int64)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float32, np.float64)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.bool_):
            return bool(obj)
        return super().default(obj)

class VizDataGenerator:
    """
    Generates visualization data for frontend frameworks.

    Combines outputs from:
    - EmbeddingProjector (2D/3D coordinates)
    - ClusterAnalyzer (cluster assignments, topics)
    - SimilarityMapper (query mapping, similarities)

    Example:
        >>> generator = VizDataGenerator()
        >>> # Generate scatter plot data
        >>> scatter_data = generator.generate_scatter_plot(
        ...     coords_2d,
        ...     documents,
        ...     clusters,
        ...     query_result
        ... )
        >>> # Export to JSON
        >>> generator.export_json(scatter_data, "viz_data.json")
    """

    def __init__(
        self,
        max_documents: int = 10000,
        include_text_preview: bool = True,
        preview_length: int = 200,
    ):
        """
        Initialize visualization data generator.

        Args:
            max_documents: Maximum documents to include (sample if exceeded)
            include_text_preview: Include text preview in output
            preview_length: Length of text preview
        """
        self.max_documents = max_documents
        self.include_text_preview = include_text_preview
        self.preview_length = preview_length

    def generate_scatter_plot(
        self,
        coordinates: np.ndarray,
        documents: List[Dict[str, Any]],
        clusters: Optional[Dict[str, Any]] = None,
        query_result: Optional[Dict[str, Any]] = None,
        metadata_fields: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Generate scatter plot data (2D or 3D).

        Args:
            coordinates: 2D or 3D coordinates (n_docs, 2 or 3)
            documents: Document metadata
            clusters: Optional clustering result
            query_result: Optional query mapping result
            metadata_fields: Which metadata fields to include

        Returns:
            Dict with scatter plot data:
                - points: List of document points
                - query_point: Query point (if provided)
                - clusters: Cluster metadata
                - dimensions: 2 or 3
                - metadata: Visualization metadata

        Example:
            >>> data = generator.generate_scatter_plot(
            ...     coords_2d,
            ...     documents,
            ...     clusters=cluster_result,
            ...     query_result=query_map,
            ...     metadata_fields=["doc_id", "filename", "chapter"]
            ... )
        """
        if coordinates.shape[0] != len(documents):
            raise ValueError("Coordinates and documents count mismatch")

        n_dims = coordinates.shape[1]
        if n_dims not in (2, 3):
            raise ValueError(f"Coordinates must be 2D or 3D, got {n_dims}D")

        # Sample if too large
        if len(documents) > self.max_documents:
            logger.info(f"Sampling {self.max_documents} from {len(documents)} documents")
            indices = np.random.choice(
                len(documents),
                size=self.max_documents,
                replace=False,
            )
            coordinates = coordinates[indices]
            documents = [documents[i] for i in indices]

            # Update cluster labels if provided
            if clusters:
                labels = np.array(clusters["labels"])
                clusters["labels"] = labels[indices].tolist()

        # Build points
        points = []
        cluster_labels = clusters["labels"] if clusters else [0] * len(documents)

        for i, doc in enumerate(documents):
            point = {
                "id": i,
                "x": float(coordinates[i, 0]),
                "y": float(coordinates[i, 1]),
            }

            if n_dims == 3:
                point["z"] = float(coordinates[i, 2])

            # Add cluster info
            point["cluster"] = int(cluster_labels[i])

            # Add metadata
            if metadata_fields:
                for field in metadata_fields:
                    if field in doc:
                        point[field] = doc[field]
            else:
                # Include common fields
                for field in ["doc_id", "filename", "chapter"]:
                    if field in doc:
                        point[field] = doc[field]

            # Add text preview
            if self.include_text_preview and "text" in doc:
                preview = doc["text"][:self.preview_length]
                if len(doc["text"]) > self.preview_length:
                    preview += "..."
                point["preview"] = preview

            points.append(point)

        # Prepare result
        result = {
            "type": "scatter_plot",
            "dimensions": n_dims,
            "points": points,
            "metadata": {
                "num_points": len(points),
                "generation_time": datetime.now().isoformat(),
            },
        }

        # Add query point if provided
        if query_result and query_result.get("query_coords"):
            query_coords = query_result["query_coords"]
            query_point = {
                "id": "query",
                "x": float(query_coords[0]),
                "y": float(query_coords[1]),
                "query_text": query_result.get("query", ""),
                "type": "query",
            }

            if len(query_coords) > 2:
                query_point["z"] = float(query_coords[2])

            result["query_point"] = query_point

        # Add cluster metadata
        if clusters:
            result["clusters"] = self._format_cluster_metadata(clusters)

        logger.info(f"Generated {n_dims}D scatter plot with {len(points)} points")
        return result

    def generate_cluster_graph(
        self,
        clusters: Dict[str, Any],
        topics: Dict[int, Dict[str, Any]],
        documents: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Generate cluster graph data (nodes + edges).

        Args:
            clusters: Clustering result
            topics: Cluster topics
            documents: Document metadata

        Returns:
            Dict with:
                - nodes: Cluster nodes
                - links: Inter-cluster links (based on document similarity)
                - documents: Document assignments

        Example:
            >>> graph_data = generator.generate_cluster_graph(
            ...     clusters,
            ...     topics,
            ...     documents
            ... )
        """
        labels = np.array(clusters["labels"])
        cluster_ids = np.unique(labels[labels >= 0])

        # Build cluster nodes
        nodes = []
        for cluster_id in cluster_ids:
            cluster_mask = labels == cluster_id
            cluster_docs = [doc for i, doc in enumerate(documents) if cluster_mask[i]]

            topic_info = topics.get(int(cluster_id), {})

            node = {
                "id": f"cluster_{cluster_id}",
                "cluster_id": int(cluster_id),
                "size": len(cluster_docs),
                "label": topic_info.get("description", f"Cluster {cluster_id}"),
                "terms": topic_info.get("terms", []),
                "themes": topic_info.get("themes", []),
            }

            nodes.append(node)

        # Build document assignments
        doc_assignments = []
        for i, doc in enumerate(documents):
            cluster_id = int(labels[i])
            if cluster_id >= 0:  # Exclude outliers
                doc_assignments.append({
                    "doc_id": doc.get("doc_id", f"doc_{i}"),
                    "cluster_id": cluster_id,
                    "filename": doc.get("filename"),
                })

        result = {
            "type": "cluster_graph",
            "nodes": nodes,
            "documents": doc_assignments,
            "metadata": {
                "num_clusters": len(nodes),
                "num_documents": len(doc_assignments),
                "generation_time": datetime.now().isoformat(),
            },
        }

        logger.info(f"Generated cluster graph with {len(nodes)} clusters")
        return result

    def generate_similarity_heatmap(
        self,
        similarity_matrix: np.ndarray,
        documents: List[Dict[str, Any]],
        sample_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Generate similarity heatmap data.

        Args:
            similarity_matrix: Pairwise similarity matrix
            documents: Document metadata
            sample_size: Subsample to this size (None = use all)

        Returns:
            Dict with heatmap data:
                - matrix: Similarity values (2D array)
                - labels: Document labels for axes
                - colorscale: Suggested colorscale

        Example:
            >>> heatmap_data = generator.generate_similarity_heatmap(
            ...     sim_matrix,
            ...     documents,
            ...     sample_size=50
            ... )
        """
        n = similarity_matrix.shape[0]

        # Sample if requested
        if sample_size and sample_size < n:
            indices = np.random.choice(n, size=sample_size, replace=False)
            similarity_matrix = similarity_matrix[np.ix_(indices, indices)]
            documents = [documents[i] for i in indices]
            n = sample_size

        # Create labels
        labels = []
        for i, doc in enumerate(documents):
            doc_id = doc.get("doc_id", f"doc_{i}")
            filename = doc.get("filename", "")
            if filename:
                label = f"{doc_id} ({Path(filename).stem})"
            else:
                label = doc_id
            labels.append(label)

        result = {
            "type": "heatmap",
            "matrix": similarity_matrix.tolist(),
            "labels": labels,
            "colorscale": "Viridis",  # Can be changed based on frontend
            "metadata": {
                "size": n,
                "min_similarity": float(similarity_matrix.min()),
                "max_similarity": float(similarity_matrix.max()),
                "mean_similarity": float(similarity_matrix.mean()),
                "generation_time": datetime.now().isoformat(),
            },
        }

        logger.info(f"Generated {n}x{n} similarity heatmap")
        return result

    def generate_query_visualization(
        self,
        query_result: Dict[str, Any],
        include_distribution: bool = True,
    ) -> Dict[str, Any]:
        """
        Generate query visualization data.

        Args:
            query_result: Query mapping result
            include_distribution: Include similarity distribution

        Returns:
            Dict with query visualization data:
                - query: Query text
                - position: Query coordinates
                - similar_docs: Top similar documents
                - distribution: Similarity distribution (if requested)

        Example:
            >>> query_viz = generator.generate_query_visualization(
            ...     query_result,
            ...     include_distribution=True
            ... )
        """
        result = {
            "type": "query_visualization",
            "query": query_result.get("query", ""),
            "position": query_result.get("query_coords"),
            "similar_docs": query_result.get("similar_docs", []),
            "metric": query_result.get("metric", "cosine"),
            "metadata": {
                "num_results": len(query_result.get("similar_docs", [])),
                "generation_time": datetime.now().isoformat(),
            },
        }

        if include_distribution:
            dist = query_result.get("similarity_distribution", {})
            result["distribution"] = dist

        return result

    def _format_cluster_metadata(self, clusters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format cluster metadata for frontend.

        Args:
            clusters: Clustering result

        Returns:
            Formatted cluster metadata
        """
        return {
            "n_clusters": clusters.get("n_clusters", 0),
            "cluster_sizes": clusters.get("cluster_sizes", {}),
            "n_outliers": len(clusters.get("outliers", [])),
            "method": clusters.get("method", "unknown"),
            "metrics": clusters.get("metrics", {}),
        }

    def export_json(
        self,
        data: Dict[str, Any],
        output_path: Path,
        indent: Optional[int] = 2,
    ) -> None:
        """
        Export visualization data to JSON file.

        Args:
            data: Visualization data
            output_path: Output file path
            indent: JSON indentation (None = compact)

        Example:
            >>> generator.export_json(
            ...     scatter_data,
            ...     Path("data/viz/scatter.json"),
            ...     indent=2
            ... )
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert numpy types to Python types
        data = convert_numpy_types(data)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False, cls=NumpyEncoder)

        file_size = output_path.stat().st_size / 1024  # KB
        logger.info(f"Exported visualization data to {output_path} ({file_size:.1f} KB)")

    def export_d3_force_graph(
        self,
        clusters: Dict[str, Any],
        topics: Dict[int, Dict[str, Any]],
        documents: List[Dict[str, Any]],
        output_path: Path,
    ) -> None:
        """
        Export D3.js force-directed graph format.

        Args:
            clusters: Clustering result
            topics: Cluster topics
            documents: Document metadata
            output_path: Output file path

        Example:
            >>> generator.export_d3_force_graph(
            ...     clusters,
            ...     topics,
            ...     documents,
            ...     Path("data/viz/force_graph.json")
            ... )
        """
        labels = np.array(clusters["labels"])

        # Nodes: one per document
        nodes = []
        for i, doc in enumerate(documents):
            cluster_id = int(labels[i])

            node = {
                "id": doc.get("doc_id", f"doc_{i}"),
                "group": cluster_id,
                "label": doc.get("filename", f"doc_{i}"),
            }

            if self.include_text_preview and "text" in doc:
                preview = doc["text"][:self.preview_length]
                if len(doc["text"]) > self.preview_length:
                    preview += "..."
                node["preview"] = preview

            nodes.append(node)

        # Links: based on same cluster (can be enhanced with similarity)
        links = []
        for i in range(len(documents)):
            cluster_i = int(labels[i])
            if cluster_i < 0:  # Skip outliers
                continue

            # Link to some documents in same cluster
            cluster_docs = np.where(labels == cluster_i)[0]
            if len(cluster_docs) > 1:
                # Link to up to 3 random documents in same cluster
                n_links = min(3, len(cluster_docs) - 1)
                target_indices = np.random.choice(
                    cluster_docs[cluster_docs != i],
                    size=n_links,
                    replace=False,
                )

                for target_idx in target_indices:
                    links.append({
                        "source": documents[i].get("doc_id", f"doc_{i}"),
                        "target": documents[target_idx].get("doc_id", f"doc_{target_idx}"),
                        "value": 1,
                    })

        data = {
            "nodes": nodes,
            "links": links,
        }

        self.export_json(data, output_path)

    def generate_complete_visualization_pack(
        self,
        coordinates: np.ndarray,
        embeddings: np.ndarray,
        documents: List[Dict[str, Any]],
        clusters: Dict[str, Any],
        topics: Dict[int, Dict[str, Any]],
        output_dir: Path,
        query_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Path]:
        """
        Generate complete visualization data pack.

        Creates multiple visualization files:
        - scatter_plot.json: 2D/3D scatter plot
        - cluster_graph.json: Cluster graph
        - heatmap.json: Similarity heatmap (sampled)
        - force_graph.json: D3.js force graph
        - query_viz.json: Query visualization (if query provided)

        Args:
            coordinates: 2D/3D coordinates
            embeddings: Document embeddings
            documents: Document metadata
            clusters: Clustering result
            topics: Cluster topics
            output_dir: Output directory
            query_result: Optional query mapping result

        Returns:
            Dict mapping filename to file path

        Example:
            >>> files = generator.generate_complete_visualization_pack(
            ...     coords_2d,
            ...     embeddings,
            ...     documents,
            ...     clusters,
            ...     topics,
            ...     Path("data/viz"),
            ...     query_result=query_map
            ... )
            >>> for name, path in files.items():
            ...     print(f"{name}: {path}")
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        files = {}

        # 1. Scatter plot
        scatter_data = self.generate_scatter_plot(
            coordinates,
            documents,
            clusters,
            query_result,
        )
        scatter_path = output_dir / "scatter_plot.json"
        self.export_json(scatter_data, scatter_path)
        files["scatter_plot"] = scatter_path

        # 2. Cluster graph
        cluster_graph_data = self.generate_cluster_graph(clusters, topics, documents)
        cluster_path = output_dir / "cluster_graph.json"
        self.export_json(cluster_graph_data, cluster_path)
        files["cluster_graph"] = cluster_path

        # 3. Heatmap (sampled for performance)
        from .similarity_mapper import SimilarityMapper

        mapper = SimilarityMapper()
        sim_matrix = mapper.compute_similarity_matrix(embeddings, sample_size=100)
        heatmap_data = self.generate_similarity_heatmap(
            sim_matrix,
            documents,
            sample_size=100,
        )
        heatmap_path = output_dir / "heatmap.json"
        self.export_json(heatmap_data, heatmap_path)
        files["heatmap"] = heatmap_path

        # 4. D3 force graph
        force_path = output_dir / "force_graph.json"
        self.export_d3_force_graph(clusters, topics, documents, force_path)
        files["force_graph"] = force_path

        # 5. Query visualization (if provided)
        if query_result:
            query_viz_data = self.generate_query_visualization(query_result)
            query_path = output_dir / "query_viz.json"
            self.export_json(query_viz_data, query_path)
            files["query_viz"] = query_path

        logger.info(f"Generated complete visualization pack in {output_dir}")
        return files
