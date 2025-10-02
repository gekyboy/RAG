"""
Live test of visualization endpoint with actual server.

This script tests the /api/viz/projection endpoint to verify
embeddings are loaded and accessible.
"""

import sys
import os
import time
import requests
import json

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

def wait_for_server(host="http://localhost:8000", timeout=30):
    """Wait for server to be ready."""
    print(f"Waiting for server at {host}...")
    start = time.time()

    while time.time() - start < timeout:
        try:
            response = requests.get(f"{host}/health", timeout=2)
            if response.status_code == 200:
                print(f"✅ Server is ready")
                return True
        except requests.exceptions.RequestException:
            pass

        time.sleep(1)
        print(".", end="", flush=True)

    print(f"\n❌ Server not ready after {timeout}s")
    return False

def test_visualization_endpoint():
    """Test visualization projection endpoint."""
    print("\n" + "=" * 60)
    print("Testing Visualization Endpoint (Live)")
    print("=" * 60)

    base_url = "http://localhost:8000"

    # Check if server is running
    print("\n1. Checking server health...")
    if not wait_for_server(base_url):
        print("   ❌ Server is not running")
        print("   Please start the server with: python start.py")
        return False

    # Get health status
    try:
        response = requests.get(f"{base_url}/health")
        health = response.json()
        print(f"   ✅ Server status: {health.get('status')}")
        print(f"      Ollama connected: {health.get('ollama_connected')}")
    except Exception as e:
        print(f"   ❌ Failed to get health status: {e}")
        return False

    # Test projection endpoint
    print("\n2. Testing projection endpoint...")
    try:
        payload = {
            "method": "tsne",
            "n_components": 2,
            "perplexity": 30.0
        }

        print(f"   Request: POST /api/viz/projection")
        print(f"   Payload: {json.dumps(payload, indent=2)}")

        response = requests.post(
            f"{base_url}/api/viz/projection",
            json=payload,
            timeout=60
        )

        print(f"   Response status: {response.status_code}")

        if response.status_code != 200:
            print(f"   ❌ Request failed")
            print(f"   Response: {response.text}")
            return False

        data = response.json()
        print(f"   ✅ Request successful")

    except requests.exceptions.Timeout:
        print(f"   ❌ Request timed out (projection computation may be slow on first run)")
        print(f"   Tip: Wait for embeddings to cache, then try again")
        return False
    except Exception as e:
        print(f"   ❌ Request failed: {e}")
        return False

    # Verify response structure
    print("\n3. Verifying response structure...")

    expected_keys = ['type', 'dimensions', 'points', 'metadata']
    missing_keys = [key for key in expected_keys if key not in data]

    if missing_keys:
        print(f"   ❌ Missing keys in response: {missing_keys}")
        print(f"   Found keys: {list(data.keys())}")
        return False

    print(f"   ✅ Response has all required keys")

    # Check points
    points = data.get('points', [])
    if len(points) == 0:
        print(f"   ❌ No points in response")
        return False

    print(f"   ✅ Response contains {len(points)} points")

    # Verify point structure
    print("\n4. Verifying point structure...")

    sample_point = points[0]
    point_keys = ['id', 'x', 'y', 'cluster', 'preview']
    missing_point_keys = [key for key in point_keys if key not in sample_point]

    if missing_point_keys:
        print(f"   ❌ Missing keys in point: {missing_point_keys}")
        print(f"   Found keys: {list(sample_point.keys())}")
        return False

    print(f"   ✅ Point structure is correct")
    print(f"      Sample: id={sample_point['id']}, x={sample_point['x']:.3f}, y={sample_point['y']:.3f}")
    print(f"      Preview: {sample_point['preview'][:50]}...")

    # Check dimensions
    print("\n5. Verifying dimensions...")

    dimensions = data.get('dimensions')
    if dimensions != 2:
        print(f"   ❌ Expected 2D projection, got {dimensions}D")
        return False

    print(f"   ✅ Projection is 2D as requested")

    # Check metadata
    print("\n6. Verifying metadata...")

    metadata = data.get('metadata', {})
    print(f"   Method: {metadata.get('method')}")
    print(f"   Total documents: {metadata.get('n_documents')}")
    print(f"   Cache hit: {metadata.get('cache_hit', False)}")

    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED - Visualization endpoint working!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Open visualization dashboard: http://localhost:3000/dashboard/viz")
    print("2. Verify scatter plot renders correctly")
    print("3. Test switching between projection methods (t-SNE, UMAP, PCA)")

    return True

if __name__ == "__main__":
    try:
        success = test_visualization_endpoint()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
