"""
Manual server test to diagnose issues.

Run this directly to test the server.
"""

import sys
from pathlib import Path
import time

# Add rag to path
sys.path.insert(0, str(Path(__file__).parents[2] / "rag"))

import httpx


def test_server_manually():
    """Manual test of server endpoints."""
    base_url = "http://127.0.0.1:8001"

    print("=" * 70)
    print("MANUAL SERVER TEST")
    print("=" * 70)

    # Test 1: Health Check
    print("\n[TEST 1] Health Check")
    try:
        response = httpx.get(f"{base_url}/health", timeout=10)
        print(f"  Status: {response.status_code}")
        print(f"  Response: {response.json()}")
    except Exception as e:
        print(f"  ERROR: {e}")
        print("\n  Make sure server is running:")
        print(f"    python C:\\eu\\ragprojectovv\\rag\\server_start.py --port 8001")
        return

    # Test 2: Root endpoint
    print("\n[TEST 2] Root Endpoint")
    try:
        response = httpx.get(f"{base_url}/", timeout=10)
        print(f"  Status: {response.status_code}")
        print(f"  Response: {response.json()}")
    except Exception as e:
        print(f"  ERROR: {e}")

    # Test 3: Metadata
    print("\n[TEST 3] Metadata Endpoint")
    try:
        response = httpx.get(f"{base_url}/api/metadata", timeout=10)
        print(f"  Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"  Ollama host: {data.get('ollama', {}).get('host')}")
            print(f"  Embedding model: {data.get('ollama', {}).get('embedding_model')}")
            print(f"  Generation model: {data.get('ollama', {}).get('generation_model')}")
        else:
            print(f"  Response: {response.text}")
    except Exception as e:
        print(f"  ERROR: {e}")

    # Test 4: Simple Query
    print("\n[TEST 4] Simple Query")
    try:
        response = httpx.post(
            f"{base_url}/api/query",
            json={
                "question": "What is a star?",
                "top_k": 3,
                "temperature": 0.1,
                "include_contexts": True
            },
            timeout=60
        )
        print(f"  Status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"  Question: {data.get('question')}")
            print(f"  Answer length: {len(data.get('answer', ''))} chars")
            print(f"  Contexts: {len(data.get('contexts', []))}")
            print(f"  Answer preview: {data.get('answer', '')[:200]}...")
        else:
            print(f"  Error response: {response.text}")
    except Exception as e:
        print(f"  ERROR: {e}")

    # Test 5: Invalid query (validation)
    print("\n[TEST 5] Validation Test (should fail)")
    try:
        response = httpx.post(
            f"{base_url}/api/query",
            json={"question": "", "top_k": 5},
            timeout=10
        )
        print(f"  Status: {response.status_code} (expected 422)")
        if response.status_code != 422:
            print(f"  WARNING: Should have returned 422 for validation error")
    except Exception as e:
        print(f"  ERROR: {e}")

    print("\n" + "=" * 70)
    print("TEST COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    print("\nStarting manual server test...")
    print("Ensure server is running on port 8001:")
    print("  cd C:\\eu\\ragprojectovv\\rag")
    print("  python server_start.py --port 8001\n")

    time.sleep(1)
    test_server_manually()
