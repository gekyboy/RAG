import os
import json
import argparse
import datetime
from typing import List

from rag_local.rag.config import load_config
from rag_local.rag.pipeline import RAGPipeline

# --- Domande LI/PS per smoke test veloce ---
DEFAULT_QUESTIONS: List[str] = [
    "Qual è il flusso approvazione-revisione-archiviazione dei documenti del Sistema e chi lo governa?",
    "Quali fasi e processi di supporto concorrono alla pianificazione operativa?",
    "Quali controlli in produzione e quando si dà benestare ad avvio produzione?",
    "Quali obiettivi/attività chiave dell'industrializzazione prima della produzione?",
    "Come si esegue l'FMEA, come si valutano i fornitori e come si garantisce la rintracciabilità?"
]

# --- Scrittura atomica JSON (per formato json), per evitare file corrotti ---
def atomic_dump_json(data, path: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

# --- Append JSONL (una riga per record) ---
def append_jsonl(record: dict, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

# --- Carica domande da file opzionale ---
def load_questions(questions_file: str) -> List[str]:
    if not questions_file:
        return DEFAULT_QUESTIONS
    with open(questions_file, "r", encoding="utf-8") as f:
        return json.load(f)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="fast")
    parser.add_argument("--format", choices=["json", "jsonl"], default="jsonl")
    parser.add_argument("--output", default=None)
    parser.add_argument("--append-to", dest="append_to", default=None)
    parser.add_argument("--session-id", dest="session_id", default=None)
    parser.add_argument("--questions-file", dest="questions_file", default=None)
    args = parser.parse_args()

    # Disabilita telemetria Chroma a livello di processo (opzionale, oltre al .bat)
    os.environ.setdefault("CHROMA_DB_DISABLE_ANALYTICS", "True")

    cfg = load_config(args.config)
    pipe = RAGPipeline(cfg)

    # Extract model info for tracking
    emb=cfg.embedding
    rr=cfg.reranker
    gen=cfg.generator
    embedding_backend = emb.get('backend')
    embedding_model = emb.get('model_name')
    reranker_model = rr.get('model_name')
    generator_model = gen.get('model')

    session_id = args.session_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = "jsonl" if args.format == "jsonl" else "json"
    default_name = f"results/risultati_{args.config}_light_{session_id}.{ext}"
    out_path = args.output or default_name
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    questions = load_questions(args.questions_file)

    if args.format == "jsonl":
        # Scrittura incrementale: una riga per ogni domanda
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
                "generator_model": generator_model
            }
            append_jsonl(record, out_path)
            if args.append_to:
                append_jsonl(record, args.append_to)
            print(f"[OK] Salvata risposta: {q}")
        print(f"[DONE] Output: {out_path}")
    else:
        # JSON classico con salvataggio atomico a ogni ciclo
        results = []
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
                "generator_model": generator_model
            }
            results.append(record)
            atomic_dump_json(results, out_path)
            if args.append_to:
                append_jsonl(record, args.append_to)  # log unificato sempre JSONL
            print(f"[OK] Salvata risposta: {q}")
        print(f"[DONE] Output: {out_path}")
