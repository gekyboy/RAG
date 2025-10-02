"""
Direct test of visualization API without running server.

Tests the projection endpoint directly to ensure embeddings flow correctly.
"""

import sys
import os
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Add rag package to path
rag_path = Path(__file__).parent / "rag"
sys.path.insert(0, str(rag_path))

from rag.core.config import load_config
from rag.pipeline.query_pipeline import QueryPipeline
from rag.server.visualization_api import viz_state
from rag.visualization.embedding_projector import EmbeddingProjector
from rag.visualization.cluster_analyzer import ClusterAnalyzer
from rag.visualization.similarity_mapper import SimilarityMapper
from rag.visualization.viz_data_generator import VizDataGenerator

def test_viz_api_direct():
    """Test visualization API initialization mimicking server startup."""
    print("\n" + "=" * 60)
    print("Testing Visualization API Direct Access")
    print("=" * 60)

    # Load config and pipeline
    config_path = Path(__file__).parent / "rag" / "configs" / "default.yaml"
    corpus_path = Path(__file__).parent / "data" / "corpus.quality.jsonl"

    print(f"\n1. Loading config from: {config_path}")
    config = load_config(config_path)
    print("   ✅ Config loaded")

    print("\n2. Initializing pipeline...")
    pipeline = QueryPipeline(config=config)
    print("   ✅ Pipeline created")

    print(f"\n3. Loading corpus from: {corpus_path}")
    pipeline.load_corpus(str(corpus_path), use_cache=True)
    print(f"   ✅ Corpus loaded: {pipeline.num_documents} documents")

    # Initialize visualization (mimicking server startup)
    print("\n4. Initializing visualization components...")
    try:
        viz_config = viz_state.config

        viz_state.projector = EmbeddingProjector(
            cache_dir=viz_config.projection.cache_dir if viz_config.projection.cache_enabled else None,
            cache_ttl_hours=viz_config.projection.cache_ttl_hours,
            random_state=viz_config.projection.random_state,
        )

        viz_state.cluster_analyzer = ClusterAnalyzer(
            random_state=viz_config.clustering.random_state,
        )

        viz_state.similarity_mapper = SimilarityMapper(
            metric=viz_config.similarity.metric,
        )

        viz_state.viz_generator = VizDataGenerator(
            max_documents=viz_config.max_documents,
            include_text_preview=viz_config.include_text_preview,
            preview_length=viz_config.preview_length,
        )

        print("   ✅ Visualization components initialized")

    except Exception as e:
        print(f"   ❌ Failed to initialize visualization components: {e}")
        return False

    # Load embeddings from pipeline (mimicking server startup)
    print("\n5. Loading embeddings from pipeline...")
    try:
        if hasattr(pipeline.retriever, 'embedding') and pipeline.retriever.embedding:
            embedding_retriever = pipeline.retriever.embedding

            if hasattr(embedding_retriever, 'embeddings') and hasattr(embedding_retriever, 'documents'):
                embeddings = embedding_retriever.embeddings
                documents = embedding_retriever.documents

                if embeddings is not None and len(embeddings) > 0 and documents is not None and len(documents) > 0:
                    viz_state.embeddings = embeddings
                    viz_state.documents = documents
                    print(f"   ✅ Visualization initialized with {len(documents)} documents and embeddings shape {embeddings.shape}")
                else:
                    print(f"   ❌ Embeddings or documents are empty")
                    return False
            else:
                print(f"   ❌ EmbeddingRetriever missing embeddings or documents attributes")
                return False
        else:
            print(f"   ❌ Pipeline retriever has no 'embedding' attribute")
            return False

    except Exception as e:
        print(f"   ❌ Failed to load embeddings: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Test projection
    print("\n6. Testing projection...")
    try:
        coordinates = viz_state.projector.project(
            viz_state.embeddings,
            method="tsne",
            n_components=2,
            perplexity=30.0,
        )
        print(f"   ✅ Projection computed: shape={coordinates.shape}")

        # Test visualization data generation
        print("\n7. Testing visualization data generation...")
        scatter_data = viz_state.viz_generator.generate_scatter_plot(
            coordinates,
            viz_state.documents,
            clusters=None,
        )
        print(f"   ✅ Scatter data generated")
        print(f"      Keys: {list(scatter_data.keys())}")

        # Verify structure
        print("\n8. Verifying response structure...")
        if 'points' not in scatter_data:
            print(f"   ❌ 'points' key missing in scatter data")
            print(f"      Found keys: {list(scatter_data.keys())}")
            return False

        points = scatter_data['points']
        if len(points) == 0:
            print("   ❌ No points generated")
            return False

        print(f"   ✅ Generated {len(points)} points")

        sample = points[0]
        expected_keys = ['x', 'y', 'id', 'preview']
        missing_keys = [key for key in expected_keys if key not in sample]

        if missing_keys:
            print(f"   ❌ Missing keys in point data: {missing_keys}")
            print(f"      Found keys: {list(sample.keys())}")
            return False

        print(f"   ✅ Response structure is correct")
        print(f"      Sample point: x={sample['x']:.3f}, y={sample['y']:.3f}, id={sample['id']}")
        if 'preview' in sample:
            print(f"      Text preview: {sample['preview'][:50]}...")

    except Exception as e:
        print(f"   ❌ Projection test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED - Visualization API working correctly!")
    print("=" * 60)

    return True

if __name__ == "__main__":
    try:
        success = test_viz_api_direct()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
