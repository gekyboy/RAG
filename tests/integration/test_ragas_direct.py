#!/usr/bin/env python3
"""Direct test of RAGAS evaluation with actual contexts."""

import sys
sys.path.insert(0, 'C:/eu/ragprojectovv')

from rag.evaluation.ragas_single_query import evaluate_single_query_simple

# Test with real context strings (not empty)
question = "What is waste management?"
answer = "Waste management is the process of handling and disposing of waste materials properly."
contexts = [
    "Waste management involves collection, transport, treatment and disposal of waste",
    "Proper waste management includes recycling and reducing environmental impact",
    "The waste management process must comply with environmental regulations"
]

print("Testing RAGAS with NON-EMPTY contexts:")
print(f"Question: {question}")
print(f"Answer: {answer}")
print(f"Contexts ({len(contexts)} items):")
for i, ctx in enumerate(contexts, 1):
    print(f"  {i}. {ctx[:80]}...")

print("\nCalling evaluate_single_query_simple...")
scores = evaluate_single_query_simple(
    question=question,
    answer=answer,
    contexts=contexts
)

print(f"\nRESULTS:")
print(f"  Faithfulness: {scores.get('faithfulness', 'N/A')}")
print(f"  Answer Relevancy: {scores.get('answer_relevancy', 'N/A')}")
print(f"  Context Precision: {scores.get('context_precision', 'N/A')}")
print(f"  Context Recall: {scores.get('context_recall', 'N/A')}")

# Test with EMPTY contexts (should give 0.0)
print("\n" + "="*80)
print("Testing RAGAS with EMPTY contexts (bug scenario):")
contexts_empty = ["", "", ""]
scores_empty = evaluate_single_query_simple(
    question=question,
    answer=answer,
    contexts=contexts_empty
)

print(f"\nRESULTS (empty contexts):")
print(f"  Faithfulness: {scores_empty.get('faithfulness', 'N/A')}")
print(f"  Answer Relevancy: {scores_empty.get('answer_relevancy', 'N/A')}")
print(f"  Context Precision: {scores_empty.get('context_precision', 'N/A')}")

if scores.get('faithfulness', 0) > 0.0:
    print("\n✅ RAGAS working correctly with non-empty contexts")
else:
    print("\n❌ RAGAS still broken (faithfulness = 0.0)")
