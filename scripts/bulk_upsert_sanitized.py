import sys, os, json, time
import numpy as np

# Make repo packages importable when run as a script
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.vectorstore import VectorStore

def load_corpus(corpus_path: str):
    items = []
    with open(corpus_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                # Expect keys: id, text, metadata
                if not obj.get("id") or not obj.get("text"):
                    continue
                items.append(obj)
            except Exception:
                continue
    return items

def sanitize_meta(meta: dict) -> dict:
    out = {}
    for k, v in (meta or {}).items():
        # Allow only scalar JSON primitives; stringify everything else (e.g., nested dicts/lists)
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        else:
            try:
                out[k] = json.dumps(v, ensure_ascii=False)
            except Exception:
                out[k] = str(v)
    return out

def chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i : i + n]

def main():
    cfg = load_config("quality")
    persist = cfg.paths["persist_dir"]
    name = cfg.index.get("collection_name", "docs")
    corpus_path = cfg.paths["corpus_jsonl"]

    print("persist_dir:", persist)
    print("collection:", name)
    print("corpus_jsonl:", corpus_path)

    if not os.path.isfile(corpus_path):
        print("ERROR: corpus file not found")
        sys.exit(1)

    items = load_corpus(corpus_path)
    print("loaded corpus items:", len(items))
    if not items:
        print("empty corpus")
        return

    emb = Embedder(cfg.embedding, cfg.ollama)
    vs = VectorStore(persist, collection_name=name)

    B = 32
    total = len(items)
    processed = 0
    t0 = time.time()

    for batch in chunks(items, B):
        ids = [r["id"] for r in batch]
        texts = [r["text"] for r in batch]
        metas = [sanitize_meta(r.get("metadata", {})) for r in batch]

        # compute embeddings
        vecs = emb.encode_docs(texts)

        before = vs.col.count()
        vs.add(ids, texts, metas, vecs)
        after = vs.col.count()

        processed += len(batch)
        print(f"batch added: {len(batch)} | count {before} -> {after} | progress {processed}/{total}")

    dt = time.time() - t0
    print(f"Done. processed={processed} in {dt:.1f}s; final count={vs.col.count()}")

if __name__ == "__main__":
    main()
