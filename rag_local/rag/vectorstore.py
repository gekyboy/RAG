from typing import List, Dict
import os
import chromadb
from chromadb.config import Settings
import sys, io, contextlib


@contextlib.contextmanager
def _silence_console():
    """Sopprime temporaneamente stdout/stderr (per evitare spam di warning dai backend)."""
    _out, _err = sys.stdout, sys.stderr
    try:
        sys.stdout = io.StringIO()
        sys.stderr = io.StringIO()
        yield
    finally:
        sys.stdout = _out
        sys.stderr = _err


class VectorStore:
    def __init__(self, persist_dir: str, collection_name: str = "docs"):
        os.makedirs(persist_dir, exist_ok=True)
        # Telemetria off (ridondante ma sicuro)
        settings = Settings(anonymized_telemetry=False)
        self.client = chromadb.PersistentClient(path=persist_dir, settings=settings)
        self.col = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def add(self, ids: List[str], texts: List[str], metadatas: List[Dict], embeddings):
        if not ids:
            return
        vecs = embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings

        # 1) Determina quali ID esistono già per evitare "Add of existing embedding ID"
        existing: set = set()
        try:
            resp = self.col.get(ids=ids)  # Chroma 0.5.x
            ids_field = resp.get("ids", [])
            if ids_field:
                if isinstance(ids_field[0], list):
                    existing = set(ids_field[0])
                else:
                    existing = set(ids_field)
        except Exception:
            existing = set()

        idx_existing = [i for i, _id in enumerate(ids) if _id in existing]
        idx_new = [i for i, _id in enumerate(ids) if _id not in existing]

        # 2) Se possibile, usa update() per gli ID esistenti (no add → niente warning)
        if idx_existing and hasattr(self.col, "update"):
            CHUNK = 512
            for i in range(0, len(idx_existing), CHUNK):
                chunk = idx_existing[i:i + CHUNK]
                try:
                    with _silence_console():
                        self.col.update(
                            ids=[ids[k] for k in chunk],
                            documents=[texts[k] for k in chunk],
                            metadatas=[metadatas[k] for k in chunk],
                            embeddings=[vecs[k] for k in chunk] if isinstance(vecs, list) else [vecs[k] for k in chunk]
                        )
                except Exception:
                    # Fallback per-item update
                    for k in chunk:
                        try:
                            with _silence_console():
                                self.col.update(
                                    ids=[ids[k]],
                                    documents=[texts[k]],
                                    metadatas=[metadatas[k]],
                                    embeddings=[vecs[k]] if isinstance(vecs, list) else [vecs[k]]
                                )
                        except Exception:
                            continue

        # 3) Aggiungi solo i nuovi ID con add(); se disponibile upsert, preferisci upsert per i nuovi
        if idx_new:
            CHUNK = 512
            if hasattr(self.col, "upsert"):
                for i in range(0, len(idx_new), CHUNK):
                    chunk = idx_new[i:i + CHUNK]
                    try:
                        with _silence_console():
                            self.col.upsert(
                                ids=[ids[k] for k in chunk],
                                documents=[texts[k] for k in chunk],
                                metadatas=[metadatas[k] for k in chunk],
                                embeddings=[vecs[k] for k in chunk] if isinstance(vecs, list) else [vecs[k] for k in chunk]
                            )
                    except Exception:
                        # Fallback per-item
                        for k in chunk:
                            try:
                                with _silence_console():
                                    self.col.upsert(
                                        ids=[ids[k]],
                                        documents=[texts[k]],
                                        metadatas=[metadatas[k]],
                                        embeddings=[vecs[k]] if isinstance(vecs, list) else [vecs[k]]
                                    )
                            except Exception:
                                continue
            else:
                # Nessun upsert: usa add() solo per i nuovi
                ids_new = [ids[k] for k in idx_new]
                texts_new = [texts[k] for k in idx_new]
                metas_new = [metadatas[k] for k in idx_new]
                vecs_new = [vecs[k] for k in idx_new] if isinstance(vecs, list) else [vecs[k] for k in idx_new]
                try:
                    with _silence_console():
                        self.col.add(ids=ids_new, documents=texts_new, metadatas=metas_new, embeddings=vecs_new)
                except Exception:
                    for i in range(len(ids_new)):
                        try:
                            with _silence_console():
                                self.col.add(ids=[ids_new[i]], documents=[texts_new[i]], metadatas=[metas_new[i]], embeddings=[vecs_new[i]])
                        except Exception:
                            continue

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

    def get_by_where(self, where: dict, limit: int = 128):
        """Fetch documents by metadata filter (Chroma where=...)."""
        try:
            with _silence_console():
                res = self.col.get(where=where, limit=limit, include=["ids", "metadatas", "documents"])
        except Exception:
            return []
        ids = res.get("ids", [])
        docs = res.get("documents", [])
        metas = res.get("metadatas", [])
        if ids and isinstance(ids[0], list):
            ids = ids[0]
        if docs and isinstance(docs[0], list):
            docs = docs[0]
        if metas and isinstance(metas[0], list):
            metas = metas[0]
        results = []
        n = min(len(ids), len(docs), len(metas))
        for i in range(n):
            results.append({"id": ids[i], "text": docs[i], "metadata": metas[i]})
        return results

    def fetch_parent_group(self, doc_id: str, parent_group: int, limit: int = 64):
        """Return all child chunks for a given (doc_id, parent_group), ordered by child_index."""
        items = self.get_by_where(where={"doc_id": doc_id, "parent_group": parent_group}, limit=limit)
        try:
            items.sort(key=lambda x: int(x.get("metadata", {}).get("child_index", 0)))
        except Exception:
            pass
        return items
