import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from rag_local.rag.config import load_config
from rag_local.rag.embedder import Embedder
from rag_local.rag.vectorstore import VectorStore

def main():
    cfg = load_config("quality")
    persist = cfg.paths["persist_dir"]
    name = cfg.index.get("collection_name", "docs")
    print("persist_dir:", persist)
    print("collection:", name)

    # Init components
    emb = Embedder(cfg.embedding, cfg.ollama)
    vs = VectorStore(persist, collection_name=name)

    # Prepare small test batch
    ids = ["__test__2", "__test__3"]
    texts = [
        "prova gestione rifiuti in azienda con riferimento a normativa",
        "normativa sulla gestione dei rifiuti e procedure operative"
    ]
    metas = [{"source": "test_vs_add"}, {"source": "test_vs_add"}]

    # Create embeddings and add
    vecs = emb.encode_docs(texts)
    print("emb.shape:", vecs.shape if hasattr(vecs, "shape") else "n/a")

    before = vs.col.count()
    print("count(before):", before)
    vs.add(ids, texts, metas, vecs)
    after = vs.col.count()
    print("count(after):", after)

if __name__ == "__main__":
    main()
