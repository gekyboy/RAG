"""Verify end-to-end flow: Query -> Database -> Conversations API"""
import requests
import time
import sys

# Set UTF-8 encoding for Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

def test_e2e_flow():
    """Test that new queries appear in conversations dashboard"""
    print("=" * 80)
    print("Phase 3: End-to-End Data Integrity Test")
    print("=" * 80)

    # Step 1: Make a test query
    test_session = f"verification-test-{int(time.time())}"
    print(f"\n1. Making test query with session_id: {test_session}")

    query_payload = {
        "question": "Test for conversations dashboard verification",
        "session_id": test_session
    }

    try:
        response = requests.post(
            "http://localhost:8000/api/query",
            json=query_payload,
            timeout=30
        )
        print(f"   Query status: {response.status_code}")

        if response.status_code != 200:
            print(f"   ❌ FAIL: Query failed with status {response.status_code}")
            print(f"   Response: {response.text}")
            return False

        query_result = response.json()
        print(f"   ✅ Query succeeded")
        print(f"   Answer preview: {query_result.get('answer', '')[:100]}...")

    except Exception as e:
        print(f"   ❌ FAIL: Query request failed: {e}")
        return False

    # Step 2: Wait a moment for DB write
    print("\n2. Waiting for database write...")
    time.sleep(2)

    # Step 3: Retrieve from conversations API
    print("\n3. Retrieving conversation from API...")
    try:
        response = requests.get(
            f"http://localhost:8000/api/analytics/conversations?session_id={test_session}&limit=1"
        )
        print(f"   API status: {response.status_code}")

        if response.status_code != 200:
            print(f"   ❌ FAIL: API request failed with status {response.status_code}")
            return False

        data = response.json()
        conversations = data.get("conversations", [])

        if len(conversations) == 0:
            print(f"   ❌ FAIL: No conversation found with session_id {test_session}")
            return False

        conv = conversations[0]
        print(f"   ✅ Found conversation in database")
        print(f"\n   DEBUG: Conversation data:")
        import json
        print(json.dumps(conv, indent=2, default=str)[:1000])

        # Step 4: Verify data integrity
        print("\n4. Verifying data integrity...")

        checks = {
            "session_id matches": conv.get("session_id") == test_session,
            "has question": bool(conv.get("question")),
            "has answer": bool(conv.get("answer")),
            "has contexts": len(conv.get("contexts", [])) > 0,
            "has metadata": bool(conv.get("metadata")),
            "has RAGAS scores": all([
                conv.get("faithfulness") is not None,
                conv.get("answer_relevancy") is not None,
                conv.get("context_precision") is not None,
            ]),
            "has timestamp": bool(conv.get("created_at")),
            "has latency": conv.get("latency_ms") is not None,
        }

        all_passed = True
        for check_name, passed in checks.items():
            status = "✅" if passed else "❌"
            print(f"   {status} {check_name}: {passed}")
            if not passed:
                all_passed = False

        if not all_passed:
            print(f"\n   ❌ FAIL: Some data integrity checks failed")
            return False

        print("\n✅ PASS: End-to-end flow works correctly")
        print(f"\nConversation details:")
        print(f"   ID: {conv.get('id')}")
        print(f"   Session: {conv.get('session_id')}")
        print(f"   Question: {conv.get('question')}")
        print(f"   Faithfulness: {conv.get('faithfulness'):.3f}")
        print(f"   Answer Relevancy: {conv.get('answer_relevancy'):.3f}")
        print(f"   Context Precision: {conv.get('context_precision'):.3f}")
        print(f"   Latency: {conv.get('latency_ms')}ms")

        return True

    except Exception as e:
        print(f"   ❌ FAIL: API request failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    try:
        success = test_e2e_flow()
        print("\n" + "=" * 80)
        if success:
            print("✅ END-TO-END TEST PASSED")
        else:
            print("❌ END-TO-END TEST FAILED")
        print("=" * 80)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
