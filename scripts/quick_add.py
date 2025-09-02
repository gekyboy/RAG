import numpy as np
from chromadb import PersistentClient
from chromadb.config import Settings
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from rag_local.rag.config import load_config

def main():
    cfg = load_config("quality")
    persist = cfg.paths["persist_dir"]
    name = (cfg.index.get("collection_name") or "docs")
    print("persist_dir:", persist)
    print("collection:", name)
    client = PersistentClient(path=persist, settings=Settings(anonymized_telemetry=False))
    col = client.get_or_create_collection(name=name, metadata={"hnsw:space":"cosine"})
    print("count(before):", col.count())
    # single dummy record (embedding 1024-dim like bge-m3)
    emb = np.zeros(1024, dtype=np.float32).tolist()
    try:
        col.add(ids=["__test__1"], documents=["hello world"], metadatas=[{"source":"test"}], embeddings=[emb])
        print("added 1 doc")
    except Exception as e:
        print("add error:", e)
    print("count(after):", col.count())

if __name__ == "__main__":
    main()
