"""
GPU optimization for 3060 Laptop (6GB VRAM).

Features:
- VRAM monitoring (stay under 5GB target)
- Batch size optimization for embeddings
- FP16 precision when available
- Model quantization recommendations
- GPU memory cleanup
"""

import gc
import warnings
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

from ..core.logger import get_logger

logger = get_logger(__name__)


@dataclass
class GPUConfig:
    """GPU optimization configuration."""

    max_batch_size: int = 32  # Optimal for 3060 6GB
    use_fp16: bool = True  # FP16 is faster on 3060
    target_vram_mb: int = 5120  # Stay under 5GB (80% of 6GB)
    enable_monitoring: bool = True
    quantization: str = "Q4_K_M"  # Recommended for 3060


class GPUMonitor:
    """Monitor GPU resources and usage."""

    def __init__(self):
        """Initialize GPU monitor."""
        self.has_gpu = False
        self.gpu_info = None
        self._init_gpu()

    def _init_gpu(self) -> None:
        """Initialize GPU monitoring if available."""
        try:
            import torch
            if torch.cuda.is_available():
                self.has_gpu = True
                self.gpu_info = {
                    "name": torch.cuda.get_device_name(0),
                    "capability": torch.cuda.get_device_capability(0),
                    "total_memory_mb": torch.cuda.get_device_properties(0).total_memory / (1024 ** 2),
                }
                logger.info(f"GPU detected: {self.gpu_info['name']} ({self.gpu_info['total_memory_mb']:.0f}MB)")
            else:
                logger.warning("No GPU available, falling back to CPU")
        except ImportError:
            logger.warning("PyTorch not available, GPU monitoring disabled")

    def get_memory_usage(self) -> Dict[str, float]:
        """
        Get current GPU memory usage.

        Returns:
            Dict with allocated_mb, cached_mb, free_mb
        """
        if not self.has_gpu:
            return {"allocated_mb": 0, "cached_mb": 0, "free_mb": 0}

        try:
            import torch
            allocated = torch.cuda.memory_allocated(0) / (1024 ** 2)
            cached = torch.cuda.memory_reserved(0) / (1024 ** 2)
            total = self.gpu_info["total_memory_mb"]
            free = total - allocated

            return {
                "allocated_mb": allocated,
                "cached_mb": cached,
                "free_mb": free,
                "total_mb": total,
            }
        except Exception as e:
            logger.warning(f"Failed to get GPU memory usage: {e}")
            return {"allocated_mb": 0, "cached_mb": 0, "free_mb": 0}

    def clear_cache(self) -> None:
        """Clear GPU cache."""
        if not self.has_gpu:
            return

        try:
            import torch
            torch.cuda.empty_cache()
            gc.collect()
            logger.info("GPU cache cleared")
        except Exception as e:
            logger.warning(f"Failed to clear GPU cache: {e}")

    def is_vram_available(self, required_mb: float) -> bool:
        """
        Check if enough VRAM is available.

        Args:
            required_mb: Required memory in MB

        Returns:
            True if enough memory available
        """
        usage = self.get_memory_usage()
        return usage.get("free_mb", 0) >= required_mb


class GPUOptimizer:
    """
    GPU optimizer for 3060 Laptop.

    Optimizes batch sizes, precision, and memory management.
    """

    def __init__(self, config: Optional[GPUConfig] = None):
        """
        Initialize GPU optimizer.

        Args:
            config: GPU optimization config
        """
        self.config = config or GPUConfig()
        self.monitor = GPUMonitor()

        # Validate configuration
        if not self.monitor.has_gpu:
            logger.warning("No GPU available, optimization will be limited")
            self.config.use_fp16 = False

    def optimize_batch_size(
        self,
        num_items: int,
        item_size_mb: float = 1.0,
        safety_factor: float = 0.8,
    ) -> int:
        """
        Calculate optimal batch size for current VRAM.

        Args:
            num_items: Total number of items to process
            item_size_mb: Estimated size per item in MB
            safety_factor: Safety factor (0-1) to avoid OOM

        Returns:
            Optimal batch size
        """
        if not self.monitor.has_gpu:
            return min(self.config.max_batch_size, num_items)

        # Get available memory
        usage = self.monitor.get_memory_usage()
        available_mb = usage.get("free_mb", 0) * safety_factor

        # Calculate batch size based on available memory
        max_batch = int(available_mb / item_size_mb)
        optimal_batch = min(max_batch, self.config.max_batch_size, num_items)

        logger.info(
            f"Optimal batch size: {optimal_batch} "
            f"(available: {available_mb:.0f}MB, per-item: {item_size_mb:.1f}MB)"
        )

        return max(1, optimal_batch)

    def batch_embeddings(
        self,
        texts: List[str],
        embedding_func,
        estimated_embedding_size_mb: float = 0.5,
    ) -> List[List[float]]:
        """
        Process embeddings in optimal batches.

        Args:
            texts: List of texts to embed
            embedding_func: Function that takes list of texts and returns embeddings
            estimated_embedding_size_mb: Estimated size per embedding

        Returns:
            List of embeddings
        """
        if not texts:
            return []

        # Calculate optimal batch size
        batch_size = self.optimize_batch_size(
            num_items=len(texts),
            item_size_mb=estimated_embedding_size_mb,
        )

        logger.info(f"Processing {len(texts)} embeddings in batches of {batch_size}")

        # Process in batches
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]

            # Check VRAM before processing
            if self.config.enable_monitoring:
                usage = self.monitor.get_memory_usage()
                logger.debug(
                    f"Batch {i // batch_size + 1}: "
                    f"VRAM {usage.get('allocated_mb', 0):.0f}MB / "
                    f"{usage.get('total_mb', 0):.0f}MB"
                )

            # Process batch
            try:
                embeddings = embedding_func(batch)
                all_embeddings.extend(embeddings)
            except RuntimeError as e:
                if "out of memory" in str(e).lower():
                    logger.error("GPU OOM! Clearing cache and retrying with smaller batch")
                    self.monitor.clear_cache()

                    # Retry with half batch size
                    half_batch = batch_size // 2
                    for j in range(0, len(batch), half_batch):
                        sub_batch = batch[j:j + half_batch]
                        embeddings = embedding_func(sub_batch)
                        all_embeddings.extend(embeddings)
                else:
                    raise

            # Clear cache periodically
            if (i // batch_size + 1) % 10 == 0:
                self.monitor.clear_cache()

        return all_embeddings

    def check_model_quantization(self, model_name: str) -> Dict[str, Any]:
        """
        Check if model is properly quantized for 3060.

        Args:
            model_name: Ollama model name

        Returns:
            Dict with recommendations
        """
        recommendations = {
            "model": model_name,
            "quantization": None,
            "recommended": False,
            "reason": "",
        }

        # Check if model has quantization suffix
        if any(q in model_name.lower() for q in ["q4", "q4_k_m", "q5", "q5_k_m"]):
            recommendations["quantization"] = "Q4/Q5"
            recommendations["recommended"] = True
            recommendations["reason"] = "Good quantization for 3060 (balanced quality/performance)"
        elif "q8" in model_name.lower():
            recommendations["quantization"] = "Q8"
            recommendations["recommended"] = False
            recommendations["reason"] = "Q8 may be too large for 3060 6GB VRAM, consider Q4_K_M"
        elif "fp16" in model_name.lower():
            recommendations["quantization"] = "FP16"
            recommendations["recommended"] = False
            recommendations["reason"] = "FP16 will use more VRAM, prefer Q4_K_M for 3060"
        else:
            recommendations["quantization"] = "Unknown/FP32"
            recommendations["recommended"] = False
            recommendations["reason"] = f"Use quantized model (e.g., {model_name}:q4_k_m) for 3060"

        return recommendations

    def get_optimization_summary(self) -> Dict[str, Any]:
        """
        Get summary of GPU optimization status.

        Returns:
            Summary dict with GPU info and recommendations
        """
        summary = {
            "gpu_available": self.monitor.has_gpu,
            "gpu_info": self.monitor.gpu_info,
            "config": {
                "max_batch_size": self.config.max_batch_size,
                "use_fp16": self.config.use_fp16,
                "target_vram_mb": self.config.target_vram_mb,
            },
        }

        if self.monitor.has_gpu:
            usage = self.monitor.get_memory_usage()
            summary["current_usage"] = usage

            # Add recommendations
            summary["recommendations"] = []

            if usage.get("allocated_mb", 0) > self.config.target_vram_mb:
                summary["recommendations"].append(
                    f"VRAM usage ({usage['allocated_mb']:.0f}MB) exceeds target "
                    f"({self.config.target_vram_mb}MB). Consider reducing batch size or using quantized models."
                )

            if not self.config.use_fp16:
                summary["recommendations"].append(
                    "FP16 is disabled. Enable it for faster inference on 3060."
                )

        return summary

    def cleanup(self) -> None:
        """Clean up GPU resources."""
        if self.monitor.has_gpu:
            self.monitor.clear_cache()
            logger.info("GPU resources cleaned up")
