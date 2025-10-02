"""
Test script to verify visualization embedding loading.

This script verifies that embeddings are properly loaded from the pipeline
to the visualization state during server initialization.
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

def test_embedding_loading():
    """Test that embeddings are available after pipeline initialization."""
    print("\n" + "=" * 60)
    print("Testing Visualization Embedding Loading")
    print("=" * 60)

    # Load config
    config_path = Path(__file__).parent / "rag" / "configs" / "default.yaml"
    print(f"\n1. Loading config from: {config_path}")
    config = load_config(config_path)
    print("   ✅ Config loaded")

    # Initialize pipeline
    print("\n2. Initializing pipeline...")
    pipeline = QueryPipeline(config=config)
    print("   ✅ Pipeline created")

    # Load corpus
    corpus_path = Path(__file__).parent / "data" / "corpus.quality.jsonl"
    print(f"\n3. Loading corpus from: {corpus_path}")
    if not corpus_path.exists():
        print(f"   ❌ Corpus not found at {corpus_path}")
        return False

    pipeline.load_corpus(str(corpus_path), use_cache=True)
    print(f"   ✅ Corpus loaded: {pipeline.num_documents} documents")

    # Check retriever structure
    print("\n4. Checking retriever structure...")
    if not hasattr(pipeline, 'retriever'):
        print("   ❌ Pipeline has no 'retriever' attribute")
        return False
    print(f"   ✅ Pipeline has retriever: {type(pipeline.retriever).__name__}")

    # Check for embedding retriever
    print("\n5. Checking for embedding retriever...")
    if not hasattr(pipeline.retriever, 'embedding'):
        print("   ❌ Retriever has no 'embedding' attribute")
        return False
    print(f"   ✅ Retriever has embedding: {type(pipeline.retriever.embedding).__name__}")

    # Check embeddings
    print("\n6. Checking embeddings...")
    embedding_retriever = pipeline.retriever.embedding

    if not hasattr(embedding_retriever, 'embeddings'):
        print("   ❌ EmbeddingRetriever has no 'embeddings' attribute")
        return False

    embeddings = embedding_retriever.embeddings
    if embeddings is None:
        print("   ❌ Embeddings are None")
        return False

    if len(embeddings) == 0:
        print("   ❌ Embeddings are empty")
        return False

    print(f"   ✅ Embeddings found: shape={embeddings.shape}, dtype={embeddings.dtype}")

    # Check documents
    print("\n7. Checking documents...")
    if not hasattr(embedding_retriever, 'documents'):
        print("   ❌ EmbeddingRetriever has no 'documents' attribute")
        return False

    documents = embedding_retriever.documents
    if documents is None:
        print("   ❌ Documents are None")
        return False

    if len(documents) == 0:
        print("   ❌ Documents are empty")
        return False

    print(f"   ✅ Documents found: {len(documents)} documents")

    # Verify consistency
    print("\n8. Verifying consistency...")
    if len(embeddings) != len(documents):
        print(f"   ❌ Mismatch: {len(embeddings)} embeddings vs {len(documents)} documents")
        return False

    print(f"   ✅ Consistent: {len(embeddings)} embeddings = {len(documents)} documents")

    # Sample document structure
    print("\n9. Sample document structure...")
    sample_doc = documents[0]
    print(f"   Document keys: {list(sample_doc.keys())}")
    if 'text' in sample_doc:
        print(f"   Text preview: {sample_doc['text'][:100]}...")

    print("\n" + "=" * 60)
    print("✅ ALL CHECKS PASSED - Embeddings are properly loaded!")
    print("=" * 60)

    return True

if __name__ == "__main__":
    try:
        success = test_embedding_loading()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
