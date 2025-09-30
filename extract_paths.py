import yaml

with open('rag_local/config.quality.yaml', 'r') as f:
    cfg = yaml.safe_load(f)
    
print(f"PDF dir: {cfg['paths']['pdf_dir']}")
print(f"Corpus JSONL: {cfg['paths']['corpus_jsonl']}")
print(f"Persist dir: {cfg['paths']['persist_dir']}")
