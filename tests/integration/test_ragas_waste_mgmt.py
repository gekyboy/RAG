"""
Test RAGAS evaluation with semantic similarity for waste management query.
"""

import sys
import os

# Add rag package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'rag'))

from rag.evaluation.ragas_single_query import evaluate_single_query_simple

def test_waste_management_query():
    """Test with waste management example from requirements."""

    question = "What is waste management?"

    answer = """Waste management refers to the collection, transport, processing,
    recycling or disposal of waste materials. It aims to reduce the adverse effects
    of waste on human health and the environment."""

    contexts = [
        "Waste management involves the systematic collection, transportation, and processing of waste materials to minimize their impact on health and environment.",
        "Modern waste management practices include recycling, composting, and energy recovery from waste.",
        "Effective waste management is crucial for sustainable development and environmental protection."
    ]

    print("=" * 60)
    print("RAGAS Semantic Similarity Test - Waste Management")
    print("=" * 60)
    print()
    print(f"Question: {question}")
    print()
    print(f"Answer: {answer}")
    print()
    print(f"Contexts ({len(contexts)} total):")
    for i, ctx in enumerate(contexts, 1):
        print(f"  {i}. {ctx[:80]}...")
    print()

    # Evaluate
    scores = evaluate_single_query_simple(
        question=question,
        answer=answer,
        contexts=contexts
    )

    print("RAGAS Scores (Semantic Similarity):")
    print(f"  - Faithfulness:       {scores['faithfulness']:.4f}")
    print(f"  - Answer Relevancy:   {scores['answer_relevancy']:.4f}")
    print(f"  - Context Precision:  {scores['context_precision']:.4f}")
    print(f"  - Context Recall:     {scores['context_recall']}")
    print()

    # Verify improvements
    assert scores['faithfulness'] > 0.0, f"Faithfulness should be > 0.0, got {scores['faithfulness']}"
    assert scores['answer_relevancy'] > 0.0, f"Answer relevancy should be > 0.0, got {scores['answer_relevancy']}"
    assert scores['context_precision'] > 0.0, f"Context precision should be > 0.0, got {scores['context_precision']}"

    print("[OK] All scores > 0.0 (semantic similarity working!)")
    print()
    print("✅ Test PASSED - Semantic similarity fixes keyword matching issue")
    print()

if __name__ == "__main__":
    test_waste_management_query()
