"""
Performance optimization package for RAG system.

Optimized for 3060 Laptop GPU (6GB VRAM), 8 cores, 16 threads, 32GB RAM.

Modules:
- gpu_optimizer: GPU memory and batch optimization
- cpu_optimizer: CPU parallel processing optimization
- memory_optimizer: Memory and cache management
- index_optimizer: FAISS index optimization with quantization
- api_optimizer: FastAPI performance optimization
"""

from .gpu_optimizer import GPUOptimizer, GPUMonitor
from .cpu_optimizer import CPUOptimizer, CPUMonitor
from .memory_optimizer import MemoryOptimizer, MemoryMonitor
from .index_optimizer import IndexOptimizer, IndexType, QuantizationType
from .api_optimizer import APIOptimizer

__all__ = [
    "GPUOptimizer",
    "GPUMonitor",
    "CPUOptimizer",
    "CPUMonitor",
    "MemoryOptimizer",
    "MemoryMonitor",
    "IndexOptimizer",
    "IndexType",
    "QuantizationType",
    "APIOptimizer",
]
