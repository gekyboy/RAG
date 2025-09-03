import yaml
p='rag_local/config.quality.custom.yaml'
cfg=yaml.safe_load(open(p,encoding='utf-8'))
cfg.setdefault('generator',{})['model']='mistral:7b-instruct-v0.2-q4_K_M'
open(p,'w',encoding='utf-8').write(yaml.safe_dump(cfg,allow_unicode=True))
print('OK: generator -> mistral:7b-instruct-v0.2-q4_K_M')
