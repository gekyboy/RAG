import yaml

# ---- utility comuni ----
BP = r"(?i)\\b(articolo|art\\.|artt\\.|capitolo|capo|sezione|paragrafo|titolo|allegato|comma)\\b|art\\.?\\s*\\d+|capo\\s+[IVXLC]+"

def save(p, cfg):
    with open(p, 'w', encoding='utf-8') as f:
        yaml.safe_dump(cfg, f, allow_unicode=True)

# ---- 1) FAST+ (nuova) ----
base = 'rag_local/config.fast.yaml'
out = 'rag_local/config.fast.plus.yaml'
with open(base, 'r', encoding='utf-8') as f:
    cfg = yaml.safe_load(f)
# a) parent-child leggero per preservare struttura
cfg.setdefault('ingest', {}).setdefault('tokenizer', {})
cfg['ingest']['tokenizer']['boundary_pattern'] = BP
cfg['ingest']['tokenizer']['child_target_tokens'] = 350
cfg['ingest']['tokenizer']['parent_target_tokens'] = 900
cfg['ingest']['tokenizer']['parent_child'] = True
# b) retriever: leggero boost a top-k e MMR meno aggressivo
retr = cfg.setdefault('retriever', {})
retr['top_k_dense'] = 50
retr['top_k_bm25'] = 40
retr.setdefault('mmr', {})
retr['mmr']['enable'] = True
retr['mmr']['lambda'] = 0.1
# c) fast: nessun reranker (rimane off)
# d) generator: opzionale, prova Mistral 7B q4_K_M per stile più asciutto
cfg.setdefault('generator', {})
cfg['generator']['model'] = cfg['generator'].get('model', 'mistral:7b-instruct-v0.2-q4_K_M')
save(out, cfg)
print('OK: creato config.fast.plus.yaml')

# ---- 2) QUALITY (rinforzo) ----
q = 'rag_local/config.quality.yaml'
with open(q, 'r', encoding='utf-8') as f:
    cfg = yaml.safe_load(f)
cfg.setdefault('ingest', {}).setdefault('tokenizer', {})
cfg['ingest']['tokenizer']['boundary_pattern'] = BP
cfg['ingest']['tokenizer']['child_target_tokens'] = 512
cfg['ingest']['tokenizer']['parent_target_tokens'] = 1500
retr = cfg.setdefault('retriever', {})
retr['top_k_dense'] = 60
retr['top_k_bm25'] = 50
retr.setdefault('mmr', {})
retr['mmr']['enable'] = True
retr['mmr']['lambda'] = 0.15
rr = cfg.setdefault('reranker', {})
rr['model_name'] = 'BAAI/bge-reranker-base'
rr['doc_char_limit'] = 1200
save(q, cfg)
print('OK: aggiornato config.quality.yaml')

# ---- 3) QUALITY.CUSTOM (resta ollama/bge-m3 + boundary robusto) ----
qc = 'rag_local/config.quality.custom.yaml'
with open(qc, 'r', encoding='utf-8') as f:
    cfg = yaml.safe_load(f)
cfg.setdefault('ingest', {}).setdefault('tokenizer', {})
cfg['ingest']['tokenizer']['boundary_pattern'] = BP
cfg['ingest']['tokenizer']['child_target_tokens'] = 512
cfg['ingest']['tokenizer']['parent_target_tokens'] = 1500
retr = cfg.setdefault('retriever', {})
retr['top_k_dense'] = 60
retr['top_k_bm25'] = 50
retr.setdefault('mmr', {})
retr['mmr']['enable'] = True
retr['mmr']['lambda'] = 0.15
rr = cfg.setdefault('reranker', {})
rr['model_name'] = 'BAAI/bge-reranker-base'
rr['doc_char_limit'] = 1200
# embedder rimane ollama/bge-m3 per compatibilità build
emb = cfg.setdefault('embedding', {})
emb['backend'] = 'ollama'
emb['model_name'] = 'bge-m3'
emb['concurrency'] = 4
save(qc, cfg)
print('OK: aggiornato config.quality.custom.yaml')
