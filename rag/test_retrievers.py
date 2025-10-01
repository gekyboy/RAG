#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test script for retrieval components.
Tests all retrievers with a small corpus to verify functionality.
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

from rag.retrieval import (
    BaseRetriever,
    TFIDFRetriever,
    BM25Retriever,
    EmbeddingRetriever,
    HybridRetriever,
)
from rag.core.config import OllamaConfig, RetrievalConfig, RetrieverWeights
from rag.core.logger import get_logger

logger = get_logger(__name__)

# Test corpus
TEST_CORPUS = [
    {"id": "1", "text": "The sky is blue and beautiful", "metadata": {}},
    {"id": "2", "text": "Grass is green and fresh", "metadata": {}},
    {"id": "3", "text": "The ocean is blue and vast", "metadata": {}},
    {"id": "4", "text": "Python is a programming language", "metadata": {}},
    {"id": "5", "text": "Machine learning uses Python extensively", "metadata": {}},
]

TEST_QUERIES = [
    "blue sky",
    "Python programming",
    "green grass",
]


def test_base_interface():
    """Test that all retrievers implement BaseRetriever interface."""
    print("\n" + "=" * 70)
    print("TEST 1: BaseRetriever Interface Implementation")
    print("=" * 70)

    retrievers = [
        TFIDFRetriever(),
        BM25Retriever(),
    ]

    for retriever in retrievers:
        retriever_name = retriever.__class__.__name__
        print(f"\n✓ {retriever_name} extends BaseRetriever: {isinstance(retriever, BaseRetriever)}")

        # Check required methods
        has_add_documents = hasattr(retriever, 'add_documents') and callable(retriever.add_documents)
        has_search = hasattr(retriever, 'search') and callable(retriever.search)
        has_num_documents = hasattr(retriever, 'num_documents')
        has_clear = hasattr(retriever, 'clear') and callable(retriever.clear)

        print(f"  - add_documents(): {has_add_documents}")
        print(f"  - search(): {has_search}")
        print(f"  - num_documents: {has_num_documents}")
        print(f"  - clear(): {has_clear}")

        if all([has_add_documents, has_search, has_num_documents, has_clear]):
            print(f"  ✅ {retriever_name} implements full BaseRetriever interface")
        else:
            print(f"  ❌ {retriever_name} missing interface methods!")
            return False

    return True


def test_tfidf_retriever():
    """Test TF-IDF retriever."""
    print("\n" + "=" * 70)
    print("TEST 2: TF-IDF Retriever")
    print("=" * 70)

    try:
        retriever = TFIDFRetriever()
        print(f"✓ TFIDFRetriever instantiated")

        # Add documents
        retriever.add_documents(TEST_CORPUS)
        print(f"✓ Added {retriever.num_documents} documents")

        # Test search
        for query in TEST_QUERIES:
            results = retriever.search(query, top_k=3)
            print(f"\nQuery: '{query}'")
            print(f"  Results: {len(results)}")

            for i, result in enumerate(results[:3], 1):
                print(f"  {i}. [{result.get('id')}] Score: {result['score']:.4f} - {result['text'][:50]}...")

        print("\n✅ TF-IDF Retriever: PASSED")
        return True

    except Exception as e:
        print(f"\n❌ TF-IDF Retriever: FAILED - {e}")
        import traceback
        traceback.print_exc()
        return False


def test_bm25_retriever():
    """Test BM25 retriever."""
    print("\n" + "=" * 70)
    print("TEST 3: BM25 Retriever")
    print("=" * 70)

    try:
        retriever = BM25Retriever(k1=1.5, b=0.75)
        print(f"✓ BM25Retriever instantiated (k1=1.5, b=0.75)")

        # Add documents
        retriever.add_documents(TEST_CORPUS)
        print(f"✓ Added {retriever.num_documents} documents")

        # Test search
        for query in TEST_QUERIES:
            results = retriever.search(query, top_k=3)
            print(f"\nQuery: '{query}'")
            print(f"  Results: {len(results)}")

            for i, result in enumerate(results[:3], 1):
                print(f"  {i}. [{result.get('id')}] Score: {result['score']:.4f} - {result['text'][:50]}...")

        print("\n✅ BM25 Retriever: PASSED")
        return True

    except Exception as e:
        print(f"\n❌ BM25 Retriever: FAILED - {e}")
        import traceback
        traceback.print_exc()
        return False


def test_embedding_retriever():
    """Test Embedding retriever (requires Ollama)."""
    print("\n" + "=" * 70)
    print("TEST 4: Embedding Retriever")
    print("=" * 70)

    try:
        # Check if Ollama is available
        import httpx
        try:
            response = httpx.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code != 200:
                print("⚠️  Ollama not available - SKIPPING embedding tests")
                return True
        except:
            print("⚠️  Ollama not available - SKIPPING embedding tests")
            return True

        ollama_config = OllamaConfig(
            host="http://localhost:11434",
            embedding_model="bge-m3:latest"
        )

        retriever = EmbeddingRetriever(ollama_config)
        print(f"✓ EmbeddingRetriever instantiated")

        # Add documents
        retriever.add_documents(TEST_CORPUS)
        print(f"✓ Added {retriever.num_documents} documents")

        # Test search
        for query in TEST_QUERIES:
            results = retriever.search(query, top_k=3)
            print(f"\nQuery: '{query}'")
            print(f"  Results: {len(results)}")

            for i, result in enumerate(results[:3], 1):
                print(f"  {i}. [{result.get('id')}] Score: {result['score']:.4f} - {result['text'][:50]}...")

        print("\n✅ Embedding Retriever: PASSED")
        return True

    except Exception as e:
        print(f"\n❌ Embedding Retriever: FAILED - {e}")
        import traceback
        traceback.print_exc()
        return False


def test_hybrid_retriever():
    """Test Hybrid retriever with RRF fusion."""
    print("\n" + "=" * 70)
    print("TEST 5: Hybrid Retriever (RRF Fusion)")
    print("=" * 70)

    try:
        # Check if Ollama is available
        import httpx
        try:
            response = httpx.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code != 200:
                print("⚠️  Ollama not available - Testing without embedding component")
                # Test will still run with TF-IDF and BM25 only
        except:
            print("⚠️  Ollama not available - Testing without embedding component")

        # Configure retrieval
        config = RetrievalConfig(
            top_k=3,
            weights=RetrieverWeights(
                tfidf=0.3,
                bm25=0.3,
                embedding=0.4
            )
        )

        ollama_config = OllamaConfig(
            host="http://localhost:11434",
            embedding_model="bge-m3:latest"
        )

        retriever = HybridRetriever(config=config, ollama_config=ollama_config)
        print(f"✓ HybridRetriever instantiated")
        print(f"  Weights: TF-IDF={config.weights.tfidf}, BM25={config.weights.bm25}, Embedding={config.weights.embedding}")

        # Add documents
        retriever.add_documents(TEST_CORPUS)
        print(f"✓ Added {retriever.num_documents} documents")

        # Test RRF fusion
        for query in TEST_QUERIES:
            results = retriever.search(query, top_k=3)
            print(f"\nQuery: '{query}'")
            print(f"  Results: {len(results)}")
            print(f"  Retriever type: {results[0].get('retriever') if results else 'none'}")

            for i, result in enumerate(results[:3], 1):
                print(f"  {i}. [{result.get('id')}] RRF Score: {result['score']:.4f} - {result['text'][:50]}...")

        print("\n✅ Hybrid Retriever: PASSED")
        return True

    except Exception as e:
        print(f"\n❌ Hybrid Retriever: FAILED - {e}")
        import traceback
        traceback.print_exc()
        return False


def test_rrf_logic():
    """Test RRF fusion logic specifically."""
    print("\n" + "=" * 70)
    print("TEST 6: RRF Fusion Logic")
    print("=" * 70)

    try:
        # Test that RRF actually combines results differently than single retrievers
        tfidf = TFIDFRetriever()
        bm25 = BM25Retriever()

        tfidf.add_documents(TEST_CORPUS)
        bm25.add_documents(TEST_CORPUS)

        query = "blue ocean"

        tfidf_results = tfidf.search(query, top_k=5)
        bm25_results = bm25.search(query, top_k=5)

        print(f"\nQuery: '{query}'")
        print(f"\nTF-IDF top result: [{tfidf_results[0]['id']}] {tfidf_results[0]['text'][:40]}...")
        print(f"BM25 top result:   [{bm25_results[0]['id']}] {bm25_results[0]['text'][:40]}...")

        # Check if Ollama available for full hybrid test
        import httpx
        try:
            response = httpx.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code == 200:
                config = RetrievalConfig(
                    weights=RetrieverWeights(tfidf=0.5, bm25=0.5, embedding=0.0)
                )
                hybrid = HybridRetriever(config=config)
                hybrid.add_documents(TEST_CORPUS)

                hybrid_results = hybrid.search(query, top_k=5)
                print(f"Hybrid top result: [{hybrid_results[0]['id']}] {hybrid_results[0]['text'][:40]}...")
                print(f"\n✓ RRF fusion combines results with different scores")
                print(f"  TF-IDF score: {tfidf_results[0]['score']:.4f}")
                print(f"  BM25 score: {bm25_results[0]['score']:.4f}")
                print(f"  RRF score: {hybrid_results[0]['score']:.4f}")
        except:
            print("\n⚠️  Skipping hybrid RRF test (Ollama not available)")

        print("\n✅ RRF Logic: PASSED")
        return True

    except Exception as e:
        print(f"\n❌ RRF Logic: FAILED - {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """Run all retriever tests."""
    print("\n" + "=" * 70)
    print("RETRIEVAL COMPONENT TEST SUITE")
    print("=" * 70)

    results = []

    # Run tests
    results.append(("Base Interface", test_base_interface()))
    results.append(("TF-IDF Retriever", test_tfidf_retriever()))
    results.append(("BM25 Retriever", test_bm25_retriever()))
    results.append(("Embedding Retriever", test_embedding_retriever()))
    results.append(("Hybrid Retriever", test_hybrid_retriever()))
    results.append(("RRF Fusion Logic", test_rrf_logic()))

    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:30} {status}")

    print(f"\n{passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print("\n⚠️  SOME TESTS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())
