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
    "Qual è il flusso approvazione-revisione-archiviazione dei documenti del Sistema e chi lo governa?",
    "Quali fasi e processi di supporto concorrono alla pianificazione operativa?",
    "Quali controlli in produzione e quando si dà benestare ad avvio produzione?",
    "Quali obiettivi/attività chiave dell'industrializzazione prima della produzione?",
    "Come si esegue l'FMEA, come si valutano i fornitori e come si garantisce la rintracciabilità?"
]

def atomic_dump_json(data, path: Path) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(path))

def append_jsonl(record: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def load_questions(questions_file: str | None) -> List[str]:
    if not questions_file:
        return DEFAULT_QUESTIONS
    with open(questions_file, "r", encoding="utf-8") as f:
        return json.load(f)

def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="fast")
    parser.add_argument("--format", choices=["json", "jsonl"], default="jsonl")
    parser.add_argument("--output", default=None)
    parser.add_argument("--append-to", dest="append_to", default=None)
    parser.add_argument("--session-id", dest="session_id", default=None)
    parser.add_argument("--questions-file", dest="questions_file", default=None)
    args = parser.parse_args(argv)

    os.environ.setdefault("CHROMA_DB_DISABLE_ANALYTICS", "True")

    cfg = load_config(args.config)
    pipe = RAGPipeline(cfg)

    emb = cfg.embedding
    rr = cfg.reranker
    gen = cfg.generator
    embedding_backend = emb.get("backend")
    embedding_model = emb.get("model_name")
    reranker_model = rr.get("model_name")
    generator_model = gen.get("model")

    session_id = args.session_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = "jsonl" if args.format == "jsonl" else "json"
    default_name = RESULTS_DIR / f"risultati_{args.config}_light_{session_id}.{ext}"
    out_path = Path(args.output) if args.output else default_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    questions = load_questions(args.questions_file)

    if args.format == "jsonl":
        for q in questions:
            res = pipe.answer(q)
            record = {
                "session_id": session_id,
                "config": args.config,
                "question": q,
                "answer": res.get("answer"),
                "contexts": res.get("contexts"),
                "embedding_backend": embedding_backend,
                "embedding_model": embedding_model,
                "reranker_model": reranker_model,
                "generator_model": generator_model,
            }
            append_jsonl(record, out_path)
            if args.append_to:
                append_jsonl(record, Path(args.append_to))
            print(f"[OK] Salvata risposta: {q}")
        print(f"[DONE] Output: {out_path}")
    else:
        results: list[dict] = []
        for q in questions:
            res = pipe.answer(q)
            record = {
                "session_id": session_id,
                "config": args.config,
                "question": q,
                "answer": res.get("answer"),
                "contexts": res.get("contexts"),
                "embedding_backend": embedding_backend,
                "embedding_model": embedding_model,
                "reranker_model": reranker_model,
                "generator_model": generator_model,
            }
            results.append(record)
            atomic_dump_json(results, out_path)
            if args.append_to:
                append_jsonl(record, Path(args.append_to))
            print(f"[OK] Salvata risposta: {q}")
        print(f"[DONE] Output: {out_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
