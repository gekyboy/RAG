#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test all retriever imports work correctly.
"""

import sys
import io
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add rag package to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 70)
print("IMPORT TEST")
print("=" * 70)

# Test individual imports
print("\n1. Testing individual imports...")

try:
    from rag.retrieval.base import BaseRetriever
    print("   ✓ from rag.retrieval.base import BaseRetriever")
except Exception as e:
    print(f"   ❌ BaseRetriever import failed: {e}")
    sys.exit(1)

try:
    from rag.retrieval.tfidf_retriever import TFIDFRetriever
    print("   ✓ from rag.retrieval.tfidf_retriever import TFIDFRetriever")
except Exception as e:
    print(f"   ❌ TFIDFRetriever import failed: {e}")
    sys.exit(1)

try:
    from rag.retrieval.bm25_retriever import BM25Retriever
    print("   ✓ from rag.retrieval.bm25_retriever import BM25Retriever")
except Exception as e:
    print(f"   ❌ BM25Retriever import failed: {e}")
    sys.exit(1)

try:
    from rag.retrieval.embedding_retriever import EmbeddingRetriever
    print("   ✓ from rag.retrieval.embedding_retriever import EmbeddingRetriever")
except Exception as e:
    print(f"   ❌ EmbeddingRetriever import failed: {e}")
    sys.exit(1)

try:
    from rag.retrieval.hybrid_retriever import HybridRetriever
    print("   ✓ from rag.retrieval.hybrid_retriever import HybridRetriever")
except Exception as e:
    print(f"   ❌ HybridRetriever import failed: {e}")
    sys.exit(1)

# Test package imports
print("\n2. Testing package-level imports...")

try:
    from rag.retrieval import (
        BaseRetriever,
        TFIDFRetriever,
        BM25Retriever,
        EmbeddingRetriever,
        HybridRetriever,
    )
    print("   ✓ from rag.retrieval import BaseRetriever, TFIDFRetriever, BM25Retriever, EmbeddingRetriever, HybridRetriever")
except Exception as e:
    print(f"   ❌ Package import failed: {e}")
    sys.exit(1)

# Test __all__ exports
print("\n3. Testing __all__ exports...")

try:
    import rag.retrieval as retrieval_module
    expected = [
        "BaseRetriever",
        "TFIDFRetriever",
        "BM25Retriever",
        "EmbeddingRetriever",
        "HybridRetriever",
    ]

    actual = retrieval_module.__all__

    print(f"   Expected: {expected}")
    print(f"   Actual:   {actual}")

    if set(expected) == set(actual):
        print("   ✓ __all__ exports match expected")
    else:
        missing = set(expected) - set(actual)
        extra = set(actual) - set(expected)
        if missing:
            print(f"   ❌ Missing exports: {missing}")
        if extra:
            print(f"   ⚠️  Extra exports: {extra}")
except Exception as e:
    print(f"   ❌ __all__ check failed: {e}")
    sys.exit(1)

# Test class inheritance
print("\n4. Testing class inheritance...")

from rag.retrieval import BaseRetriever, TFIDFRetriever, BM25Retriever, EmbeddingRetriever, HybridRetriever

classes = [
    ("TFIDFRetriever", TFIDFRetriever),
    ("BM25Retriever", BM25Retriever),
    ("EmbeddingRetriever", EmbeddingRetriever),
    ("HybridRetriever", HybridRetriever),
]

for name, cls in classes:
    if issubclass(cls, BaseRetriever):
        print(f"   ✓ {name} extends BaseRetriever")
    else:
        print(f"   ❌ {name} does NOT extend BaseRetriever!")
        sys.exit(1)

# Test abstract methods
print("\n5. Testing abstract method requirements...")

from abc import ABC

required_methods = ["add_documents", "search"]
required_properties = ["num_documents"]

for name, cls in classes:
    instance_check = True

    for method in required_methods:
        if not hasattr(cls, method):
            print(f"   ❌ {name} missing method: {method}")
            instance_check = False
        elif not callable(getattr(cls, method)):
            print(f"   ❌ {name}.{method} is not callable!")
            instance_check = False

    for prop in required_properties:
        if not hasattr(cls, prop):
            print(f"   ❌ {name} missing property: {prop}")
            instance_check = False

    if instance_check:
        print(f"   ✓ {name} implements all required methods and properties")

# Test instantiation
print("\n6. Testing instantiation...")

try:
    tfidf = TFIDFRetriever()
    print("   ✓ TFIDFRetriever() - instantiated")
except Exception as e:
    print(f"   ❌ TFIDFRetriever() failed: {e}")
    sys.exit(1)

try:
    bm25 = BM25Retriever()
    print("   ✓ BM25Retriever() - instantiated")
except Exception as e:
    print(f"   ❌ BM25Retriever() failed: {e}")
    sys.exit(1)

try:
    from rag.core.config import OllamaConfig
    config = OllamaConfig()
    embedding = EmbeddingRetriever(config)
    print("   ✓ EmbeddingRetriever(config) - instantiated")
except Exception as e:
    print(f"   ❌ EmbeddingRetriever(config) failed: {e}")
    sys.exit(1)

try:
    from rag.core.config import RetrievalConfig, OllamaConfig
    retrieval_config = RetrievalConfig()
    ollama_config = OllamaConfig()
    hybrid = HybridRetriever(config=retrieval_config, ollama_config=ollama_config)
    print("   ✓ HybridRetriever(config, ollama_config) - instantiated")
except Exception as e:
    print(f"   ❌ HybridRetriever(...) failed: {e}")
    sys.exit(1)

# Test callable interface
print("\n7. Testing callable interface (retriever as function)...")

corpus = [{"id": "1", "text": "test document", "metadata": {}}]

try:
    tfidf = TFIDFRetriever()
    tfidf.add_documents(corpus)

    # Test search method
    results1 = tfidf.search("test", top_k=1)
    print(f"   ✓ tfidf.search('test') returned {len(results1)} results")

    # Test __call__ method
    results2 = tfidf("test", top_k=1)
    print(f"   ✓ tfidf('test') returned {len(results2)} results (callable interface)")

    if len(results1) == len(results2):
        print("   ✓ Both interfaces return same number of results")
    else:
        print("   ⚠️  Interfaces return different results!")
except Exception as e:
    print(f"   ❌ Callable interface test failed: {e}")
    sys.exit(1)

print("\n" + "=" * 70)
print("✅ ALL IMPORT TESTS PASSED")
print("=" * 70)
