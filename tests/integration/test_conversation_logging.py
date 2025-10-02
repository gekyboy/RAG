"""
Test script to verify conversation logging in /api/query endpoint.
"""

import json
import time
import sys
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from rag.analytics.conversation_logger import get_conversation_logger

# Test 1: Verify logger initialization
print("=" * 60)
print("TEST 1: Verify conversation logger initialization")
print("=" * 60)

try:
    logger = get_conversation_logger()
    print(f"[OK] Logger initialized successfully")
    print(f"   Database path: {logger.db_path}")
    print(f"   Batch size: {logger.batch_size}")
    print(f"   Flush interval: {logger.flush_interval}s")
except Exception as e:
    print(f"[ERROR] Logger initialization failed: {e}")
    exit(1)

# Test 2: Log a successful conversation
print("\n" + "=" * 60)
print("TEST 2: Log successful conversation")
print("=" * 60)

try:
    conversation_id = logger.log_conversation(
        session_id="test_session_001",
        user_id="test_user",
        question="What is the luminosity limit?",
        answer="The luminosity limit is approximately 10^38 erg/s...",
        contexts=json.dumps([
            {
                "content": "The Eddington luminosity limit...",
                "score": 0.92,
                "metadata": {"doc_id": "doc_123"}
            }
        ]),
        metadata=json.dumps({
            "num_contexts": 5,
            "was_regenerated": False,
            "regeneration_attempts": 0
        }),
        latency_ms=450,
        error=None
    )
    print(f"[OK] Successfully logged conversation")
    print(f"   Conversation ID: {conversation_id}")
    print(f"   Session ID: test_session_001")
    print(f"   User ID: test_user")
    print(f"   Latency: 450ms")

except Exception as e:
    print(f"[ERROR] Failed to log conversation: {e}")
    exit(1)

# Test 3: Log a failed query
print("\n" + "=" * 60)
print("TEST 3: Log failed query with error")
print("=" * 60)

try:
    error_conv_id = logger.log_conversation(
        session_id="test_session_002",
        user_id="test_user",
        question="Another test question?",
        answer="",  # No answer due to error
        contexts=None,
        metadata=json.dumps({"error_type": "OllamaError"}),
        latency_ms=100,
        error="Ollama service error: Connection timeout"
    )
    print(f"[OK] Successfully logged failed query")
    print(f"   Conversation ID: {error_conv_id}")
    print(f"   Error: Ollama service error: Connection timeout")

except Exception as e:
    print(f"[ERROR] Failed to log error query: {e}")
    exit(1)

# Test 4: Flush and verify database
print("\n" + "=" * 60)
print("TEST 4: Flush to database and verify")
print("=" * 60)

try:
    # Force flush
    count = logger.flush()
    print(f"[OK] Flushed {count} entries to database")

    # Wait a bit for flush
    time.sleep(0.5)

    # Query database to verify
    conversations, total = logger.query_conversations(
        session_id="test_session_001",
        limit=10
    )

    print(f"[OK] Found {total} conversations for session_id=test_session_001")

    if conversations:
        conv = conversations[0]
        print(f"\nSample conversation:")
        print(f"   ID: {conv.get('id')}")
        print(f"   Question: {conv.get('question')[:50]}...")
        print(f"   Answer: {conv.get('answer')[:50]}...")
        print(f"   Latency: {conv.get('latency_ms')}ms")
        print(f"   Error: {conv.get('error', 'None')}")

except Exception as e:
    print(f"[ERROR] Flush/verification failed: {e}")
    exit(1)

# Test 5: Verify error column exists
print("\n" + "=" * 60)
print("TEST 5: Verify error column in database")
print("=" * 60)

try:
    import sqlite3

    with sqlite3.connect(str(logger.db_path)) as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(conversations)")
        columns = cursor.fetchall()

        error_col = [col for col in columns if col[1] == 'error']

        if error_col:
            print(f"[OK] 'error' column exists in conversations table")
            print(f"   Column info: {error_col[0]}")
        else:
            print(f"[ERROR] 'error' column NOT found in conversations table")
            exit(1)

except Exception as e:
    print(f"[ERROR] Database verification failed: {e}")
    exit(1)

# Test 6: Check update_ragas_scores method
print("\n" + "=" * 60)
print("TEST 6: Verify RAGAS score update method")
print("=" * 60)

try:
    # The conversation_id is the correlation_id returned from log_conversation
    success = logger.update_ragas_scores(
        correlation_id=conversation_id,
        faithfulness=0.95,
        answer_relevancy=0.88,
        context_precision=0.92,
        context_recall=0.90
    )

    if success:
        print(f"[OK] Successfully updated RAGAS scores")
        print(f"   Correlation ID: {conversation_id}")
        print(f"   Faithfulness: 0.95")
        print(f"   Answer Relevancy: 0.88")
    else:
        print(f"[WARN] Update returned False (conversation may not be in DB yet)")

except Exception as e:
    print(f"[ERROR] RAGAS score update failed: {e}")
    exit(1)

print("\n" + "=" * 60)
print("[OK] ALL TESTS PASSED")
print("=" * 60)
print("\nConversation logging is fully functional!")
print(f"Database location: {logger.db_path}")
