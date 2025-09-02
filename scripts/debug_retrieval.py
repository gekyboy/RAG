import json
from chromadb import PersistentClient
from chromadb.config import Settings
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder

def inspect_collection(cfg_alias: str):
    print(f"\n=== Inspect profile: {cfg_alias} ===")
    cfg = load_config(cfg_alias)
    persist_dir = cfg.paths["persist_dir"]
    name = (cfg.index.get("collection_name") or "docs")
    print("persist_dir:", persist_dir)
    print("collection_name:", name)

    client = PersistentClient(path=persist_dir, settings=Settings(anonymized_telemetry=False))

    # List collections
    try:
        cols = client.list_collections()
        col_names = [getattr(c, "name", str(c)) for c in cols]
        print("collections:", col_names)
    except Exception as e:
        print("list_collections error:", e)

    col = client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})

    # Count
    try:
        c = col.count()
        print("count:", c)
    except Exception as e:
        print("count error:", e)

    # Peek
    try:
        pk = col.peek()
        if isinstance(pk, dict):
            print("peek.ids.len:", len(pk.get("ids", [])))
            print("peek.ids.head:", (pk.get("ids", [])[:5]))
        else:
            print("peek:", type(pk))
    except Exception as e:
        print("peek error:", e)

    # Get few docs with embeddings to check dimension
    try:
        got = col.get(limit=3, include=["ids", "documents", "embeddings", "metadatas"])
        if isinstance(got, dict):
            emb = got.get("embeddings", [])
            if emb and isinstance(emb, list) and emb[0] is not None:
                dim = len(emb[0])
            else:
                dim = None
            print("get.ids.len:", len(got.get("ids", []) or []))
            print("get.emb.dim:", dim)
            print("get.ids.head:", (got.get("ids", []) or [])[:3])
        else:
            print("get:", type(got))
    except Exception as e:
        print("get error:", e)

    # Build a query embedding and run a small query
    try:
        emb = Embedder(cfg.embedding, cfg.ollama)
        q = "rifiuti"
        qv = emb.encode_query(q)
        print("query.vec.dim:", len(qv))
        qr = col.query(query_embeddings=[qv.tolist()], n_results=5)
        print("query.ids:", (qr.get("ids", [[]])[0] if isinstance(qr, dict) else None))
        print("query.distances:", (qr.get("distances", [[]])[0] if isinstance(qr, dict) else None))
    except Exception as e:
        print("query error:", e)

def main():
    inspect_collection("quality")
    inspect_collection("fast")

if __name__ == "__main__":
    main()
