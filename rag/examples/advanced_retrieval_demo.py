"""
Demonstration of Advanced Retrieval Features.

This example showcases:
1. Query Expansion
2. Multi-Query Retrieval
3. HyDE (Hypothetical Document Embeddings)
4. Contextual Compression
5. Adaptive Retrieval
6. Enhanced HybridRetriever with all features
"""

from rag.retrieval import (
    TFIDFRetriever,
    QueryExpander,
    MultiQueryRetriever,
    HyDERetriever,
    ContextualCompressor,
    AdaptiveRetriever,
    HybridRetriever,
)
from rag.core.config import load_config, OllamaConfig


def setup_sample_documents():
    """Create sample documents for demonstration."""
    return [
        {
            "text": "Python is a high-level, interpreted programming language known for its simplicity and readability.",
            "metadata": {"id": "1", "source": "python_intro.txt", "category": "programming"}
        },
        {
            "text": "Machine learning is a subset of artificial intelligence that enables systems to learn from data.",
            "metadata": {"id": "2", "source": "ml_basics.txt", "category": "AI"}
        },
        {
            "text": "Deep learning uses neural networks with multiple layers to process complex patterns in data.",
            "metadata": {"id": "3", "source": "deep_learning.txt", "category": "AI"}
        },
        {
            "text": "Python is widely used in data science, machine learning, and web development.",
            "metadata": {"id": "4", "source": "python_applications.txt", "category": "programming"}
        },
        {
            "text": "TensorFlow and PyTorch are popular deep learning frameworks written in Python.",
            "metadata": {"id": "5", "source": "ml_frameworks.txt", "category": "tools"}
        },
        {
            "text": "Natural language processing (NLP) is a field of AI focused on understanding human language.",
            "metadata": {"id": "6", "source": "nlp_intro.txt", "category": "AI"}
        },
        {
            "text": "Transformers are neural network architectures that revolutionized NLP tasks.",
            "metadata": {"id": "7", "source": "transformers.txt", "category": "AI"}
        },
        {
            "text": "Python's extensive libraries make it ideal for scientific computing and data analysis.",
            "metadata": {"id": "8", "source": "python_science.txt", "category": "programming"}
        },
    ]


def demo_query_expansion():
    """Demonstrate query expansion."""
    print("\n" + "=" * 80)
    print("DEMO 1: Query Expansion")
    print("=" * 80)

    # NOTE: This requires Ollama running
    try:
        expander = QueryExpander(num_expansions=2)
        query = "What is Python?"

        print(f"\nOriginal Query: {query}")
        print("\nExpanding query...")

        variants = expander.expand(query)
        print(f"\nGenerated {len(variants)} query variants:")
        for i, variant in enumerate(variants, 1):
            print(f"  {i}. {variant}")

    except Exception as e:
        print(f"\nQuery expansion requires Ollama running. Error: {e}")


def demo_multi_query_retrieval():
    """Demonstrate multi-query retrieval."""
    print("\n" + "=" * 80)
    print("DEMO 2: Multi-Query Retrieval")
    print("=" * 80)

    documents = setup_sample_documents()

    # Setup base retriever
    base_retriever = TFIDFRetriever()
    base_retriever.add_documents(documents)

    # Multi-query retriever
    try:
        multi = MultiQueryRetriever(
            base_retriever=base_retriever,
            num_query_variants=3,
            merge_strategy="rrf"
        )

        query = "Python machine learning"
        print(f"\nQuery: {query}")
        print("\nSearching with multiple query variants and RRF fusion...")

        results = multi.search(query, top_k=3)

        print(f"\nTop {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"\n{i}. Score: {result['score']:.4f}")
            print(f"   Text: {result['text'][:100]}...")
            print(f"   Variants found: {result.get('num_variants_found', 'N/A')}")

    except Exception as e:
        print(f"\nMulti-query retrieval error: {e}")


def demo_hyde_retrieval():
    """Demonstrate HyDE retrieval."""
    print("\n" + "=" * 80)
    print("DEMO 3: HyDE (Hypothetical Document Embeddings)")
    print("=" * 80)

    documents = setup_sample_documents()

    base_retriever = TFIDFRetriever()
    base_retriever.add_documents(documents)

    try:
        hyde = HyDERetriever(
            base_retriever=base_retriever,
            enable_hyde=True,
            temperature=0.7
        )

        query = "How does deep learning work?"
        print(f"\nQuery: {query}")
        print("\nGenerating hypothetical answer and retrieving...")

        # Compare HyDE vs direct
        comparison = hyde.search_with_comparison(query, top_k=3)

        print(f"\nHypothetical Answer Generated:")
        print(f"  {comparison.get('hypothesis', 'N/A')[:150]}...")

        print(f"\nHyDE Results:")
        for i, result in enumerate(comparison['hyde_results'][:3], 1):
            print(f"  {i}. {result['text'][:80]}...")

        print(f"\nDirect Results (for comparison):")
        for i, result in enumerate(comparison['direct_results'][:3], 1):
            print(f"  {i}. {result['text'][:80]}...")

    except Exception as e:
        print(f"\nHyDE requires Ollama running. Error: {e}")


def demo_contextual_compression():
    """Demonstrate contextual compression."""
    print("\n" + "=" * 80)
    print("DEMO 4: Contextual Compression")
    print("=" * 80)

    documents = setup_sample_documents()

    base_retriever = TFIDFRetriever()
    base_retriever.add_documents(documents)

    results = base_retriever.search("Python data science", top_k=5)

    print(f"\nRetrieved {len(results)} documents")
    print(f"Total text length: {sum(len(r['text']) for r in results)} chars")

    # Apply compression
    compressor = ContextualCompressor(
        compression_ratio=0.6,
        preserve_citations=True
    )

    compressed = compressor.compress(results, "Python data science", use_llm_rerank=False)

    print(f"\nAfter compression: {len(compressed)} documents")
    print(f"Compressed text length: {sum(len(r['text']) for r in compressed)} chars")

    print("\nCompressed snippets:")
    for i, result in enumerate(compressed[:3], 1):
        print(f"\n{i}. Score: {result['score']:.4f}")
        print(f"   Snippet: {result['text'][:120]}...")


def demo_adaptive_retrieval():
    """Demonstrate adaptive retrieval."""
    print("\n" + "=" * 80)
    print("DEMO 5: Adaptive Retrieval")
    print("=" * 80)

    documents = setup_sample_documents()

    base_retriever = TFIDFRetriever()
    base_retriever.add_documents(documents)

    adaptive = AdaptiveRetriever(
        base_retriever=base_retriever,
        enable_adaptive=True,
        min_top_k=3,
        max_top_k=15
    )

    # Test with simple query
    simple_query = "Python"
    print(f"\nSimple Query: {simple_query}")
    analysis = adaptive.analyze_query_detailed(simple_query)
    print(f"  Complexity: {analysis['complexity']:.2f}")
    print(f"  Type: {analysis['type']}")
    print(f"  Adjusted top_k: {analysis['adjusted_top_k']}")

    # Test with complex query
    complex_query = "How does Python compare to Java for machine learning applications?"
    print(f"\nComplex Query: {complex_query}")
    analysis = adaptive.analyze_query_detailed(complex_query)
    print(f"  Complexity: {analysis['complexity']:.2f}")
    print(f"  Type: {analysis['type']}")
    print(f"  Adjusted top_k: {analysis['adjusted_top_k']}")
    print(f"  Recommendations:")
    for rec in analysis['recommendations']:
        print(f"    - {rec}")


def demo_hybrid_with_all_features():
    """Demonstrate HybridRetriever with all advanced features."""
    print("\n" + "=" * 80)
    print("DEMO 6: Enhanced HybridRetriever (All Features)")
    print("=" * 80)

    documents = setup_sample_documents()

    print("\nBasic Hybrid (default):")
    basic_hybrid = HybridRetriever()
    basic_hybrid.add_documents(documents)
    results = basic_hybrid.search("Python ML", top_k=3)
    print(f"  Retrieved {len(results)} results")

    print("\nAdvanced Hybrid (all features enabled):")
    try:
        # NOTE: Advanced features require Ollama
        advanced_hybrid = HybridRetriever(
            enable_query_expansion=False,  # Set to False if Ollama not running
            enable_hyde=False,             # Set to False if Ollama not running
            enable_compression=True,       # Works without Ollama
            enable_adaptive=True           # Works without Ollama
        )
        advanced_hybrid.add_documents(documents)

        query = "machine learning Python frameworks"
        print(f"  Query: {query}")

        results = advanced_hybrid.search(query, top_k=3)
        print(f"  Retrieved {len(results)} results")

        for i, result in enumerate(results, 1):
            print(f"\n  {i}. Score: {result['score']:.4f}")
            print(f"     Text: {result['text'][:100]}...")

    except Exception as e:
        print(f"  Advanced features require Ollama. Error: {e}")


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 80)
    print("ADVANCED RETRIEVAL FEATURES DEMONSTRATION")
    print("=" * 80)
    print("\nNOTE: Some features require Ollama running on http://localhost:11434")
    print("      Tests will gracefully degrade if Ollama is not available.")

    # Run demonstrations
    demo_query_expansion()
    demo_multi_query_retrieval()
    demo_hyde_retrieval()
    demo_contextual_compression()
    demo_adaptive_retrieval()
    demo_hybrid_with_all_features()

    print("\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
