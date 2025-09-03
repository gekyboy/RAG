import os
import json
import argparse
import datetime
from pathlib import Path
from typing import List

from rag_local.rag.config import load_config
from rag_local.rag.pipeline import RAGPipeline

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "run_query" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_QUESTIONS: List[str] = [
  "Procedura completa gestione documenti del Sistema (emissione, revisione, archiviazione, ruoli)",
  "Fasi e responsabilità della pianificazione dei processi (PS-08_01)",
  "Controlli in-process e benestare alla produzione (PS-08_05)",
  "Obiettivi/attività industrializzazione prima della produzione (PS-08_03)",
  "FMEA / Qualifica fornitori / Rintracciabilità (IL-08_04 / IL-08_06 / IL-08_13)"
]

def load_questions(path: str | None):
  if not path:
    return DEFAULT_QUESTIONS
  return json.load(open(path, 'r', encoding='utf-8'))

def append_jsonl(path: Path, rec: dict):
  path.parent.mkdir(parents=True, exist_ok=True)
  with open(path, 'a', encoding='utf-8') as f:
    f.write(json.dumps(rec, ensure_ascii=False) + '\n')

def main(argv: List[str] | None = None) -> int:
  p = argparse.ArgumentParser()
  p.add_argument('--config', default='quality.custom')
  p.add_argument('--format', choices=['json', 'jsonl'], default='jsonl')
  p.add_argument('--output', default=None)
  p.add_argument('--append-to', dest='append_to', default=str(RESULTS_DIR / 'queries_unified.jsonl'))
  p.add_argument('--questions-file', dest='qfile', default=None)
  p.add_argument('--session-id', dest='sid', default=None)
  args = p.parse_args(argv)

  os.environ.setdefault('CHROMA_DB_DISABLE_ANALYTICS', 'True')
  cfg = load_config(args.config)
  pipe = RAGPipeline(cfg)

  sid = args.sid or datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
  ext = 'jsonl' if args.format == 'jsonl' else 'json'
  out = Path(args.output) if args.output else RESULTS_DIR / f"risultati_{args.config}_{sid}.{ext}"
  out.parent.mkdir(parents=True, exist_ok=True)

  emb = cfg.embedding
  rr = cfg.reranker
  gen = cfg.generator

  Q = load_questions(args.qfile)

  if args.format == 'jsonl':
    for q in Q:
      res = pipe.answer(q)
      rec = {
        'session_id': sid, 'config': args.config,
        'embedding_backend': emb.get('backend'),
        'embedding_model': emb.get('model_name'),
        'reranker_model': rr.get('model_name'),
        'generator_model': gen.get('model'),
        'question': q, 'answer': res.get('answer'), 'contexts': res.get('contexts')
      }
      append_jsonl(out, rec)
      if args.append_to:
        append_jsonl(Path(args.append_to), rec)
      print('[OK]', q)
    print('[DONE]', out)
  else:
    results: list[dict] = []

    def atomic_dump(data: list[dict], path: Path):
      tmp = path.with_suffix(path.suffix + '.tmp')
      tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
      os.replace(str(tmp), str(path))

    for q in Q:
      res = pipe.answer(q)
      rec = {
        'session_id': sid, 'config': args.config,
        'embedding_backend': emb.get('backend'),
        'embedding_model': emb.get('model_name'),
        'reranker_model': rr.get('model_name'),
        'generator_model': gen.get('model'),
        'question': q, 'answer': res.get('answer'), 'contexts': res.get('contexts')
      }
      results.append(rec)
      atomic_dump(results, out)
      if args.append_to:
        append_jsonl(Path(args.append_to), rec)
      print('[OK]', q)
    print('[DONE]', out)
  return 0

if __name__ == '__main__':
  raise SystemExit(main())
