# RAG Optimization Package

Performance optimization modules for RAG system on 3060 Laptop GPU.

## Modules

### 1. `gpu_optimizer.py`
GPU optimization for 3060 Laptop (6GB VRAM):
- VRAM monitoring and management
- Batch size optimization
- FP16 precision support
- Model quantization recommendations

### 2. `cpu_optimizer.py`
CPU optimization for parallel processing:
- Thread pool management (12 threads for 16 cores)
- Process pool for CPU-bound tasks
- Parallel retrieval
- Vectorized scoring

### 3. `memory_optimizer.py`
Memory optimization with caching:
- LRU embedding cache (2GB limit)
- Batch document loading
- Streaming for large files
- Memory profiling decorator

### 4. `index_optimizer.py`
FAISS index optimization:
- HNSW for fast approximate search
- Quantization (SQ8 = 2-3x reduction)
- Incremental indexing
- Index persistence

### 5. `api_optimizer.py`
FastAPI performance optimization:
- Response compression (gzip)
- Connection pooling
- Request batching
- Response caching

## Quick Start

```python
from rag.optimization import (
    GPUOptimizer,
    CPUOptimizer,
    MemoryOptimizer,
    IndexOptimizer,
    APIOptimizer,
)

# GPU
gpu_opt = GPUOptimizer()
batch_size = gpu_opt.optimize_batch_size(num_items=1000, item_size_mb=0.5)

# CPU
cpu_opt = CPUOptimizer()
results = cpu_opt.parallel_map(func, items)

# Memory
mem_opt = MemoryOptimizer()
mem_opt.cache_embedding("text", embedding)

# Index
idx_opt = IndexOptimizer()
idx_opt.build_index(embeddings)
doc_ids, scores = idx_opt.search(query, top_k=5)

# API
api_opt = APIOptimizer()
compressed = api_opt.compress_response(response_bytes)
```

## Configuration

Use `configs/optimized.yaml` for 3060 Laptop settings:

```yaml
optimization:
  gpu:
    max_batch_size: 32
    target_vram_mb: 5120
  cpu:
    num_threads: 12
  memory:
    max_cache_size_mb: 2048
  index:
    index_type: hnsw
    quantization: sq8
```

## Testing

```bash
pytest tests/unit/optimization/ -v
```

## Benchmarking

```bash
python run_benchmark.py --output-dir=data/benchmark
```

## Documentation

See `docs/OPTIMIZATION.md` for complete documentation.
