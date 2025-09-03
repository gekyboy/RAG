import yaml
BP = r"(?i)\\b(articolo|art\\.|artt\\.|capitolo|capo|sezione|paragrafo|titolo|allegato|comma|scopo|campo di applicazione|riferimenti|termini e definizioni|responsabilita|responsabilità|modulistica|registrazioni)\\b|art\\.?\\s*\\d+|capo\\s+[IVXLC]+"

def load(p):
    return yaml.safe_load(open(p,encoding='utf-8'))

def save(p,cfg):
    with open(p,'w',encoding='utf-8') as f:
        yaml.safe_dump(cfg,f,allow_unicode=True)

# FAST+
p='rag_local/config.fast.plus.yaml'
cfg=load('rag_local/config.fast.plus.yaml') if __import__('os').path.exists(p) else load('rag_local/config.fast.yaml')
cfg.setdefault('ingest',{}).setdefault('tokenizer',{})
cfg['ingest']['tokenizer']['boundary_pattern']=BP
cfg['ingest']['tokenizer']['child_target_tokens']=350
cfg['ingest']['tokenizer']['parent_target_tokens']=900
cfg['ingest']['tokenizer']['parent_child']=True
retr=cfg.setdefault('retriever',{})
retr['top_k_dense']=50; retr['top_k_bm25']=40
retr.setdefault('mmr',{})
retr['mmr']['enable']=True; retr['mmr']['lambda']=0.10
cfg.setdefault('generator',{})['model']=cfg['generator'].get('model','mistral:7b-instruct-v0.2-q4_K_M')
save('rag_local/config.fast.plus.yaml',cfg)
print('OK: config.fast.plus.yaml aggiornato/creato')

# QUALITY
q='rag_local/config.quality.yaml'
cfg=load(q)
cfg.setdefault('ingest',{}).setdefault('tokenizer',{})
cfg['ingest']['tokenizer']['boundary_pattern']=BP
cfg['ingest']['tokenizer']['child_target_tokens']=512
cfg['ingest']['tokenizer']['parent_target_tokens']=1500
retr=cfg.setdefault('retriever',{})
retr['top_k_dense']=60; retr['top_k_bm25']=50
retr.setdefault('mmr',{})
retr['mmr']['enable']=True; retr['mmr']['lambda']=0.15
rr=cfg.setdefault('reranker',{})
rr['model_name']='BAAI/bge-reranker-base'; rr['doc_char_limit']=1200
save(q,cfg)
print('OK: config.quality.yaml aggiornato')

# QUALITY.CUSTOM (ollama/bge-m3)
qc='rag_local/config.quality.custom.yaml'
cfg=load(qc)
cfg.setdefault('ingest',{}).setdefault('tokenizer',{})
cfg['ingest']['tokenizer']['boundary_pattern']=BP
cfg['ingest']['tokenizer']['child_target_tokens']=512
cfg['ingest']['tokenizer']['parent_target_tokens']=1500
retr=cfg.setdefault('retriever',{})
retr['top_k_dense']=60; retr['top_k_bm25']=50
retr.setdefault('mmr',{})
retr['mmr']['enable']=True; retr['mmr']['lambda']=0.15
rr=cfg.setdefault('reranker',{})
rr['model_name']='BAAI/bge-reranker-base'; rr['doc_char_limit']=1200
emb=cfg.setdefault('embedding',{})
emb['backend']='ollama'; emb['model_name']='bge-m3'; emb['concurrency']=4
save(qc,cfg)
print('OK: config.quality.custom.yaml aggiornato')
