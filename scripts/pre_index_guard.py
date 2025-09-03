# -*- coding: utf-8 -*-
"""
Forza la rigenerazione del corpus se cambiano i parametri chiave di ingest.
- Legge la config YAML (es. config.quality.custom.yaml)
- Calcola un fingerprint con: boundary_pattern, child/parent tokens, embedding backend/model
- Confronta con data/corpus.meta.json: se diverso => rimuove data/corpus.jsonl
- Aggiorna corpus.meta.json
Uso:
  python scripts/pre_index_guard.py --config quality.custom
"""
import os, json, argparse, hashlib
from pathlib import Path
import yaml

# --- utility: risolve il nome file di config a partire dal "nome profilo" ---
def resolve_config_file(name: str) -> Path:
    # convenzione del repo: rag_local/config.<name>.yaml
    candidates = [
        Path(f"rag_local/config.{name}.yaml"),
        Path(f"rag_local/{name}.yaml"),
        Path(name),
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError(f"Config non trovata: {name}")

# --- calcola fingerprint dei parametri chiave ---
def make_fingerprint(cfg: dict) -> str:
    e = (cfg.get('embedding') or {})
    t = ((cfg.get('ingest') or {}).get('tokenizer') or {})
    payload = {
        'embedding_backend': e.get('backend'),
        'embedding_model': e.get('model_name'),
        'boundary_pattern': t.get('boundary_pattern'),
        'child_target_tokens': t.get('child_target_tokens'),
        'parent_target_tokens': t.get('parent_target_tokens'),
    }
    data = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True, help='Nome profilo, es: fast | quality | quality.custom | fast.plus')
    args = ap.parse_args()

    cfg_file = resolve_config_file(args.config)
    cfg = yaml.safe_load(open(cfg_file, 'r', encoding='utf-8'))
    fp = make_fingerprint(cfg)

    data_dir = Path('data')
    corpus_jsonl = data_dir / 'corpus.jsonl'
    corpus_meta = data_dir / 'corpus.meta.json'

    old_fp = None
    if corpus_meta.exists():
        try:
            old_fp = json.load(open(corpus_meta, 'r', encoding='utf-8')).get('fingerprint')
        except Exception:
            old_fp = None

    # Se fingerprint cambiato => forza rigenerazione corpus
    if old_fp != fp:
        if corpus_jsonl.exists():
            print('[GUARD] Parametri ingest cambiati: elimino corpus.jsonl per forzare re-chunking')
            corpus_jsonl.unlink()
        json.dump({'fingerprint': fp, 'config_file': str(cfg_file)}, open(corpus_meta, 'w', encoding='utf-8'))
        print('[GUARD] Aggiornato corpus.meta.json')
    else:
        print('[GUARD] Parametri invariati: nessuna azione')
