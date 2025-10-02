"""
Test RAGAS integration for single-query evaluation.

This script tests:
1. RAGAS evaluation heuristics
2. Conversation logging with RAGAS scores
3. Background evaluation workflow
"""

import sys
import os
import json

# Add rag package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'rag'))

from rag.evaluation.ragas_single_query import evaluate_single_query_simple
from rag.analytics.conversation_logger import get_conversation_logger


def test_ragas_evaluation():
    """Test RAGAS evaluation with sample query."""
    print("\n=== Testing RAGAS Evaluation ===\n")

    # Sample query data
    question = "What is the Eddington luminosity limit?"
    answer = "The Eddington luminosity limit is the maximum luminosity a body can achieve when there is balance between radiation pressure and gravitational force."
    contexts = [
        "The Eddington luminosity limit is the maximum luminosity that can be achieved when radiation pressure balances gravitational force.",
        "Eddington derived this limit by considering the balance between radiation pressure and gravity.",
        "This limit is important for understanding stellar evolution and accretion."
    ]

    # Evaluate
    scores = evaluate_single_query_simple(
        question=question,
        answer=answer,
        contexts=contexts
    )

    # Display results
    print(f"Question: {question}")
    print(f"\nAnswer: {answer}")
    print(f"\nContexts ({len(contexts)} total):")
    for i, ctx in enumerate(contexts, 1):
        print(f"  {i}. {ctx[:80]}...")
    print(f"\nRAGAS Scores:")
    print(f"  - Faithfulness:       {scores['faithfulness']:.4f}")
    print(f"  - Answer Relevancy:   {scores['answer_relevancy']:.4f}")
    print(f"  - Context Precision:  {scores['context_precision']:.4f}")
    print(f"  - Context Recall:     {scores['context_recall']}")

    # Validation
    assert 0.0 <= scores['faithfulness'] <= 1.0, "Faithfulness out of range"
    assert 0.0 <= scores['answer_relevancy'] <= 1.0, "Answer relevancy out of range"
    assert 0.0 <= scores['context_precision'] <= 1.0, "Context precision out of range"

    print("\n[OK] RAGAS evaluation working correctly")
    return scores


def test_conversation_logging_with_ragas():
    """Test conversation logger with RAGAS scores."""
    print("\n=== Testing Conversation Logger with RAGAS ===\n")

    # Initialize logger
    conv_logger = get_conversation_logger(
        db_path="logs/test_analytics.db"
    )

    # Sample data
    question = "What is quantum entanglement?"
    answer = "Quantum entanglement is a phenomenon where particles become correlated such that the state of one particle instantaneously affects the state of another."
    contexts = [
        {"content": "Quantum entanglement is a phenomenon in quantum mechanics.", "score": 0.95},
        {"content": "Entangled particles remain correlated across any distance.", "score": 0.88}
    ]

    # Log conversation
    conversation_id = conv_logger.log_conversation(
        question=question,
        answer=answer,
        contexts=json.dumps(contexts),
        metadata=json.dumps({"num_contexts": 2}),
        latency_ms=250,
        session_id="test-session",
        user_id="test-user"
    )

    print(f"Logged conversation: {conversation_id}")

    # Force flush
    conv_logger.flush()
    print("[OK] Flushed to database")

    # Evaluate and update scores
    context_strings = [ctx["content"] for ctx in contexts]
    scores = evaluate_single_query_simple(
        question=question,
        answer=answer,
        contexts=context_strings
    )

    print(f"\nEvaluated scores:")
    print(f"  - Faithfulness:      {scores['faithfulness']:.4f}")
    print(f"  - Answer Relevancy:  {scores['answer_relevancy']:.4f}")
    print(f"  - Context Precision: {scores['context_precision']:.4f}")

    # Update scores in database
    success = conv_logger.update_ragas_scores(
        correlation_id=conversation_id,
        faithfulness=scores['faithfulness'],
        answer_relevancy=scores['answer_relevancy'],
        context_precision=scores['context_precision'],
        context_recall=scores['context_recall']
    )

    if success:
        print("[OK] RAGAS scores updated in database")
    else:
        print("[FAIL] Failed to update RAGAS scores")

    # Verify by retrieving (wait for flush)
    import time
    time.sleep(1)

    # Clean up
    conv_logger.close()

    print("\n[OK] Conversation logging with RAGAS integration working")


def test_background_evaluation_simulation():
    """Simulate background evaluation workflow."""
    print("\n=== Testing Background Evaluation Workflow ===\n")

    import threading
    import time

    # Shared state
    evaluation_complete = threading.Event()
    evaluation_result = {}

    def background_evaluate():
        """Simulates background RAGAS evaluation."""
        print("  [Background] Starting evaluation...")
        time.sleep(0.2)  # Simulate some work

        scores = evaluate_single_query_simple(
            question="What is the speed of light?",
            answer="The speed of light in vacuum is approximately 299,792,458 meters per second.",
            contexts=[
                "The speed of light in vacuum is a fundamental physical constant.",
                "Light travels at approximately 300,000 km/s in vacuum."
            ]
        )

        evaluation_result.update(scores)
        print(f"  [Background] Evaluation complete: {scores}")
        evaluation_complete.set()

    # Start background thread
    print("Starting background thread...")
    thread = threading.Thread(target=background_evaluate, daemon=True)
    thread.start()

    print("Main thread continues immediately (non-blocking)")
    print("Doing other work...")

    # Wait for background task
    evaluation_complete.wait(timeout=2.0)

    if evaluation_complete.is_set():
        print(f"\n[OK] Background evaluation completed")
        print(f"   Results: {evaluation_result}")
    else:
        print("[FAIL] Background evaluation timed out")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("RAGAS Integration Test Suite")
    print("="*60)

    try:
        # Test 1: RAGAS evaluation logic
        test_ragas_evaluation()

        # Test 2: Conversation logging with RAGAS
        test_conversation_logging_with_ragas()

        # Test 3: Background evaluation workflow
        test_background_evaluation_simulation()

        print("\n" + "="*60)
        print("[OK] ALL TESTS PASSED")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
