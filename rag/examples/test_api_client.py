#!/usr/bin/env python
"""
Example client for testing RAG API endpoints.

This demonstrates how to interact with the RAG server programmatically.

Requirements:
    - Server must be running: python server_start.py
    - httpx installed: pip install httpx
"""

import asyncio
import json
import httpx

BASE_URL = "http://127.0.0.1:8000"


async def test_health():
    """Test health check endpoint."""
    print("\n" + "="*60)
    print("Testing Health Check")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/health")
        data = response.json()

        print(f"Status Code: {response.status_code}")
        print(f"Response:")
        print(json.dumps(data, indent=2))

        return data


async def test_query(question: str, top_k: int = 5):
    """Test query endpoint."""
    print("\n" + "="*60)
    print(f"Testing Query: {question}")
    print("="*60)

    async with httpx.AsyncClient(timeout=60.0) as client:
        request_data = {
            "question": question,
            "top_k": top_k,
            "include_contexts": True,
        }

        print(f"\nRequest:")
        print(json.dumps(request_data, indent=2))

        try:
            response = await client.post(
                f"{BASE_URL}/api/query",
                json=request_data
            )

            print(f"\nStatus Code: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                print(f"\nQuestion: {data['question']}")
                print(f"\nAnswer:\n{data['answer']}\n")

                if data.get('contexts'):
                    print(f"Retrieved {len(data['contexts'])} contexts:")
                    for i, ctx in enumerate(data['contexts'][:3], 1):
                        print(f"\n  Context {i} (score: {ctx['score']:.3f}):")
                        print(f"    {ctx['content'][:200]}...")

                print(f"\nMetadata:")
                print(f"  - Contexts retrieved: {data['metadata']['num_contexts']}")
                print(f"  - Regenerated: {data['metadata']['was_regenerated']}")
                print(f"  - Attempts: {data['metadata']['regeneration_attempts']}")

                return data
            else:
                print(f"\nError Response:")
                print(json.dumps(response.json(), indent=2))
                return None

        except httpx.RequestError as e:
            print(f"\nRequest failed: {e}")
            return None


async def test_websocket_chat(question: str):
    """Test WebSocket chat endpoint."""
    print("\n" + "="*60)
    print(f"Testing WebSocket Chat: {question}")
    print("="*60)

    import websockets

    uri = f"ws://127.0.0.1:8000/ws/chat"

    try:
        async with websockets.connect(uri) as websocket:
            # Send question
            message = json.dumps({"message": question})
            await websocket.send(message)
            print(f"\nSent: {question}\n")

            print("Streaming response:")
            full_answer = ""

            # Receive streaming response
            while True:
                try:
                    response = await websocket.recv()
                    chunk = json.loads(response)

                    if chunk["type"] == "status":
                        print(f"\n[Status] {chunk['content']}")

                    elif chunk["type"] == "contexts":
                        print(f"[Contexts] {chunk['content']}")

                    elif chunk["type"] == "token":
                        # Print tokens as they arrive
                        print(chunk["content"], end="", flush=True)
                        full_answer += chunk["content"]

                    elif chunk["type"] == "done":
                        print("\n\n[Done] Query completed")
                        print(f"Total message count: {chunk['data']['message_count']}")
                        break

                    elif chunk["type"] == "error":
                        print(f"\n[Error] {chunk['content']}")
                        break

                except websockets.exceptions.ConnectionClosed:
                    print("\n\nConnection closed")
                    break

            return full_answer

    except Exception as e:
        print(f"\nWebSocket error: {e}")
        return None


async def test_metadata():
    """Test metadata endpoint."""
    print("\n" + "="*60)
    print("Testing Metadata")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/api/metadata")

        print(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"\nConfiguration:")
            print(json.dumps(data, indent=2))
            return data
        else:
            print(f"\nError: {response.json()}")
            return None


async def main():
    """Run all tests."""
    print("="*60)
    print("RAG API Client Test Suite")
    print("="*60)
    print("\nMake sure the server is running:")
    print("  python server_start.py")
    print("")

    # Test health
    health_data = await test_health()

    if not health_data.get("ollama_connected"):
        print("\n" + "!"*60)
        print("WARNING: Ollama is not connected!")
        print("Make sure Ollama is running: ollama serve")
        print("!"*60)

    # Test metadata
    await test_metadata()

    # Test query (will work only if pipeline is initialized)
    print("\n\nAttempting query test...")
    print("(This will fail with 503 if no corpus is loaded)")

    await test_query("What is the luminosity limit?", top_k=5)

    # Test WebSocket (optional - requires websockets package)
    print("\n\nAttempting WebSocket test...")
    print("(Skip if websockets package not installed)")

    try:
        import websockets
        await test_websocket_chat("What is gravitational redshift?")
    except ImportError:
        print("⚠ Websockets package not installed, skipping WebSocket test")
        print("  Install with: pip install websockets")
    except Exception as e:
        print(f"⚠ WebSocket test failed: {e}")

    print("\n" + "="*60)
    print("Tests completed!")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
