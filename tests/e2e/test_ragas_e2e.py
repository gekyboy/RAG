"""
End-to-end test of RAGAS semantic similarity evaluation.
"""

import sys
import os
import sqlite3
import time

# Add rag package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'rag'))

from rag.evaluation.ragas_single_query import evaluate_single_query_simple
from rag.analytics.conversation_logger import get_conversation_logger

def test_ragas_semantic_similarity():
    """Test RAGAS with semantic similarity."""

    print("=" * 70)
    print("RAGAS Semantic Similarity - End-to-End Test")
    print("=" * 70)
    print()

    # Test data
    question = "What is waste management?"
    answer = """Waste management refers to the collection, transport, processing,
    recycling or disposal of waste materials. It aims to reduce the adverse effects
    of waste on human health and the environment."""

    contexts = [
        "Waste management involves the systematic collection, transportation, and processing of waste materials to minimize their impact on health and environment.",
        "Modern waste management practices include recycling, composting, and energy recovery from waste.",
        "Effective waste management is crucial for sustainable development and environmental protection."
    ]

    print("TEST 1: Semantic Similarity Evaluation")
    print("-" * 70)
    print(f"Question: {question}")
    print()

    # Evaluate with semantic similarity
    scores = evaluate_single_query_simple(
        question=question,
        answer=answer,
        contexts=contexts
    )

    print("RAGAS Scores (Semantic Similarity):")
    print(f"  Faithfulness:       {scores['faithfulness']:.4f}")
    print(f"  Answer Relevancy:   {scores['answer_relevancy']:.4f}")
    print(f"  Context Precision:  {scores['context_precision']:.4f}")
    print(f"  Context Recall:     {scores['context_recall']}")
    print()

    # Verify improvements
    if scores['faithfulness'] > 0.0:
        print(f"[PASS] Faithfulness > 0.0: {scores['faithfulness']:.4f}")
    else:
        print(f"[FAIL] Faithfulness should be > 0.0, got {scores['faithfulness']:.4f}")
        return False

    if scores['answer_relevancy'] > 0.0:
        print(f"[PASS] Answer Relevancy > 0.0: {scores['answer_relevancy']:.4f}")
    else:
        print(f"[FAIL] Answer Relevancy should be > 0.0, got {scores['answer_relevancy']:.4f}")
        return False

    if scores['context_precision'] > 0.0:
        print(f"[PASS] Context Precision > 0.0: {scores['context_precision']:.4f}")
    else:
        print(f"[FAIL] Context Precision should be > 0.0, got {scores['context_precision']:.4f}")
        return False

    print()
    print("TEST 2: Database Integration")
    print("-" * 70)

    # Log to database
    conv_logger = get_conversation_logger()
    conversation_id = conv_logger.log_conversation(
        question=question,
        answer=answer,
        contexts=[{"content": ctx} for ctx in contexts],
        latency_ms=250.0,
        force_flush=True
    )

    print(f"Logged conversation: {conversation_id}")

    # Update RAGAS scores
    conv_logger.update_ragas_scores(
        correlation_id=conversation_id,
        faithfulness=scores.get("faithfulness"),
        answer_relevancy=scores.get("answer_relevancy"),
        context_precision=scores.get("context_precision"),
        context_recall=scores.get("context_recall")
    )

    # Wait a bit for database to flush
    time.sleep(0.5)

    # Query database to verify
    db_path = "logs/analytics.db"
    if not os.path.exists(db_path):
        print(f"[FAIL] Database not found at {db_path}")
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT faithfulness, answer_relevancy, context_precision
        FROM conversations
        WHERE correlation_id = ?
    """, (conversation_id,))

    row = cursor.fetchone()
    conn.close()

    if row:
        db_faithfulness, db_relevancy, db_precision = row
        print(f"Database Scores:")
        print(f"  Faithfulness:       {db_faithfulness:.4f}")
        print(f"  Answer Relevancy:   {db_relevancy:.4f}")
        print(f"  Context Precision:  {db_precision:.4f}")
        print()

        # Verify scores match
        if abs(db_faithfulness - scores['faithfulness']) < 0.001:
            print(f"[PASS] Faithfulness matches in database")
        else:
            print(f"[FAIL] Faithfulness mismatch: DB={db_faithfulness}, Expected={scores['faithfulness']}")
            return False

        if abs(db_relevancy - scores['answer_relevancy']) < 0.001:
            print(f"[PASS] Answer Relevancy matches in database")
        else:
            print(f"[FAIL] Answer Relevancy mismatch: DB={db_relevancy}, Expected={scores['answer_relevancy']}")
            return False

        if abs(db_precision - scores['context_precision']) < 0.001:
            print(f"[PASS] Context Precision matches in database")
        else:
            print(f"[FAIL] Context Precision mismatch: DB={db_precision}, Expected={scores['context_precision']}")
            return False

    else:
        print(f"[FAIL] Conversation {conversation_id} not found in database")
        return False

    print()
    print("=" * 70)
    print("SUCCESS: All tests passed!")
    print("=" * 70)
    print()
    print("Summary:")
    print("  - Semantic similarity evaluation working correctly")
    print(f"  - Faithfulness improved from 0.0 to {scores['faithfulness']:.4f}")
    print(f"  - Answer relevancy: {scores['answer_relevancy']:.4f}")
    print(f"  - Context precision: {scores['context_precision']:.4f}")
    print("  - Database integration verified")
    print()

    return True

if __name__ == "__main__":
    success = test_ragas_semantic_similarity()
    sys.exit(0 if success else 1)
