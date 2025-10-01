"""
Index optimization with FAISS for fast vector search.

Features:
- FAISS with HNSW for fast approximate search
- Quantized embeddings (Product Quantization, Scalar Quantization)
- Incremental indexing (add without full rebuild)
- Index persistence (save/load)
- Multiple index types for different use cases
"""

import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum
from dataclasses import dataclass

import numpy as np

from ..core.logger import get_logger

logger = get_logger(__name__)


class IndexType(str, Enum):
    """Supported index types."""

    FLAT = "flat"  # Exact search (slow but accurate)
    HNSW = "hnsw"  # Fast approximate search (recommended for 3060)
    IVF = "ivf"  # Inverted file index (good for large datasets)


class QuantizationType(str, Enum):
    """Supported quantization types."""

    NONE = "none"  # No quantization (full precision)
    PQ = "pq"  # Product Quantization (high compression)
    SQ8 = "sq8"  # Scalar Quantization 8-bit (balanced)


@dataclass
class IndexConfig:
    """Index optimization configuration."""

    index_type: IndexType = IndexType.HNSW
    quantization: QuantizationType = QuantizationType.SQ8
    dimension: int = 1024  # BGE-M3 embedding dimension

    # HNSW parameters (optimized for 3060)
    hnsw_m: int = 16  # Number of connections (lower = less memory)
    hnsw_ef_construction: int = 100  # Construction time quality
    hnsw_ef_search: int = 50  # Search time quality

    # IVF parameters
    ivf_nlist: int = 100  # Number of clusters
    ivf_nprobe: int = 10  # Number of clusters to search

    # PQ parameters
    pq_m: int = 64  # Number of subquantizers (dimension must be divisible)
    pq_nbits: int = 8  # Bits per subquantizer


class IndexOptimizer:
    """
    FAISS index optimizer for fast vector search.

    Optimized for 3060 Laptop with limited VRAM.
    """

    def __init__(self, config: Optional[IndexConfig] = None):
        """
        Initialize index optimizer.

        Args:
            config: Index configuration
        """
        self.config = config or IndexConfig()
        self.index: Optional[Any] = None
        self.id_map: List[int] = []  # Map FAISS index to document IDs
        self._check_faiss()

        logger.info(
            f"Index optimizer initialized: {self.config.index_type.value} "
            f"with {self.config.quantization.value} quantization"
        )

    def _check_faiss(self) -> None:
        """Check if FAISS is available."""
        try:
            import faiss
            self.faiss = faiss
            logger.info("FAISS available")
        except ImportError:
            logger.warning(
                "FAISS not installed. Install with: pip install faiss-cpu or faiss-gpu"
            )
            self.faiss = None

    def build_index(
        self,
        embeddings: np.ndarray,
        doc_ids: Optional[List[int]] = None,
    ) -> None:
        """
        Build FAISS index from embeddings.

        Args:
            embeddings: Numpy array of embeddings (N, D)
            doc_ids: Optional list of document IDs (if None, use indices)
        """
        if self.faiss is None:
            raise RuntimeError("FAISS not available")

        if embeddings.shape[1] != self.config.dimension:
            logger.warning(
                f"Embedding dimension mismatch: expected {self.config.dimension}, "
                f"got {embeddings.shape[1]}. Updating config."
            )
            self.config.dimension = embeddings.shape[1]

        # Normalize embeddings for cosine similarity
        embeddings = self._normalize_embeddings(embeddings)

        # Build index based on type
        if self.config.index_type == IndexType.FLAT:
            self.index = self._build_flat_index(embeddings)
        elif self.config.index_type == IndexType.HNSW:
            self.index = self._build_hnsw_index(embeddings)
        elif self.config.index_type == IndexType.IVF:
            self.index = self._build_ivf_index(embeddings)
        else:
            raise ValueError(f"Unknown index type: {self.config.index_type}")

        # Store document ID mapping
        self.id_map = doc_ids if doc_ids is not None else list(range(len(embeddings)))

        logger.info(f"Index built with {len(embeddings)} embeddings")

    def _normalize_embeddings(self, embeddings: np.ndarray) -> np.ndarray:
        """Normalize embeddings for cosine similarity."""
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1  # Avoid division by zero
        return embeddings / norms

    def _build_flat_index(self, embeddings: np.ndarray) -> Any:
        """Build exact search index."""
        index = self.faiss.IndexFlatIP(self.config.dimension)  # Inner product (cosine after normalization)

        # Apply quantization if requested
        index = self._apply_quantization(index, embeddings)

        # Add vectors
        index.add(embeddings.astype(np.float32))

        return index

    def _build_hnsw_index(self, embeddings: np.ndarray) -> Any:
        """Build HNSW index (recommended for 3060)."""
        # Create HNSW index
        index = self.faiss.IndexHNSWFlat(
            self.config.dimension,
            self.config.hnsw_m,
        )

        # Set search parameters
        index.hnsw.efConstruction = self.config.hnsw_ef_construction
        index.hnsw.efSearch = self.config.hnsw_ef_search

        # Note: HNSW doesn't directly support quantization
        # For quantized HNSW, would need IndexHNSWSQ or custom implementation
        # For now, use HNSW with full precision

        # Add vectors
        index.add(embeddings.astype(np.float32))

        logger.info(
            f"HNSW index built: M={self.config.hnsw_m}, "
            f"efConstruction={self.config.hnsw_ef_construction}, "
            f"efSearch={self.config.hnsw_ef_search}"
        )

        return index

    def _build_ivf_index(self, embeddings: np.ndarray) -> Any:
        """Build IVF index (good for large datasets)."""
        # Create quantizer for clustering
        quantizer = self.faiss.IndexFlatIP(self.config.dimension)

        # Create IVF index
        index = self.faiss.IndexIVFFlat(
            quantizer,
            self.config.dimension,
            self.config.ivf_nlist,
        )

        # Train index
        logger.info(f"Training IVF index with {len(embeddings)} embeddings...")
        index.train(embeddings.astype(np.float32))

        # Add vectors
        index.add(embeddings.astype(np.float32))

        # Set search parameters
        index.nprobe = self.config.ivf_nprobe

        logger.info(
            f"IVF index built: nlist={self.config.ivf_nlist}, "
            f"nprobe={self.config.ivf_nprobe}"
        )

        return index

    def _apply_quantization(self, index: Any, embeddings: np.ndarray) -> Any:
        """Apply quantization to index."""
        if self.config.quantization == QuantizationType.NONE:
            return index

        if self.config.quantization == QuantizationType.PQ:
            # Product Quantization
            logger.info(f"Applying PQ: m={self.config.pq_m}, nbits={self.config.pq_nbits}")
            pq_index = self.faiss.IndexPQ(
                self.config.dimension,
                self.config.pq_m,
                self.config.pq_nbits,
            )
            pq_index.train(embeddings.astype(np.float32))
            return pq_index

        elif self.config.quantization == QuantizationType.SQ8:
            # Scalar Quantization 8-bit
            logger.info("Applying SQ8 quantization")
            return self.faiss.IndexScalarQuantizer(
                self.config.dimension,
                self.faiss.ScalarQuantizer.QT_8bit,
            )

        return index

    def _create_quantizer(self, embeddings: np.ndarray) -> Any:
        """Create quantizer for training."""
        if self.config.quantization == QuantizationType.PQ:
            quantizer = self.faiss.IndexPQ(
                self.config.dimension,
                self.config.pq_m,
                self.config.pq_nbits,
            )
            quantizer.train(embeddings.astype(np.float32))
            return quantizer
        elif self.config.quantization == QuantizationType.SQ8:
            return self.faiss.IndexScalarQuantizer(
                self.config.dimension,
                self.faiss.ScalarQuantizer.QT_8bit,
            )
        else:
            return self.faiss.IndexFlatIP(self.config.dimension)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
    ) -> Tuple[List[int], List[float]]:
        """
        Search index for similar embeddings.

        Args:
            query_embedding: Query embedding vector (1D or 2D array)
            top_k: Number of results to return

        Returns:
            Tuple of (doc_ids, scores)
        """
        if self.index is None:
            raise RuntimeError("Index not built. Call build_index() first.")

        # Reshape if 1D
        if query_embedding.ndim == 1:
            query_embedding = query_embedding.reshape(1, -1)

        # Normalize
        query_embedding = self._normalize_embeddings(query_embedding)

        # Search
        scores, indices = self.index.search(query_embedding.astype(np.float32), top_k)

        # Map to document IDs
        doc_ids = [self.id_map[idx] for idx in indices[0] if idx != -1]
        scores = scores[0][:len(doc_ids)].tolist()

        return doc_ids, scores

    def add_embeddings(
        self,
        embeddings: np.ndarray,
        doc_ids: Optional[List[int]] = None,
    ) -> None:
        """
        Incrementally add embeddings to existing index.

        Args:
            embeddings: New embeddings to add
            doc_ids: Document IDs for new embeddings
        """
        if self.index is None:
            raise RuntimeError("Index not built. Call build_index() first.")

        # Normalize
        embeddings = self._normalize_embeddings(embeddings)

        # Add to index
        self.index.add(embeddings.astype(np.float32))

        # Update ID map
        new_ids = doc_ids if doc_ids is not None else list(
            range(len(self.id_map), len(self.id_map) + len(embeddings))
        )
        self.id_map.extend(new_ids)

        logger.info(f"Added {len(embeddings)} embeddings to index (total: {len(self.id_map)})")

    def save(self, save_dir: Path) -> None:
        """
        Save index to disk.

        Args:
            save_dir: Directory to save index
        """
        if self.index is None:
            raise RuntimeError("No index to save")

        save_dir = Path(save_dir)
        save_dir.mkdir(parents=True, exist_ok=True)

        # Save FAISS index
        index_path = save_dir / "faiss.index"
        self.faiss.write_index(self.index, str(index_path))

        # Save ID map and config
        metadata = {
            "id_map": self.id_map,
            "config": {
                "index_type": self.config.index_type.value,
                "quantization": self.config.quantization.value,
                "dimension": self.config.dimension,
                "hnsw_m": self.config.hnsw_m,
                "hnsw_ef_construction": self.config.hnsw_ef_construction,
                "hnsw_ef_search": self.config.hnsw_ef_search,
            },
        }

        metadata_path = save_dir / "metadata.pkl"
        with open(metadata_path, "wb") as f:
            pickle.dump(metadata, f)

        logger.info(f"Index saved to {save_dir}")

    def load(self, load_dir: Path) -> None:
        """
        Load index from disk.

        Args:
            load_dir: Directory to load index from
        """
        if self.faiss is None:
            raise RuntimeError("FAISS not available")

        load_dir = Path(load_dir)

        # Load FAISS index
        index_path = load_dir / "faiss.index"
        self.index = self.faiss.read_index(str(index_path))

        # Load ID map and config
        metadata_path = load_dir / "metadata.pkl"
        with open(metadata_path, "rb") as f:
            metadata = pickle.load(f)

        self.id_map = metadata["id_map"]

        # Update config from saved metadata
        config_data = metadata["config"]
        self.config.index_type = IndexType(config_data["index_type"])
        self.config.quantization = QuantizationType(config_data["quantization"])
        self.config.dimension = config_data["dimension"]

        # Update HNSW search parameter if applicable
        if self.config.index_type == IndexType.HNSW:
            self.config.hnsw_ef_search = config_data.get("hnsw_ef_search", 50)
            if hasattr(self.index, "hnsw"):
                self.index.hnsw.efSearch = self.config.hnsw_ef_search

        logger.info(f"Index loaded from {load_dir} ({len(self.id_map)} embeddings)")

    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        Get index optimization summary.

        Returns:
            Summary with index stats and recommendations
        """
        summary = {
            "config": {
                "index_type": self.config.index_type.value,
                "quantization": self.config.quantization.value,
                "dimension": self.config.dimension,
            },
            "stats": {
                "num_embeddings": len(self.id_map),
                "index_built": self.index is not None,
            },
            "recommendations": [],
        }

        if self.index is not None:
            # Estimate memory usage
            if self.config.quantization == QuantizationType.NONE:
                # FP32: 4 bytes per float
                estimated_mb = len(self.id_map) * self.config.dimension * 4 / (1024 ** 2)
            elif self.config.quantization == QuantizationType.SQ8:
                # 1 byte per value
                estimated_mb = len(self.id_map) * self.config.dimension / (1024 ** 2)
            elif self.config.quantization == QuantizationType.PQ:
                # PQ: m * nbits / 8 bytes per vector
                bytes_per_vec = self.config.pq_m * self.config.pq_nbits // 8
                estimated_mb = len(self.id_map) * bytes_per_vec / (1024 ** 2)
            else:
                estimated_mb = 0

            summary["stats"]["estimated_memory_mb"] = estimated_mb

            # Recommendations
            if estimated_mb > 1024:  # > 1GB
                summary["recommendations"].append(
                    f"Index size large ({estimated_mb:.0f}MB). "
                    f"Consider using {QuantizationType.PQ.value} quantization."
                )

            if self.config.index_type == IndexType.FLAT and len(self.id_map) > 10000:
                summary["recommendations"].append(
                    f"Using exact search with {len(self.id_map)} embeddings. "
                    f"Consider switching to {IndexType.HNSW.value} for faster search."
                )

            if (
                self.config.index_type == IndexType.HNSW
                and self.config.quantization == QuantizationType.NONE
            ):
                summary["recommendations"].append(
                    f"HNSW without quantization. Consider {QuantizationType.SQ8.value} "
                    "for 2-3x memory reduction with minimal quality loss."
                )

        return summary
