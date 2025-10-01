# Vector Space Visualization

This guide covers the RAG system's visualization capabilities for understanding document embeddings, retrieval quality, and semantic relationships.

## Overview

The visualization system provides:

- **2D/3D vector space plots** using t-SNE and UMAP
- **Retrieval visualization** showing query-document relationships
- **Cluster analysis** identifying document groups
- **Interactive plots** with Plotly
- **Export capabilities** (HTML, PNG, JSON)

## Quick Start

### Visualize Your Corpus

```python
from rag.visualization.visualizer import VectorSpaceVisualizer
from rag.core.config import load_config

config = load_config("configs/default.yaml")
visualizer = VectorSpaceVisualizer(config)

# Load corpus and embeddings
await visualizer.load_corpus("data/enriched/corpus.jsonl")
await visualizer.compute_embeddings()

# Create 2D visualization
fig = await visualizer.plot_2d(
    method="umap",
    color_by="category",
    title="Document Embedding Space"
)

# Save as HTML
visualizer.save_html(fig, "visualizations/corpus_2d.html")
```

### Visualize Retrieval

```python
# Visualize how retrieval works for a query
fig = await visualizer.visualize_retrieval(
    query="What is machine learning?",
    top_k=10,
    method="umap"
)

visualizer.save_html(fig, "visualizations/retrieval.html")
```

## Core Features

### 1. Dimensionality Reduction

#### t-SNE (t-Distributed Stochastic Neighbor Embedding)

**Best for**: Preserving local structure, cluster visualization

**Usage**:

```python
fig = await visualizer.plot_2d(
    method="tsne",
    perplexity=30,  # 5-50, higher = more global structure
    n_iter=1000,
    random_state=42
)
```

**Parameters**:
- `perplexity`: Balance between local and global structure (5-50)
- `n_iter`: Number of iterations (1000-5000)
- `learning_rate`: Step size (10-1000, auto by default)

**When to use**:
- Visualizing document clusters
- Understanding semantic groups
- Small to medium datasets (< 10k documents)

#### UMAP (Uniform Manifold Approximation and Projection)

**Best for**: Preserving global structure, faster than t-SNE, scalable

**Usage**:

```python
fig = await visualizer.plot_2d(
    method="umap",
    n_neighbors=15,  # 5-50, higher = more global
    min_dist=0.1,    # 0.0-1.0, lower = tighter clusters
    metric="cosine"
)
```

**Parameters**:
- `n_neighbors`: Number of neighbors to consider (5-50)
- `min_dist`: Minimum distance between points (0.0-1.0)
- `metric`: Distance metric (cosine, euclidean, etc.)

**When to use**:
- Large datasets (> 10k documents)
- Need faster computation
- Want to preserve global structure
- Multiple visualizations (more stable)

### 2. 2D Visualization

```python
fig = await visualizer.plot_2d(
    method="umap",
    color_by="category",  # or "cluster", "doc_id", None
    hover_data=["doc_id", "title", "category"],
    title="Document Embedding Space (2D)",
    width=1200,
    height=800
)

# Interactive HTML with zoom, pan, hover
visualizer.save_html(fig, "output.html")
```

**Features**:
- Interactive tooltips showing document metadata
- Color-coded by category or cluster
- Zoom and pan
- Click to see full document text

### 3. 3D Visualization

```python
fig = await visualizer.plot_3d(
    method="umap",
    color_by="cluster",
    hover_data=["doc_id", "title"],
    title="Document Embedding Space (3D)"
)

visualizer.save_html(fig, "output_3d.html")
```

**Benefits**:
- Better separation of clusters
- More visual information
- Rotate and explore in 3D

### 4. Retrieval Visualization

**Purpose**: Visualize how retrieval works for a specific query.

```python
fig = await visualizer.visualize_retrieval(
    query="What is machine learning?",
    top_k=10,
    method="umap",
    show_all_docs=True  # Show all documents, highlight retrieved
)
```

**What it shows**:
- Query point (red star)
- Retrieved documents (green circles, sized by score)
- Other documents (gray circles)
- Semantic distance from query

**Use cases**:
- Debugging retrieval quality
- Understanding why certain documents are retrieved
- Identifying retrieval failures

### 5. Cluster Analysis

```python
# Perform clustering
clusters = await visualizer.cluster_documents(
    n_clusters=5,
    method="kmeans"  # or "hdbscan", "agglomerative"
)

# Visualize clusters
fig = await visualizer.plot_clusters(
    clusters=clusters,
    method="umap",
    show_centroids=True
)

# Get cluster statistics
stats = visualizer.get_cluster_stats(clusters)
print(stats)
# {
#     "cluster_0": {
#         "size": 45,
#         "top_terms": ["machine", "learning", "data"],
#         "avg_embedding": [...]
#     },
#     ...
# }
```

**Clustering Methods**:

**K-Means**: Fixed number of clusters, fast

```python
clusters = await visualizer.cluster_documents(
    n_clusters=5,
    method="kmeans"
)
```

**HDBSCAN**: Automatic number of clusters, handles noise

```python
clusters = await visualizer.cluster_documents(
    method="hdbscan",
    min_cluster_size=10,
    min_samples=5
)
```

**Agglomerative**: Hierarchical clustering

```python
clusters = await visualizer.cluster_documents(
    n_clusters=5,
    method="agglomerative",
    linkage="ward"
)
```

### 6. Semantic Similarity Heatmap

```python
# Compute similarity matrix
similarity_matrix = await visualizer.compute_similarity_matrix(
    doc_ids=["doc1", "doc2", "doc3", "doc4", "doc5"]
)

# Plot heatmap
fig = visualizer.plot_similarity_heatmap(
    similarity_matrix,
    doc_ids=["doc1", "doc2", "doc3", "doc4", "doc5"],
    title="Document Similarity"
)
```

**Use cases**:
- Finding duplicate or near-duplicate documents
- Understanding document relationships
- Identifying semantic groups

### 7. Query-Document Distance

```python
# Plot distance distribution
fig = await visualizer.plot_query_distances(
    query="What is machine learning?",
    top_k=50,
    show_distribution=True
)
```

**What it shows**:
- Histogram of distances from query to all documents
- Retrieved documents marked
- Distance threshold for retrieval

### 8. Embedding Space Coverage

```python
# Analyze embedding space coverage
coverage = await visualizer.analyze_coverage(
    method="umap",
    grid_size=20
)

# Visualize coverage
fig = visualizer.plot_coverage(coverage)
```

**Use cases**:
- Identifying gaps in corpus
- Understanding corpus diversity
- Planning corpus expansion

## Advanced Features

### Compare Retrieval Methods

```python
# Compare TF-IDF vs Embedding retrieval
fig = await visualizer.compare_retrievers(
    query="What is machine learning?",
    retrievers=["tfidf", "embedding", "hybrid"],
    top_k=10
)
```

### Temporal Evolution

```python
# Visualize how corpus evolves over time
fig = await visualizer.plot_temporal(
    time_field="created_at",
    method="umap",
    animate=True
)
```

### Multi-Query Analysis

```python
# Analyze multiple queries at once
queries = [
    "What is machine learning?",
    "Explain deep learning",
    "What is AI?"
]

fig = await visualizer.visualize_multi_query(
    queries=queries,
    top_k=5,
    method="umap"
)
```

## Example Use Cases

### 1. Debug Retrieval Quality

```python
# Question: Why is retrieval failing for this query?
query = "Explain the approval hierarchy for PS-002"

# Visualize retrieval
fig = await visualizer.visualize_retrieval(
    query=query,
    top_k=10,
    show_all_docs=True
)

# Analysis:
# - Are retrieved docs close to query in embedding space?
# - Are better docs being missed?
# - Is query embedding in the right region?
```

### 2. Understand Corpus Structure

```python
# Cluster analysis
clusters = await visualizer.cluster_documents(
    method="hdbscan",
    min_cluster_size=10
)

# Visualize
fig = await visualizer.plot_clusters(clusters)

# Analysis:
# - How many semantic groups exist?
# - Are clusters well-separated?
# - Any outliers or noise?
```

### 3. Identify Corpus Gaps

```python
# Coverage analysis
coverage = await visualizer.analyze_coverage()

# Low coverage areas indicate:
# - Missing topics
# - Underrepresented domains
# - Areas to expand corpus
```

### 4. Compare Before/After Improvements

```python
# Before: Original embeddings
embeddings_before = load_embeddings("before.npy")
fig1 = visualizer.plot_2d(embeddings_before, title="Before")

# After: Improved embeddings
embeddings_after = load_embeddings("after.npy")
fig2 = visualizer.plot_2d(embeddings_after, title="After")

# Side-by-side comparison
```

## REST API

```bash
# Generate 2D visualization
POST /api/visualization/plot-2d
{
  "corpus_path": "data/corpus.jsonl",
  "method": "umap",
  "color_by": "category"
}

# Visualize retrieval
POST /api/visualization/retrieval
{
  "query": "What is X?",
  "top_k": 10,
  "method": "umap"
}

# Cluster analysis
POST /api/visualization/cluster
{
  "n_clusters": 5,
  "method": "kmeans"
}
```

## Configuration

```yaml
visualization:
  # Dimensionality reduction
  reduction:
    default_method: "umap"  # or "tsne"
    cache_reductions: true

  # UMAP settings
  umap:
    n_neighbors: 15
    min_dist: 0.1
    metric: "cosine"

  # t-SNE settings
  tsne:
    perplexity: 30
    n_iter: 1000
    learning_rate: "auto"

  # Plotting
  plot:
    default_width: 1200
    default_height: 800
    theme: "plotly_white"
    show_legend: true

  # Clustering
  clustering:
    default_method: "kmeans"
    n_clusters: 5
```

## Best Practices

1. **Use UMAP for large datasets**: Faster and more scalable than t-SNE
2. **Cache reductions**: Compute once, visualize multiple times
3. **Interactive HTML**: Better than static images for exploration
4. **Color by category**: Helps understand semantic structure
5. **Start with 2D**: Easier to interpret than 3D
6. **Validate clusters**: Check if they match domain knowledge
7. **Regular visualization**: Monitor corpus changes over time

## Troubleshooting

### Clusters Not Separating

**Problem**: All documents form one blob.

**Solutions**:
1. Increase `n_neighbors` (UMAP) or `perplexity` (t-SNE)
2. Try different reduction method
3. Check if corpus is too homogeneous
4. Use 3D instead of 2D

### Slow Computation

**Problem**: Visualization takes too long.

**Solutions**:
1. Use UMAP instead of t-SNE
2. Reduce number of documents (sample)
3. Enable caching
4. Lower `n_iter` for t-SNE

### Poor Retrieval Visualization

**Problem**: Retrieved docs not close to query.

**Solutions**:
1. Check if embeddings are correct
2. Verify retrieval is using embeddings
3. Try different reduction method
4. Check query embedding quality

## See Also

- [Analytics Guide](analytics.md) - Production monitoring
- [Evaluation Guide](evaluation.md) - Quality metrics
- [Advanced Retrieval](advanced_retrieval.md) - Improve retrieval
