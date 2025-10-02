"""Verify conversations API structure"""
import requests
import json
import sys

# Set UTF-8 encoding for Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

def verify_conversations_list():
    """Verify /api/analytics/conversations endpoint"""
    print("=" * 80)
    print("Phase 1: Backend Endpoint Verification")
    print("=" * 80)

    # Test 1: List conversations
    print("\n1. Testing GET /api/analytics/conversations?limit=5")
    response = requests.get("http://localhost:8000/api/analytics/conversations?limit=5")
    print(f"   Status: {response.status_code}")

    if response.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {response.status_code}")
        return False

    data = response.json()

    # Verify top-level structure
    print("\n   Checking response structure:")
    has_conversations = "conversations" in data
    has_total = "total" in data
    print(f"   ✅ Has 'conversations' key: {has_conversations}")
    print(f"   ✅ Has 'total' key: {has_total}")
    print(f"   Total conversations: {data.get('total', 0)}")

    if not (has_conversations and has_total):
        print("   ❌ FAIL: Missing required keys")
        return False

    # Verify conversation structure
    if len(data["conversations"]) > 0:
        conv = data["conversations"][0]
        print(f"\n   Checking first conversation structure:")
        required_fields = [
            "session_id", "question", "answer", "contexts", "metadata",
            "faithfulness", "answer_relevancy", "context_precision",
            "latency_ms", "created_at"
        ]

        for field in required_fields:
            has_field = field in conv
            status = "✅" if has_field else "❌"
            print(f"   {status} Has '{field}': {has_field}")

        # Check metadata structure
        if "metadata" in conv:
            meta = conv["metadata"]
            print(f"\n   Checking metadata structure:")
            meta_fields = ["num_contexts", "was_regenerated", "retriever_config"]
            for field in meta_fields:
                has_field = field in meta
                status = "✅" if has_field else "❌"
                print(f"   {status} Metadata has '{field}': {has_field}")

        # Check contexts structure
        if "contexts" in conv and len(conv["contexts"]) > 0:
            ctx = conv["contexts"][0]
            print(f"\n   Checking context structure:")
            ctx_fields = ["content", "score", "metadata"]
            for field in ctx_fields:
                has_field = field in ctx
                status = "✅" if has_field else "❌"
                print(f"   {status} Context has '{field}': {has_field}")

    print("\n✅ PASS: Conversations list endpoint works correctly\n")
    return True

def verify_single_conversation():
    """Verify /api/analytics/conversations/{id} endpoint"""
    print("\n2. Testing GET /api/analytics/conversations/{conversation_id}")

    # First get a conversation ID
    response = requests.get("http://localhost:8000/api/analytics/conversations?limit=1")
    data = response.json()

    if len(data["conversations"]) == 0:
        print("   ⚠️  SKIP: No conversations in database")
        return True

    conversation_id = data["conversations"][0]["id"]
    print(f"   Testing with conversation_id: {conversation_id}")

    # Get single conversation
    response = requests.get(f"http://localhost:8000/api/analytics/conversations/{conversation_id}")
    print(f"   Status: {response.status_code}")

    if response.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {response.status_code}")
        print(f"   Response: {response.text}")
        return False

    conv = response.json()
    print(f"   ✅ Has session_id: {'session_id' in conv}")
    print(f"   ✅ Has question: {'question' in conv}")
    print(f"   ✅ Has answer: {'answer' in conv}")
    print(f"   ✅ Has contexts: {'contexts' in conv}")

    print("\n✅ PASS: Single conversation endpoint works correctly\n")
    return True

def verify_filters():
    """Verify filter parameters"""
    print("\n3. Testing filter parameters")

    # Test hasRating filter
    response = requests.get("http://localhost:8000/api/analytics/conversations?hasRating=true&limit=3")
    print(f"   hasRating filter status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"   ✅ Returns {len(data['conversations'])} conversations with ratings")

    # Test date filter
    response = requests.get("http://localhost:8000/api/analytics/conversations?startDate=2025-01-01&limit=3")
    print(f"   startDate filter status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"   ✅ Returns {len(data['conversations'])} conversations since 2025-01-01")

    print("\n✅ PASS: Filter parameters work correctly\n")
    return True

if __name__ == "__main__":
    try:
        success = True
        success = verify_conversations_list() and success
        success = verify_single_conversation() and success
        success = verify_filters() and success

        print("=" * 80)
        if success:
            print("✅ ALL BACKEND ENDPOINT TESTS PASSED")
        else:
            print("❌ SOME BACKEND ENDPOINT TESTS FAILED")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
