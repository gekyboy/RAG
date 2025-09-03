import json
for i, line in enumerate(open('logs/queries_unified.jsonl', encoding='utf-8')):
    rec = json.loads(line)
    print(i+1, rec.get('config'), rec.get('embedding_backend'), rec.get('embedding_model'), rec.get('reranker_model'), rec.get('generator_model'))
    if i >= 4: break
