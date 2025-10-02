import json

# Check first entry in corpus
with open('C:/eu/ragprojectovv/data/corpus.enriched.jsonl', 'r', encoding='utf-8') as f:
    first_line = f.readline()
    doc = json.loads(first_line)

    print("First document in corpus:")
    print(f"  ID: {doc.get('id', 'MISSING')}")
    print(f"  Title: {doc.get('title', 'MISSING')}")
    print(f"  Content length: {len(doc.get('content', ''))}")
    print(f"  Content preview: {doc.get('content', '')[:100]}")
    print(f"  Has 'text' field: {'text' in doc}")
    if 'text' in doc:
        print(f"  Text length: {len(doc.get('text', ''))}")
        print(f"  Text preview: {doc.get('text', '')[:100]}")
