"""Unit tests for GPU optimizer."""

import pytest
import numpy as np

from rag.optimization.gpu_optimizer import GPUOptimizer, GPUConfig, GPUMonitor


class TestGPUMonitor:
    """Test GPU monitor."""

    def test_init(self):
        """Test GPU monitor initialization."""
        monitor = GPUMonitor()
        assert monitor is not None
        # GPU may or may not be available
        assert isinstance(monitor.has_gpu, bool)

    def test_get_memory_usage(self):
        """Test memory usage retrieval."""
        monitor = GPUMonitor()
        usage = monitor.get_memory_usage()

        assert isinstance(usage, dict)
        assert "allocated_mb" in usage
        assert "cached_mb" in usage
        assert "free_mb" in usage

    def test_clear_cache(self):
        """Test cache clearing."""
        monitor = GPUMonitor()
        # Should not raise even if no GPU
        monitor.clear_cache()


class TestGPUOptimizer:
    """Test GPU optimizer."""

    def test_init_default_config(self):
        """Test initialization with default config."""
        optimizer = GPUOptimizer()
        assert optimizer.config is not None
        assert optimizer.monitor is not None

    def test_init_custom_config(self):
        """Test initialization with custom config."""
        config = GPUConfig(
            max_batch_size=16,
            use_fp16=False,
            target_vram_mb=4096,
        )
        optimizer = GPUOptimizer(config)
        assert optimizer.config.max_batch_size == 16
        assert optimizer.config.use_fp16 == False
        assert optimizer.config.target_vram_mb == 4096

    def test_optimize_batch_size(self):
        """Test batch size optimization."""
        optimizer = GPUOptimizer()

        batch_size = optimizer.optimize_batch_size(
            num_items=100,
            item_size_mb=1.0,
        )

        assert batch_size > 0
        assert batch_size <= 100
        assert batch_size <= optimizer.config.max_batch_size

    def test_batch_embeddings(self):
        """Test embedding batching."""
        optimizer = GPUOptimizer()

        texts = [f"text {i}" for i in range(50)]

        def dummy_embed(batch):
            return [[0.1] * 1024 for _ in batch]

        embeddings = optimizer.batch_embeddings(texts, dummy_embed)

        assert len(embeddings) == len(texts)
        assert all(len(emb) == 1024 for emb in embeddings)

    def test_batch_embeddings_empty(self):
        """Test batching with empty list."""
        optimizer = GPUOptimizer()

        def dummy_embed(batch):
            return [[0.1] * 1024 for _ in batch]

        embeddings = optimizer.batch_embeddings([], dummy_embed)
        assert embeddings == []

    def test_check_model_quantization(self):
        """Test model quantization check."""
        optimizer = GPUOptimizer()

        # Test Q4 model (recommended)
        result = optimizer.check_model_quantization("llama3:8b-q4_k_m")
        assert result["quantization"] == "Q4/Q5"
        assert result["recommended"] == True

        # Test Q8 model (not recommended for 3060)
        result = optimizer.check_model_quantization("llama3:8b-q8")
        assert result["quantization"] == "Q8"
        assert result["recommended"] == False

        # Test unknown quantization
        result = optimizer.check_model_quantization("llama3:8b")
        assert result["recommended"] == False

    def test_get_optimization_summary(self):
        """Test optimization summary."""
        optimizer = GPUOptimizer()
        summary = optimizer.get_optimization_summary()

        assert "gpu_available" in summary
        assert "config" in summary
        assert summary["config"]["max_batch_size"] == optimizer.config.max_batch_size

    def test_cleanup(self):
        """Test cleanup."""
        optimizer = GPUOptimizer()
        # Should not raise
        optimizer.cleanup()


@pytest.mark.parametrize("num_items,item_size", [
    (10, 0.5),
    (100, 1.0),
    (1000, 2.0),
])
def test_batch_size_scales(num_items, item_size):
    """Test batch size scales appropriately."""
    optimizer = GPUOptimizer()
    batch_size = optimizer.optimize_batch_size(num_items, item_size)

    assert batch_size > 0
    assert batch_size <= num_items
    # Larger item size should result in smaller batch
    if item_size > 1.0:
        assert batch_size <= optimizer.config.max_batch_size
