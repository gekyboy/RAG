from chromadb import PersistentClient
from chromadb.config import Settings
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from rag_local.rag.config import load_config

def main():
    cfg = load_config("quality")
    persist = cfg.paths["persist_dir"]
    client = PersistentClient(path=persist, settings=Settings(anonymized_telemetry=False))
    print("persist_dir:", persist)
    names = ["docs_pc", "docs"]
    for name in names:
        try:
            col = client.get_or_create_collection(name=name, metadata={"hnsw:space":"cosine"})
            c = col.count()
            print(f"collection {name} count:", c)
            try:
                pk = col.peek()
                ids = pk.get("ids", []) if isinstance(pk, dict) else []
                print(f"collection {name} peek ids:", ids[:5])
            except Exception as e:
                print(f"collection {name} peek error:", e)
        except Exception as e:
            print(f"error accessing collection {name}:", e)

if __name__ == "__main__":
    main()
