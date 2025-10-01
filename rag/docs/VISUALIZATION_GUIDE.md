# Vector Space Visualization Guide

Complete guide to the RAG system's vector space visualization capabilities.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Components](#components)
- [API Endpoints](#api-endpoints)
- [Usage Examples](#usage-examples)
- [Configuration](#configuration)
- [Frontend Integration](#frontend-integration)
- [Performance Considerations](#performance-considerations)

## Overview

The visualization system provides tools to understand your RAG system's document embeddings, clusters, and query-document relationships through interactive 2D/3D visualizations.

### Key Features

- **Dimensionality Reduction**: Project high-dimensional embeddings to 2D/3D space
  - t-SNE: Preserves local structure, great for visualization
  - UMAP: Fast, preserves global + local structure
  - PCA: Fast baseline, linear projection

- **Clustering Analysis**: Automatically group similar documents
  - K-means clustering with auto-detection
  - DBSCAN for density-based clustering
  - Topic extraction using TF-IDF or LLM

- **Query Mapping**: Visualize query-document relationships
  - Query position in document space
  - Top-K similar documents with scores
  - Similarity distribution analysis

- **Data Export**: Generate visualization-ready JSON
  - Scatter plots (2D/3D)
  - Cluster graphs
  - Similarity heatmaps
  - D3.js force-directed graphs

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Visualization API                 │
│  ┌──────────────┬──────────────┬──────────────┬───────────┐ │
│  │ Projection   │ Clustering   │ Query Map    │ Heatmap   │ │
│  │ Endpoints    │ Endpoints    │ Endpoints    │ Endpoints │ │
│  └──────────────┴──────────────┴──────────────┴───────────┘ │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────┴──────────────────────────────────┐
│                   Visualization Components                    │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ Embedding        │  │ Cluster          │                 │
│  │ Projector        │  │ Analyzer         │                 │
│  │ (t-SNE/UMAP/PCA) │  │ (K-means/DBSCAN) │                 │
│  └──────────────────┘  └──────────────────┘                 │
│  ┌──────────────────┐  ┌──────────────────┐                 │
│  │ Similarity       │  │ Viz Data         │                 │
│  │ Mapper           │  │ Generator        │                 │
│  │ (Query mapping)  │  │ (JSON export)    │                 │
│  └──────────────────┘  └──────────────────┘                 │
└───────────────────────────┬──────────────────────────────────┘
                            │
┌───────────────────────────┴──────────────────────────────────┐
│                 Document Embeddings + Metadata                │
│           (from EmbeddingRetriever in RAG pipeline)           │
└───────────────────────────────────────────────────────────────┘
```

## Components

### 1. EmbeddingProjector

Projects high-dimensional embeddings to 2D/3D for visualization.

**Methods:**
- `t-SNE`: t-Distributed Stochastic Neighbor Embedding
  - Best for: Visualization quality, preserving local structure
  - Slower on large datasets (>5K documents)
  - Parameters: `perplexity` (5-50), `max_iter` (250-5000)

- `UMAP`: Uniform Manifold Approximation and Projection
  - Best for: Large datasets, preserving global + local structure
  - Faster than t-SNE, scalable
  - Parameters: `n_neighbors` (2-100), `min_dist` (0.0-0.99)

- `PCA`: Principal Component Analysis
  - Best for: Speed, baseline comparison
  - Linear projection only
  - No parameters needed

**Features:**
- Automatic caching (configurable TTL)
- Perplexity/n_neighbors adjustment for small datasets
- Recommended method selection based on data size

**Example:**
```python
from rag.visualization import EmbeddingProjector

projector = EmbeddingProjector(
    cache_dir="data/cache/projections",
    cache_ttl_hours=24,
    random_state=42
)

# Project to 2D using UMAP
coords_2d = projector.project(
    embeddings,
    method="umap",
    n_components=2,
    n_neighbors=15
)
```

### 2. ClusterAnalyzer

Performs clustering and topic extraction.

**Methods:**
- `kmeans`: Fixed number of clusters (or auto-detect)
  - Best for: Known number of topics, spherical clusters
  - Fast, deterministic
  - Parameters: `n_clusters` (None = auto-detect)

- `dbscan`: Density-based clustering
  - Best for: Unknown cluster count, irregular shapes
  - Identifies outliers automatically
  - Parameters: `eps`, `min_samples`

**Topic Extraction:**
- `tfidf`: TF-IDF based keywords
  - Fast, no external dependencies
  - Returns top N terms per cluster

- `llm`: LLM-generated descriptions
  - Requires Ollama
  - Returns human-readable descriptions + themes

**Quality Metrics:**
- Silhouette score (-1 to 1, higher is better)
- Davies-Bouldin score (lower is better)
- Cluster size distribution
- Outlier detection

**Example:**
```python
from rag.visualization import ClusterAnalyzer

analyzer = ClusterAnalyzer(random_state=42)

# Cluster documents
clusters = analyzer.cluster(
    embeddings,
    documents,
    method="kmeans",
    n_clusters=None  # Auto-detect
)

# Extract topics using LLM
topics = analyzer.extract_topics(
    clusters,
    documents,
    method="llm",
    top_n=5
)

print(f"Found {clusters['n_clusters']} clusters")
print(f"Silhouette score: {clusters['metrics']['silhouette_score']:.3f}")
```

### 3. SimilarityMapper

Maps queries to document space and computes similarities.

**Features:**
- Query embedding projection to 2D/3D
- Top-K similar document retrieval
- Similarity distribution analysis
- Pairwise similarity matrices
- Near-duplicate detection

**Metrics:**
- `cosine`: Cosine similarity (0-1, normalized)
- `euclidean`: Euclidean distance converted to similarity

**Example:**
```python
from rag.visualization import SimilarityMapper

mapper = SimilarityMapper(metric="cosine")

# Map query to document space
query_result = mapper.map_query(
    query="How to analyze SpaghettiChart?",
    doc_embeddings=embeddings,
    documents=documents,
    top_k=10,
    projected_coords=coords_2d  # From projector
)

print(f"Query position: {query_result['query_coords']}")
print(f"Top match: {query_result['similar_docs'][0]['doc_id']}")
print(f"Similarity: {query_result['similar_docs'][0]['similarity_score']:.3f}")
```

### 4. VizDataGenerator

Generates visualization-ready JSON for frontend frameworks.

**Supported Formats:**
- Scatter plots (2D/3D) for Plotly/D3.js
- Cluster graphs with topics
- Similarity heatmaps
- D3.js force-directed graphs

**Features:**
- Automatic data sampling for large corpora
- Numpy type conversion for JSON serialization
- Metadata enrichment
- Size optimization

**Example:**
```python
from rag.visualization import VizDataGenerator

generator = VizDataGenerator(
    max_documents=10000,
    include_text_preview=True,
    preview_length=200
)

# Generate scatter plot data
scatter_data = generator.generate_scatter_plot(
    coords_2d,
    documents,
    clusters=clusters,
    query_result=query_result,
    metadata_fields=["doc_id", "filename", "chapter"]
)

# Export to JSON
generator.export_json(scatter_data, "data/viz/scatter_plot.json")
```

## API Endpoints

### Initialize Visualization

```bash
POST /api/viz/initialize?corpus_path=data/corpus.jsonl
```

Initializes visualization system with corpus data.

**Response:**
```json
{
  "status": "initialized",
  "num_documents": 1500,
  "components": {
    "projector": true,
    "cluster_analyzer": true,
    "similarity_mapper": true,
    "viz_generator": true
  }
}
```

### Get Projection

```bash
POST /api/viz/projection
Content-Type: application/json

{
  "method": "umap",
  "n_components": 2,
  "n_documents": 1000,
  "n_neighbors": 15
}
```

Projects embeddings to 2D/3D space.

**Response:**
```json
{
  "type": "scatter_plot",
  "dimensions": 2,
  "points": [
    {
      "id": 0,
      "x": 12.34,
      "y": -5.67,
      "cluster": 0,
      "doc_id": "doc_0",
      "filename": "chapter1.txt",
      "preview": "This is the beginning..."
    }
  ],
  "metadata": {
    "num_points": 1000,
    "generation_time": "2025-10-01T12:00:00"
  }
}
```

### Get Available Methods

```bash
GET /api/viz/projection/methods
```

Returns available projection methods with descriptions and parameters.

### Cluster Analysis

```bash
POST /api/viz/clusters
Content-Type: application/json

{
  "method": "kmeans",
  "n_clusters": null,
  "topic_method": "llm",
  "top_n_terms": 5
}
```

Performs clustering and topic extraction.

**Response:**
```json
{
  "clusters": {
    "n_clusters": 5,
    "labels": [0, 1, 0, 2, ...],
    "cluster_sizes": {"0": 300, "1": 250, ...},
    "metrics": {
      "silhouette_score": 0.42,
      "davies_bouldin_score": 1.23
    }
  },
  "topics": {
    "0": {
      "description": "Mathematical concepts and equations",
      "themes": ["mathematics", "equations", "calculus", "proofs", "theorems"],
      "size": 300
    }
  },
  "visualization": {
    "type": "cluster_graph",
    "nodes": [...]
  }
}
```

### Map Query

```bash
POST /api/viz/query-map
Content-Type: application/json

{
  "query": "How to analyze SpaghettiChart?",
  "top_k": 10,
  "include_distribution": true
}
```

Maps query to document space and finds similar documents.

**Response:**
```json
{
  "type": "query_visualization",
  "query": "How to analyze SpaghettiChart?",
  "position": [12.5, -3.2],
  "similar_docs": [
    {
      "doc_id": "doc_42",
      "similarity_score": 0.89,
      "coords": [12.3, -3.1],
      "preview": "SpaghettiChart analysis involves..."
    }
  ],
  "distribution": {
    "mean": 0.35,
    "std": 0.12,
    "min": 0.05,
    "max": 0.89
  }
}
```

### Generate Heatmap

```bash
POST /api/viz/similarity-heatmap
Content-Type: application/json

{
  "sample_size": 100
}
```

Generates similarity heatmap (sampled for performance).

### Export Visualization Pack

```bash
POST /api/viz/export?output_dir=data/viz
```

Exports complete visualization data pack:
- scatter_plot.json
- cluster_graph.json
- heatmap.json
- force_graph.json

### Clear Cache

```bash
DELETE /api/viz/cache
```

Clears all cached projections.

## Usage Examples

### Complete Workflow

```python
import requests

base_url = "http://localhost:8000"

# 1. Initialize visualization
response = requests.post(
    f"{base_url}/api/viz/initialize",
    params={"corpus_path": "data/corpus.quality.jsonl"}
)
print(response.json())

# 2. Get 2D projection using UMAP
response = requests.post(
    f"{base_url}/api/viz/projection",
    json={
        "method": "umap",
        "n_components": 2,
        "n_neighbors": 15
    }
)
scatter_data = response.json()

# 3. Perform clustering
response = requests.post(
    f"{base_url}/api/viz/clusters",
    json={
        "method": "kmeans",
        "n_clusters": None,  # Auto-detect
        "topic_method": "llm",
        "top_n_terms": 5
    }
)
cluster_data = response.json()

# 4. Map a query
response = requests.post(
    f"{base_url}/api/viz/query-map",
    json={
        "query": "What is the Eddington luminosity limit?",
        "top_k": 10
    }
)
query_viz = response.json()

# 5. Export all visualizations
response = requests.post(
    f"{base_url}/api/viz/export",
    params={"output_dir": "data/visualization"}
)
files = response.json()["files"]
print(f"Exported: {files}")
```

### Python Library Usage

```python
from rag.visualization import (
    EmbeddingProjector,
    ClusterAnalyzer,
    SimilarityMapper,
    VizDataGenerator
)
from rag.retrieval import EmbeddingRetriever
from rag.core.config import load_config

# Load configuration
config = load_config("configs/default.yaml")

# Get embeddings from retriever
retriever = EmbeddingRetriever(config.ollama)
retriever.add_documents(documents)
embeddings = retriever.embeddings

# 1. Project to 2D
projector = EmbeddingProjector(
    cache_dir="data/cache/projections",
    cache_ttl_hours=24
)
coords_2d = projector.project(embeddings, method="umap", n_components=2)

# 2. Cluster documents
analyzer = ClusterAnalyzer(ollama_config=config.ollama)
clusters = analyzer.cluster(
    embeddings,
    documents,
    method="kmeans",
    n_clusters=None
)

# 3. Extract topics
topics = analyzer.extract_topics(
    clusters,
    documents,
    method="llm",
    top_n=5
)

# 4. Generate visualization data
generator = VizDataGenerator()
scatter_data = generator.generate_scatter_plot(
    coords_2d,
    documents,
    clusters=clusters
)

# 5. Export
generator.export_json(scatter_data, "data/viz/scatter.json")
```

## Configuration

### Projection Configuration

```yaml
projection:
  method: umap              # tsne/umap/pca
  n_components: 2           # 2 or 3
  cache_enabled: true
  cache_dir: data/cache/projections
  cache_ttl_hours: 24
  random_state: 42

  # t-SNE specific
  tsne_perplexity: 30.0
  tsne_max_iter: 1000
  tsne_learning_rate: 200.0

  # UMAP specific
  umap_n_neighbors: 15
  umap_min_dist: 0.1
```

### Clustering Configuration

```yaml
clustering:
  method: kmeans            # kmeans/dbscan/auto
  n_clusters: null          # null = auto-detect
  random_state: 42

  # K-means specific
  kmeans_max_iter: 300
  kmeans_n_init: 10

  # DBSCAN specific
  dbscan_eps: 0.5
  dbscan_min_samples: 5

  # Topic extraction
  topic_method: tfidf       # tfidf/llm
  top_n_terms: 5
```

### Similarity Configuration

```yaml
similarity:
  metric: cosine            # cosine/euclidean
  top_k: 10
  heatmap_sample_size: 100
```

### General Settings

```yaml
max_documents: 10000        # Sample if exceeded
include_text_preview: true
preview_length: 200
output_dir: data/visualization
```

## Frontend Integration

### Plotly (Recommended for 2D/3D Scatter)

```javascript
// Fetch scatter plot data
const response = await fetch('http://localhost:8000/api/viz/projection', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    method: 'umap',
    n_components: 3
  })
});

const data = await response.json();

// Render with Plotly
const trace = {
  x: data.points.map(p => p.x),
  y: data.points.map(p => p.y),
  z: data.points.map(p => p.z),
  mode: 'markers',
  marker: {
    size: 3,
    color: data.points.map(p => p.cluster),
    colorscale: 'Viridis'
  },
  text: data.points.map(p => p.preview),
  type: 'scatter3d'
};

Plotly.newPlot('viz-container', [trace]);
```

### D3.js (For Force-Directed Graphs)

```javascript
// Fetch force graph data
const response = await fetch('http://localhost:8000/api/viz/export?output_dir=data/viz');
const files = await response.json();

// Load force graph
const graph = await fetch(files.force_graph).then(r => r.json());

// Render with D3.js
const simulation = d3.forceSimulation(graph.nodes)
  .force("link", d3.forceLink(graph.links).id(d => d.id))
  .force("charge", d3.forceManyBody().strength(-100))
  .force("center", d3.forceCenter(width / 2, height / 2));

// ... D3.js rendering code
```

### Recharts (For Cluster Statistics)

```javascript
// Fetch cluster data
const response = await fetch('http://localhost:8000/api/viz/clusters', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({method: 'kmeans', topic_method: 'llm'})
});

const data = await response.json();

// Prepare data for bar chart
const chartData = Object.entries(data.clusters.cluster_sizes).map(([id, size]) => ({
  cluster: `Cluster ${id}`,
  documents: size,
  topic: data.topics[id]?.description || 'Unknown'
}));

// Render with Recharts
<BarChart data={chartData}>
  <Bar dataKey="documents" fill="#8884d8" />
  <XAxis dataKey="cluster" />
  <YAxis />
  <Tooltip content={<CustomTooltip />} />
</BarChart>
```

## Performance Considerations

### Dataset Size Recommendations

| Documents | Method      | Expected Time | Memory   |
|-----------|-------------|---------------|----------|
| < 1,000   | t-SNE       | ~30s          | < 500MB  |
| 1K - 5K   | UMAP        | ~1-2min       | ~1GB     |
| 5K - 10K  | UMAP        | ~3-5min       | ~2GB     |
| 10K - 50K | PCA + UMAP  | ~10-15min     | ~5GB     |
| > 50K     | Sample first| Variable      | ~10GB+   |

### Optimization Tips

1. **Use Caching**
   - Enable projection caching (24h TTL by default)
   - Reuse projections for different visualizations

2. **Sample Large Datasets**
   - Set `n_documents` parameter to sample before projection
   - Use `max_documents` in VizDataGenerator

3. **Choose Right Method**
   - PCA: Fast baseline for exploratory analysis
   - UMAP: Best balance of speed and quality
   - t-SNE: Only for final, publication-quality visualizations

4. **Parallelize When Possible**
   - Clustering can be parallelized (K-means uses multiple cores)
   - Topic extraction with LLM is sequential (Ollama limitation)

5. **Heatmap Sampling**
   - Always sample for heatmaps (max 500x500)
   - Use `sample_size` parameter

### Memory Management

```python
# For large datasets (>10K documents)
config = VisualizationConfig(
    max_documents=5000,  # Sample to 5K
    include_text_preview=False,  # Reduce memory
    preview_length=100
)

# Use PCA first for quick overview
coords_pca = projector.project(embeddings, method="pca", n_components=2)

# Then use UMAP on subset
sample_indices = np.random.choice(len(embeddings), 5000, replace=False)
coords_umap = projector.project(
    embeddings[sample_indices],
    method="umap",
    n_components=2
)
```

## Troubleshooting

### UMAP Not Available

```bash
# Install UMAP
pip install umap-learn

# Or use alternative
POST /api/viz/projection
{"method": "pca"}  # Fallback to PCA
```

### Clustering Quality Poor

```python
# Try different number of clusters
for n in [3, 5, 8, 10]:
    clusters = analyzer.cluster(embeddings, documents, n_clusters=n)
    print(f"n={n}: silhouette={clusters['metrics']['silhouette_score']:.3f}")

# Or use elbow method (automatic)
clusters = analyzer.cluster(embeddings, documents, n_clusters=None)
```

### Projection Too Slow

```python
# Use PCA for quick preview
coords = projector.project(embeddings, method="pca", n_components=2)

# Or reduce dataset
indices = np.random.choice(len(embeddings), 1000, replace=False)
coords = projector.project(embeddings[indices], method="tsne", n_components=2)
```

### Memory Issues

```python
# Clear caches
projector.clear_cache()

# Reduce max_documents
generator = VizDataGenerator(max_documents=1000)

# Process in batches
batch_size = 1000
for i in range(0, len(embeddings), batch_size):
    batch = embeddings[i:i+batch_size]
    # Process batch...
```

## Advanced Features

### Custom Colorscales

```python
# Generate scatter plot with custom cluster colors
scatter_data = generator.generate_scatter_plot(coords_2d, documents, clusters)

# Map clusters to colors in frontend
cluster_colors = {
    0: '#FF6B6B',  # Red
    1: '#4ECDC4',  # Teal
    2: '#45B7D1',  # Blue
    3: '#FFA07A',  # Orange
}
```

### Incremental Updates

```python
# Add new documents without full recomputation
new_embeddings = retriever.embed([new_doc])

# Project new embeddings using existing projection
# (requires storing projection model - future feature)
```

### Interactive Filtering

```python
# Filter by cluster
cluster_id = 2
filtered_docs = [doc for i, doc in enumerate(documents)
                 if clusters['labels'][i] == cluster_id]

# Generate visualization for filtered subset
scatter_data = generator.generate_scatter_plot(
    coords_2d[clusters['labels'] == cluster_id],
    filtered_docs
)
```

## References

- [t-SNE Paper](https://www.jmlr.org/papers/volume9/vandermaaten08a/vandermaaten08a.pdf)
- [UMAP Documentation](https://umap-learn.readthedocs.io/)
- [scikit-learn Clustering](https://scikit-learn.org/stable/modules/clustering.html)
- [Plotly Python](https://plotly.com/python/)
- [D3.js Force Layout](https://d3js.org/d3-force)
