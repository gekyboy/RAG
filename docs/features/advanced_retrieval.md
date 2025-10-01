# Advanced Retrieval Features

This guide covers the advanced retrieval capabilities of the RAG system, including query expansion, HyDE, context compression, and adaptive retrieval.

## Overview

The RAG system provides several advanced retrieval techniques that can significantly improve answer quality by retrieving more relevant context and reducing noise.

## Features

### 1. Query Expansion

**Purpose**: Generate multiple variations of the user's question to improve retrieval coverage.

**How it works**: Uses the LLM to generate semantically similar questions, then retrieves contexts for all variations.

**Usage**:

```python
from rag.retrieval.multi_query_retriever import MultiQueryRetriever
from rag.core.config import load_config

config = load_config("configs/default.yaml")
retriever = MultiQueryRetriever(config)

# Generate 3 variations of the query
results = await retriever.retrieve(
    query="What is the luminosity limit?",
    num_queries=3,
    top_k=5
)
```

**Configuration**:

```yaml
retrieval:
  multi_query:
    num_queries: 3  # Number of query variations
    top_k: 5        # Results per query
    merge_strategy: "rrf"  # Reciprocal Rank Fusion
```

**When to use**:
- Questions that could be phrased in multiple ways
- Domain-specific terminology with synonyms
- Complex questions requiring multiple perspectives

### 2. HyDE (Hypothetical Document Embeddings)

**Purpose**: Generate a hypothetical answer first, then search for similar documents.

**How it works**: Uses the LLM to generate a hypothetical document that would answer the question, then embeds and searches for similar real documents.

**Usage**:

```python
from rag.retrieval.hyde_retriever import HyDERetriever
from rag.core.config import load_config

config = load_config("configs/default.yaml")
retriever = HyDERetriever(config)

# Generate hypothetical document and retrieve
results = await retriever.retrieve(
    query="Explain the SpaghettiChart analysis process",
    top_k=5
)
```

**Configuration**:

```yaml
retrieval:
  hyde:
    temperature: 0.7  # Higher temperature for diversity
    max_tokens: 200   # Hypothetical document length
    top_k: 5
```

**When to use**:
- Complex analytical questions
- Questions about processes or methods
- When semantic search alone is insufficient

### 3. Context Compression

**Purpose**: Remove irrelevant information from retrieved contexts to improve answer quality.

**How it works**: Uses the LLM to extract only the relevant portions of each retrieved document given the query.

**Usage**:

```python
from rag.retrieval.compressor import ContextCompressor
from rag.core.config import load_config

config = load_config("configs/default.yaml")
compressor = ContextCompressor(config)

# Retrieve contexts with base retriever
contexts = await base_retriever.retrieve(query, top_k=10)

# Compress contexts
compressed = await compressor.compress(
    query="What is the luminosity limit?",
    contexts=contexts,
    target_length=500  # Max characters per context
)
```

**Configuration**:

```yaml
retrieval:
  compression:
    enabled: true
    target_length: 500  # Max characters per compressed context
    min_relevance: 0.3  # Filter out low-relevance contexts
```

**When to use**:
- Long retrieved documents with mixed content
- When you need to fit more context in the LLM window
- To improve answer accuracy by removing noise

### 4. Adaptive Retrieval

**Purpose**: Dynamically adjust retrieval strategy based on query characteristics.

**How it works**: Analyzes the query (complexity, type, domain) and selects the best retrieval approach.

**Usage**:

```python
from rag.retrieval.adaptive_retriever import AdaptiveRetriever
from rag.core.config import load_config

config = load_config("configs/default.yaml")
retriever = AdaptiveRetriever(config)

# Automatically selects best strategy
results = await retriever.retrieve(
    query="What are the differences between PS-001 and PS-002?",
    top_k=5
)
```

**Strategies**:
- **Simple queries**: TF-IDF/BM25 for fast keyword matching
- **Complex queries**: Query expansion + compression
- **Comparative queries**: Multi-query retrieval
- **Analytical queries**: HyDE retrieval

**Configuration**:

```yaml
retrieval:
  adaptive:
    enabled: true
    complexity_threshold: 10  # Words in query
    use_query_expansion: true
    use_compression: true
    use_hyde: true
```

**When to use**:
- Production systems with varied query types
- When you want automatic optimization
- To balance quality and performance

## Combining Techniques

You can combine multiple techniques for maximum effectiveness:

```python
from rag.retrieval.multi_query_retriever import MultiQueryRetriever
from rag.retrieval.compressor import ContextCompressor
from rag.core.config import load_config

config = load_config("configs/quality.yaml")

# Step 1: Multi-query retrieval (get more contexts)
multi_query = MultiQueryRetriever(config)
contexts = await multi_query.retrieve(query, num_queries=3, top_k=10)

# Step 2: Compress contexts (remove noise)
compressor = ContextCompressor(config)
compressed = await compressor.compress(query, contexts, target_length=500)

# Step 3: Use compressed contexts for generation
answer = await generator.generate(query, compressed)
```

## Performance Considerations

| Technique | Quality Gain | Speed | Use Case |
|-----------|-------------|-------|----------|
| Query Expansion | +15-20% | Slower (3x retrieval) | Complex questions |
| HyDE | +10-25% | Slower (LLM generation) | Analytical queries |
| Compression | +5-15% | Moderate (LLM extraction) | Long documents |
| Adaptive | Variable | Variable | General purpose |

## Configuration Examples

### Quality-Optimized

```yaml
retrieval:
  strategy: "adaptive"
  adaptive:
    use_query_expansion: true
    use_compression: true
    use_hyde: true
  multi_query:
    num_queries: 5
  compression:
    target_length: 800
```

### Speed-Optimized

```yaml
retrieval:
  strategy: "hybrid"  # TF-IDF + BM25 + Embedding only
  adaptive:
    enabled: false
  compression:
    enabled: false
```

### Balanced

```yaml
retrieval:
  strategy: "adaptive"
  adaptive:
    use_query_expansion: true
    use_compression: false  # Trade-off
    use_hyde: false
  multi_query:
    num_queries: 3
```

## Troubleshooting

### Low Quality Results

**Problem**: Advanced retrieval not improving quality.

**Solutions**:
1. Check if base retrieval is working properly
2. Verify corpus has sufficient relevant content
3. Increase `num_queries` for query expansion
4. Enable compression to remove noise
5. Check LLM temperature (lower for consistency)

### Slow Performance

**Problem**: Retrieval taking too long.

**Solutions**:
1. Disable HyDE (most expensive)
2. Reduce `num_queries` in multi-query
3. Disable compression if contexts are already clean
4. Use adaptive retrieval to skip advanced techniques for simple queries
5. Enable caching for repeated queries

### Inconsistent Results

**Problem**: Same query returns different results.

**Solutions**:
1. Lower LLM temperature to 0.1-0.3
2. Use deterministic retrieval (disable HyDE for those queries)
3. Enable result caching
4. Check if corpus is being modified between queries

## API Integration

All advanced retrieval features are available via the REST API:

```bash
# Query expansion
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is X?",
    "strategy": "multi_query",
    "num_queries": 3
  }'

# HyDE retrieval
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Explain Y",
    "strategy": "hyde"
  }'

# Adaptive (automatic)
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Your question",
    "strategy": "adaptive"
  }'
```

## Best Practices

1. **Start simple**: Begin with hybrid retrieval, add advanced techniques if needed
2. **Measure impact**: Use RAGAS evaluation to measure quality improvements
3. **Consider cost**: Advanced techniques increase latency and compute
4. **Cache results**: Enable caching for repeated queries
5. **Monitor performance**: Track latency per technique
6. **A/B test**: Compare configurations before deploying
7. **Domain-specific tuning**: Adjust thresholds based on your corpus

## See Also

- [Evaluation Guide](evaluation.md) - Measuring retrieval quality with RAGAS
- [Optimization Guide](optimization.md) - Performance tuning for retrieval
- [Configuration Reference](../CLAUDE.md) - Full configuration options
