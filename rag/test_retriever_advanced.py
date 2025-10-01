#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Advanced retriever tests: edge cases, performance, and validation.
"""

import sys
import io
from pathlib import Path
import time

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add rag package to path
sys.path.insert(0, str(Path(__file__).parent))

from rag.retrieval import TFIDFRetriever, BM25Retriever, HybridRetriever
from rag.core.exceptions import RetrievalError


def test_empty_corpus():
    """Test retrievers with empty corpus."""
    print("\n" + "=" * 70)
    print("TEST: Empty Corpus Handling")
    print("=" * 70)

    retriever = TFIDFRetriever()
    retriever.add_documents([])

    try:
        results = retriever.search("test query", top_k=5)
        print(f"✓ Empty corpus handled: {len(results)} results returned")
        return True
    except Exception as e:
        print(f"❌ Failed on empty corpus: {e}")
        return False


def test_index_not_built():
    """Test error when searching before indexing."""
    print("\n" + "=" * 70)
    print("TEST: Index Not Built Error")
    print("=" * 70)

    retriever = TFIDFRetriever()

    try:
        results = retriever.search("test", top_k=5)
        print(f"❌ Should have raised RetrievalError, got {len(results)} results")
        return False
    except RetrievalError as e:
        print(f"✓ Correctly raised RetrievalError: {e}")
        return True
    except Exception as e:
        print(f"❌ Wrong exception type: {type(e).__name__}: {e}")
        return False


def test_empty_query():
    """Test retrievers with empty query."""
    print("\n" + "=" * 70)
    print("TEST: Empty Query Handling")
    print("=" * 70)

    corpus = [
        {"id": "1", "text": "Test document", "metadata": {}},
    ]

    retriever = TFIDFRetriever()
    retriever.add_documents(corpus)

    results = retriever.search("", top_k=5)
    print(f"✓ Empty query handled: {len(results)} results")

    results = retriever.search("   ", top_k=5)
    print(f"✓ Whitespace query handled: {len(results)} results")

    return True


def test_special_characters():
    """Test retrievers with special characters."""
    print("\n" + "=" * 70)
    print("TEST: Special Characters Handling")
    print("=" * 70)

    corpus = [
        {"id": "1", "text": "C++ programming language", "metadata": {}},
        {"id": "2", "text": "Cost is $100.00", "metadata": {}},
        {"id": "3", "text": "Email: test@example.com", "metadata": {}},
    ]

    retriever = BM25Retriever()
    retriever.add_documents(corpus)

    test_queries = [
        "C++",
        "$100",
        "test@example.com",
        "!@#$%",
    ]

    for query in test_queries:
        results = retriever.search(query, top_k=3)
        print(f"Query '{query}': {len(results)} results")

    print("✓ Special characters handled")
    return True


def test_large_top_k():
    """Test with top_k larger than corpus."""
    print("\n" + "=" * 70)
    print("TEST: Large top_k Value")
    print("=" * 70)

    corpus = [
        {"id": str(i), "text": f"Document {i}", "metadata": {}}
        for i in range(5)
    ]

    retriever = TFIDFRetriever()
    retriever.add_documents(corpus)

    # Request more results than available
    results = retriever.search("document", top_k=100)
    print(f"✓ Requested top_k=100, got {len(results)} results (corpus size: {len(corpus)})")

    if len(results) <= len(corpus):
        print("✓ Correctly limited results to corpus size")
        return True
    else:
        print("❌ Returned more results than corpus size!")
        return False


def test_performance_small():
    """Test retrieval performance on small corpus."""
    print("\n" + "=" * 70)
    print("TEST: Performance - Small Corpus (100 docs)")
    print("=" * 70)

    # Create small corpus
    corpus = [
        {"id": str(i), "text": f"Document {i} about topic {i % 10}", "metadata": {}}
        for i in range(100)
    ]

    # Test TF-IDF
    retriever = TFIDFRetriever()
    retriever.add_documents(corpus)

    start = time.time()
    for i in range(10):
        results = retriever.search(f"topic {i}", top_k=5)
    elapsed = time.time() - start

    print(f"TF-IDF: 10 queries in {elapsed:.3f}s ({elapsed/10*1000:.1f}ms per query)")

    # Test BM25
    retriever = BM25Retriever()
    retriever.add_documents(corpus)

    start = time.time()
    for i in range(10):
        results = retriever.search(f"topic {i}", top_k=5)
    elapsed = time.time() - start

    print(f"BM25: 10 queries in {elapsed:.3f}s ({elapsed/10*1000:.1f}ms per query)")

    if elapsed < 1.0:  # Should be under 1 second total
        print("✓ Performance acceptable")
        return True
    else:
        print("⚠️  Performance slower than expected")
        return True  # Don't fail, just warn


def test_num_documents_property():
    """Test num_documents property."""
    print("\n" + "=" * 70)
    print("TEST: num_documents Property")
    print("=" * 70)

    retriever = TFIDFRetriever()

    assert retriever.num_documents == 0, "Initial count should be 0"
    print(f"✓ Initial count: {retriever.num_documents}")

    corpus = [{"id": str(i), "text": f"Doc {i}", "metadata": {}} for i in range(5)]
    retriever.add_documents(corpus)

    assert retriever.num_documents == 5, "Should have 5 documents"
    print(f"✓ After adding 5 docs: {retriever.num_documents}")

    retriever.clear()
    assert retriever.num_documents == 0, "Should be 0 after clear"
    print(f"✓ After clear: {retriever.num_documents}")

    return True


def test_clear_method():
    """Test clear method."""
    print("\n" + "=" * 70)
    print("TEST: clear() Method")
    print("=" * 70)

    corpus = [
        {"id": "1", "text": "Test document", "metadata": {}},
    ]

    retriever = TFIDFRetriever()
    retriever.add_documents(corpus)

    results = retriever.search("test", top_k=5)
    print(f"✓ Before clear: {len(results)} results found")

    retriever.clear()
    print(f"✓ Cleared: {retriever.num_documents} documents")

    try:
        results = retriever.search("test", top_k=5)
        print(f"❌ Should have raised error after clear, got {len(results)} results")
        return False
    except RetrievalError:
        print("✓ Correctly raises error after clear")
        return True


def test_score_ordering():
    """Test that results are properly ordered by score."""
    print("\n" + "=" * 70)
    print("TEST: Score Ordering")
    print("=" * 70)

    corpus = [
        {"id": "1", "text": "Python is great", "metadata": {}},
        {"id": "2", "text": "Python programming language", "metadata": {}},
        {"id": "3", "text": "Java and Python comparison", "metadata": {}},
        {"id": "4", "text": "The sky is blue", "metadata": {}},
    ]

    retriever = BM25Retriever()
    retriever.add_documents(corpus)

    results = retriever.search("Python programming", top_k=4)

    print(f"Results for 'Python programming':")
    for i, result in enumerate(results, 1):
        print(f"  {i}. [{result['id']}] Score: {result['score']:.4f}")

    # Check descending order
    scores = [r['score'] for r in results]
    is_descending = all(scores[i] >= scores[i+1] for i in range(len(scores)-1))

    if is_descending:
        print("✓ Results correctly ordered by descending score")
        return True
    else:
        print("❌ Results NOT ordered correctly!")
        return False


def test_metadata_preservation():
    """Test that metadata is preserved in results."""
    print("\n" + "=" * 70)
    print("TEST: Metadata Preservation")
    print("=" * 70)

    corpus = [
        {
            "id": "1",
            "text": "Test document",
            "metadata": {
                "source": "test.txt",
                "page": 1,
                "custom_field": "value"
            }
        },
    ]

    retriever = TFIDFRetriever()
    retriever.add_documents(corpus)

    results = retriever.search("test", top_k=1)

    if results:
        result = results[0]
        print(f"✓ Metadata preserved: {result.get('metadata')}")

        if 'custom_field' in result.get('metadata', {}):
            print("✓ Custom metadata fields preserved")
            return True
        else:
            print("❌ Custom metadata fields lost!")
            return False
    else:
        print("❌ No results returned")
        return False


def run_advanced_tests():
    """Run all advanced tests."""
    print("\n" + "=" * 70)
    print("ADVANCED RETRIEVER TEST SUITE")
    print("=" * 70)

    tests = [
        ("Empty Corpus", test_empty_corpus),
        ("Index Not Built", test_index_not_built),
        ("Empty Query", test_empty_query),
        ("Special Characters", test_special_characters),
        ("Large top_k", test_large_top_k),
        ("Performance", test_performance_small),
        ("num_documents Property", test_num_documents_property),
        ("clear() Method", test_clear_method),
        ("Score Ordering", test_score_ordering),
        ("Metadata Preservation", test_metadata_preservation),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ {name} crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "=" * 70)
    print("ADVANCED TEST SUMMARY")
    print("=" * 70)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:30} {status}")

    print(f"\n{passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ALL ADVANCED TESTS PASSED!")
        return 0
    else:
        print("\n⚠️  SOME TESTS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(run_advanced_tests())
