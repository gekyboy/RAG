#!/usr/bin/env python3
"""Debug script to check context fields from retrieval."""

import json
import sys
sys.path.insert(0, 'C:/eu/ragprojectovv/rag')

# Make a query and print context structure
import requests

response = requests.post(
    "http://localhost:8000/api/query",
    json={
        "question": "What is waste management?",
        "include_contexts": True
    }
)

result = response.json()

print("Response status:", response.status_code)
print("\nContext structure:")
for i, ctx in enumerate(result.get("contexts", [])[:2], 1):
    print(f"\nContext {i}:")
    print(f"  Keys: {list(ctx.keys())}")
    print(f"  Has 'content': {'content' in ctx}")
    print(f"  Has 'text': {'text' in ctx}")
    if 'content' in ctx:
        print(f"  content length: {len(ctx['content'])}")
        print(f"  content preview: {ctx['content'][:100]}...")
    if 'text' in ctx:
        print(f"  text length: {len(ctx['text'])}")
        print(f"  text preview: {ctx['text'][:100]}...")
