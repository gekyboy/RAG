import yaml
p='rag_local/config.quality.custom.yaml'
cfg=yaml.safe_load(open(p,encoding='utf-8'))
cfg.setdefault('generator',{})['model']='qwen2.5:7b-instruct'
open(p,'w',encoding='utf-8').write(yaml.safe_dump(cfg,allow_unicode=True))
print('OK: generator -> qwen2.5:7b-instruct')
