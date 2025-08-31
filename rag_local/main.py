import rag.early_env
import argparse, json
from rag.config import load_config
from rag.pipeline import RAGPipeline


def cli():
    p = argparse.ArgumentParser("RAG Locale (IT)")
    p.add_argument("--mode", choices=["index", "query"], required=True)
    p.add_argument("--question", type=str, help="Domanda utente (mode=query)")
    p.add_argument("--config", type=str, default="fast", help="Config alias o path (fast | quality | default | path YAML)")
    args = p.parse_args()

    cfg = load_config(args.config)
    pipe = RAGPipeline(cfg)

    if args.mode == "index":
        pipe.index()
        print("✓ Indicizzazione completata.")
    else:
        if not args.question:
            raise SystemExit("Fornire --question in mode=query")
        out = pipe.answer(args.question)
        print("\n=== RISPOSTA ===\n")
        print(out["answer"])
       # print("\n=== PASSAGGI CITATI ===\n")
       # for i, c in enumerate(out["contexts"], 1):
       #     m = c.get("metadata", {})
       #     print(f"[{i}] {m.get('title')} (p.{m.get('page')}) — score={c.get('score_rerank'):.3f}")

if __name__ == "__main__":
    cli()
