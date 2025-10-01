#!/bin/bash
# Test script for running RAG server using curl
# Make sure the server is running: python server_start.py

echo "============================================================"
echo "RAG Server Manual Test Script (using curl)"
echo "============================================================"
echo ""
echo "Make sure the server is running first:"
echo "  python server_start.py"
echo ""
echo "Press Enter to continue with tests..."
read

BASE_URL="http://127.0.0.1:8000"

echo ""
echo "1. Testing root endpoint..."
curl -s "$BASE_URL/" | python -m json.tool
echo ""

echo ""
echo "2. Testing health check..."
curl -s "$BASE_URL/health" | python -m json.tool
echo ""

echo ""
echo "3. Testing metadata..."
curl -s "$BASE_URL/api/metadata" | python -m json.tool
echo ""

echo ""
echo "4. Testing query endpoint (will fail if no corpus loaded)..."
curl -s -X POST "$BASE_URL/api/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the luminosity limit?",
    "top_k": 5,
    "include_contexts": true
  }' | python -m json.tool
echo ""

echo ""
echo "============================================================"
echo "Tests completed!"
echo "============================================================"
