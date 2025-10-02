#!/usr/bin/env python3
"""
Test script for conversations API endpoints.

Verifies the new session-grouped conversation structure.
"""

import requests
import json
import sys

BASE_URL = "http://localhost:8000/api/analytics"

def test_list_conversations():
    """Test GET /api/analytics/conversations with grouping."""
    print("=" * 60)
    print("TEST 1: List Conversations (Grouped by Session)")
    print("=" * 60)

    response = requests.get(f"{BASE_URL}/conversations", params={"limit": 2})

    if response.status_code != 200:
        print(f"[FAIL] Status {response.status_code}")
        print(f"Response: {response.text}")
        return False

    data = response.json()

    # Verify structure
    checks = [
        ("conversations" in data, "Has 'conversations' key"),
        ("total" in data, "Has 'total' key"),
        (isinstance(data["conversations"], list), "conversations is a list"),
        (data["total"] > 0, f"Has conversations (total={data['total']})"),
    ]

    if data["conversations"]:
        conv = data["conversations"][0]
        checks.extend([
            ("session_id" in conv, "Conversation has 'session_id'"),
            ("messages" in conv, "Conversation has 'messages'"),
            ("created_at" in conv, "Conversation has 'created_at'"),
            ("updated_at" in conv, "Conversation has 'updated_at'"),
            (isinstance(conv["messages"], list), "messages is a list"),
        ])

        if conv["messages"]:
            msg = conv["messages"][0]
            checks.extend([
                ("role" in msg, "Message has 'role'"),
                ("content" in msg, "Message has 'content'"),
                ("timestamp" in msg, "Message has 'timestamp'"),
                ("feedback" in msg, "Message has 'feedback'"),
            ])

            if len(conv["messages"]) > 1:
                asst = conv["messages"][1]
                checks.extend([
                    (asst["role"] == "assistant", "Second message is assistant"),
                    ("metadata" in asst, "Assistant message has 'metadata'"),
                ])

    all_passed = True
    for passed, desc in checks:
        status = "[OK]" if passed else "[FAIL]"
        print(f"{status} {desc}")
        if not passed:
            all_passed = False

    print(f"\nSample response (first conversation):")
    if data["conversations"]:
        print(json.dumps(data["conversations"][0], indent=2)[:500] + "...")

    return all_passed


def test_single_conversation(session_id=None):
    """Test GET /api/analytics/conversations/{session_id}."""
    print("\n" + "=" * 60)
    print("TEST 2: Get Single Conversation")
    print("=" * 60)

    # Get a session_id if not provided
    if not session_id:
        response = requests.get(f"{BASE_URL}/conversations", params={"limit": 1})
        if response.status_code != 200:
            print("[FAIL] Could not get session_id for test")
            return False
        data = response.json()
        if not data["conversations"]:
            print("[FAIL] No conversations available")
            return False
        session_id = data["conversations"][0]["session_id"]

    print(f"Testing with session_id: {session_id[:16]}...")

    response = requests.get(f"{BASE_URL}/conversations/{session_id}")

    if response.status_code != 200:
        print(f"[FAIL] Status {response.status_code}")
        print(f"Response: {response.text}")
        return False

    data = response.json()

    # Verify structure
    checks = [
        ("session_id" in data, "Has 'session_id'"),
        ("messages" in data, "Has 'messages'"),
        ("created_at" in data, "Has 'created_at'"),
        ("updated_at" in data, "Has 'updated_at'"),
        (data["session_id"] == session_id, "Correct session_id returned"),
        (isinstance(data["messages"], list), "messages is a list"),
        (len(data["messages"]) > 0, "Has at least one message"),
    ]

    all_passed = True
    for passed, desc in checks:
        status = "[OK]" if passed else "[FAIL]"
        print(f"{status} {desc}")
        if not passed:
            all_passed = False

    print(f"\nMessages count: {len(data['messages'])}")

    return all_passed


def test_filters():
    """Test filtering parameters."""
    print("\n" + "=" * 60)
    print("TEST 3: Filter Parameters")
    print("=" * 60)

    tests = [
        ({"limit": 1}, "Limit filter"),
        ({"hasRating": False}, "No rating filter"),
        ({"limit": 5, "offset": 2}, "Pagination"),
    ]

    all_passed = True

    for params, desc in tests:
        response = requests.get(f"{BASE_URL}/conversations", params=params)
        passed = response.status_code == 200
        status = "[OK]" if passed else "[FAIL]"
        print(f"{status} {desc}: {params}")

        if passed and response.json().get("conversations"):
            data = response.json()
            print(f"   -> Returned {len(data['conversations'])} conversations (total: {data['total']})")

        if not passed:
            all_passed = False

    return all_passed


def test_404():
    """Test 404 handling."""
    print("\n" + "=" * 60)
    print("TEST 4: 404 Error Handling")
    print("=" * 60)

    response = requests.get(f"{BASE_URL}/conversations/nonexistent-session-id-12345")

    passed = response.status_code == 404
    status = "[OK]" if passed else "[FAIL]"
    print(f"{status} Returns 404 for non-existent session")

    if response.status_code == 404:
        data = response.json()
        print(f"   -> Error message: {data.get('error', 'N/A')}")

    return passed


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("CONVERSATIONS API TEST SUITE")
    print("=" * 60)
    print()

    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/conversations", params={"limit": 1}, timeout=5)
    except requests.exceptions.RequestException as e:
        print(f"[FATAL] Cannot connect to server at {BASE_URL}")
        print(f"Error: {e}")
        print("\nPlease start the backend server first:")
        print("  python start.py --backend-only")
        return 1

    # Run tests
    results = []
    results.append(("List Conversations", test_list_conversations()))
    results.append(("Single Conversation", test_single_conversation()))
    results.append(("Filter Parameters", test_filters()))
    results.append(("404 Handling", test_404()))

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    for test_name, passed in results:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status}: {test_name}")

    all_passed = all(r[1] for r in results)

    if all_passed:
        print("\nALL TESTS PASSED! The conversations API is working correctly.")
        return 0
    else:
        print("\nSOME TESTS FAILED. Please review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
