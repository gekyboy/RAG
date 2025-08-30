# chat.py
import rag.early_env
import sys, argparse
from rag.config import load_config
from rag.pipeline import RAGPipeline


def main():
    ap = argparse.ArgumentParser("Chat RAG (streaming)")
    ap.add_argument("--config", default="config.fast.yaml", help="Percorso file di config (es: config.fast.yaml | config.quality.yaml)")
    args = ap.parse_args()

    cfg = load_config(args.config)
    pipe = RAGPipeline(cfg)
    print(f"Chat RAG (streaming) – config: {args.config}")
    print("Comandi: 'exit'/'quit' per uscire, '/reset' per azzerare la conversazione.\n")

    history = []  # [{"role":"user","content":...},{"role":"assistant","content":...}, ...]

    while True:
        try:
            q = input("Tu: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not q:
            continue
        if q.lower() in {"exit", "quit", ":q"}:
            print("Bye!")
            break
        if q.lower() == "/reset":
            history.clear()
            print("✔️  Conversazione azzerata.")
            continue

        print("Assistente: ", end="", flush=True)
        acc = []
        for chunk in pipe.answer_stream(q, chat_history=history):
            acc.append(chunk)
            sys.stdout.write(chunk)
            sys.stdout.flush()
        print("")  # newline

        answer = "".join(acc)
        history.append({"role": "user", "content": q})
        history.append({"role": "assistant", "content": answer})

if __name__ == "__main__":
    main()
