from typing import List, Dict
import os
import chromadb
from chromadb.config import Settings


class VectorStore:
    def __init__(self, persist_dir: str):
        os.makedirs(persist_dir, exist_ok=True)
        # Telemetria off (ridondante ma sicuro)
        settings = Settings(anonymized_telemetry=False)
        self.client = chromadb.PersistentClient(path=persist_dir, settings=settings)
        self.col = self.client.get_or_create_collection(
            name="docs",
            metadata={"hnsw:space": "cosine"}
        )

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings):
        if not ids:
            return
        vecs = embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings
        self.col.add(ids=ids, documents=texts, metadatas=metadatas, embeddings=vecs)

    def query_by_vector(self, query_vec, top_k: int):
        res = self.col.query(query_embeddings=[query_vec.tolist()], n_results=top_k)
        hits = []
        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for i in range(len(ids)):
            hits.append({
                "id": ids[i],
                "text": docs[i],
                "metadata": metas[i],
                "score_dense": 1.0 - dists[i],
            })
        return hits
