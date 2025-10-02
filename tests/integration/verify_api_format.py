#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API Format Verification Script
Tests that API responses match frontend TypeScript interfaces
"""
import json
import sys
import io
import urllib.request
import urllib.error

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def test_visualization_api():
    """Test visualization API format"""
    print("Testing Visualization API...")

    url = "http://localhost:8000/api/viz/projection"
    data = json.dumps({"method": "tsne", "n_components": 2}).encode('utf-8')
    headers = {'Content-Type': 'application/json'}

    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    try:
        with urllib.request.urlopen(req) as response:
            result = json.load(response)

            # Check required fields
            assert 'documents' in result, 'Missing documents field'
            assert 'clusters' in result, 'Missing clusters field'
            assert 'method' in result, 'Missing method field'
            assert isinstance(result['documents'], list), 'documents not a list'
            assert isinstance(result['clusters'], int), 'clusters not an int'

            # Check first document structure
            if result['documents']:
                doc = result['documents'][0]
                assert 'id' in doc, 'Missing id'
                assert 'coords' in doc, 'Missing coords'
                assert 'text' in doc, 'Missing text'
                assert 'cluster' in doc, 'Missing cluster'
                assert 'metadata' in doc, 'Missing metadata'
                assert isinstance(doc['coords'], list), 'coords not a list'
                print(f"✅ Visualization API format CORRECT")
                print(f"   - documents: {len(result['documents'])}")
                print(f"   - clusters: {result['clusters']}")
                print(f"   - method: {result['method']}")
                return True
            else:
                print('⚠️ No documents in response')
                return False

    except urllib.error.HTTPError as e:
        print(f'❌ HTTP Error: {e.code}')
        return False
    except Exception as e:
        print(f'❌ Error: {e}')
        return False

def test_analytics_api():
    """Test analytics API format"""
    print("\nTesting Analytics API...")

    url = "http://localhost:8000/api/dashboard/analytics?time_range=24h"

    try:
        with urllib.request.urlopen(url) as response:
            result = json.load(response)

            # Check required fields
            assert 'query_volume' in result, 'Missing query_volume'
            assert 'avg_latency' in result, 'Missing avg_latency'
            assert 'success_rate' in result, 'Missing success_rate'
            assert 'ragas_scores' in result, 'Missing ragas_scores'

            # Check nested structure for query_volume
            qv = result['query_volume']
            assert 'timestamps' in qv, 'Missing timestamps in query_volume'
            assert 'values' in qv, 'Missing values in query_volume'
            assert 'label' in qv, 'Missing label in query_volume'
            assert isinstance(qv['timestamps'], list), 'timestamps not a list'
            assert isinstance(qv['values'], list), 'values not a list'

            # Check avg_latency (can be None or have structure)
            if result['avg_latency'] is not None:
                assert 'timestamps' in result['avg_latency']
                assert 'values' in result['avg_latency']

            # Check ragas_scores
            ragas = result['ragas_scores']
            assert 'faithfulness' in ragas, 'Missing faithfulness'
            assert 'relevance' in ragas, 'Missing relevance'
            assert 'context_precision' in ragas, 'Missing context_precision'

            print(f"✅ Analytics API format CORRECT")
            print(f"   - query_volume entries: {len(qv['values'])}")
            print(f"   - avg_latency: {'Present' if result['avg_latency'] else 'None'}")
            print(f"   - success_rate: {'Present' if result['success_rate'] else 'None'}")
            return True

    except urllib.error.HTTPError as e:
        print(f'❌ HTTP Error: {e.code}')
        return False
    except Exception as e:
        print(f'❌ Error: {e}')
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    print("=" * 60)
    print("API Format Verification")
    print("=" * 60)

    viz_ok = test_visualization_api()
    analytics_ok = test_analytics_api()

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Visualization API: {'✅ PASS' if viz_ok else '❌ FAIL'}")
    print(f"Analytics API:     {'✅ PASS' if analytics_ok else '❌ FAIL'}")

    if viz_ok and analytics_ok:
        print("\n🎉 All API formats are CORRECT")
        sys.exit(0)
    else:
        print("\n❌ Some API formats are INCORRECT")
        sys.exit(1)
