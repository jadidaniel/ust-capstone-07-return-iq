"""Small embedded vector store (SQLite + numpy cosine) exposing the subset of the Chroma collection API the RAG
service uses. Used by default because the bundled ChromaDB Rust build crashes (access violation) on some Windows
machines; set VECTOR_STORE=chroma to use ChromaDB instead. Same tenant/upload metadata filters, same behaviour."""
import json
import sqlite3
import threading
from pathlib import Path

import numpy as np

_lock = threading.RLock()


def _match(meta: dict, where: dict | None) -> bool:
    if not where:
        return True
    if "$and" in where:
        return all(_match(meta, w) for w in where["$and"])
    if "$or" in where:
        return any(_match(meta, w) for w in where["$or"])
    for k, v in where.items():
        if isinstance(v, dict):
            if "$eq" in v and meta.get(k) != v["$eq"]:
                return False
            if "$ne" in v and meta.get(k) == v["$ne"]:
                return False
        elif meta.get(k) != v:
            return False
    return True


class LocalCollection:
    def __init__(self, db: "LocalClient", name: str):
        self.db, self.name = db, name

    def _rows(self, where=None, ids=None):
        with _lock:
            cur = self.db.conn.execute("SELECT id, doc, meta, emb FROM vec WHERE coll=?", (self.name,))
            rows = cur.fetchall()
        out = []
        for i, d, m, e in rows:
            meta = json.loads(m)
            if (ids is None or i in ids) and _match(meta, where):
                out.append((i, d, meta, e))
        return out

    def upsert(self, ids, documents, metadatas, embeddings):
        with _lock:
            self.db.conn.executemany(
                "INSERT OR REPLACE INTO vec(coll,id,doc,meta,emb) VALUES(?,?,?,?,?)",
                [(self.name, i, d, json.dumps(m), np.asarray(e, dtype=np.float32).tobytes()) for i, d, m, e in zip(ids, documents, metadatas, embeddings)])
            self.db.conn.commit()

    add = upsert

    def get(self, where=None, ids=None, limit=None, **_):
        rows = self._rows(where, set(ids) if ids else None)
        if limit:
            rows = rows[:limit]
        return {"ids": [r[0] for r in rows], "documents": [r[1] for r in rows], "metadatas": [r[2] for r in rows]}

    def delete(self, ids=None, where=None):
        rows = self._rows(where, set(ids) if ids else None)
        with _lock:
            self.db.conn.executemany("DELETE FROM vec WHERE coll=? AND id=?", [(self.name, r[0]) for r in rows])
            self.db.conn.commit()

    def count(self):
        return len(self._rows())

    def query(self, query_embeddings, n_results=10, where=None, include=None):
        q = np.asarray(query_embeddings[0], dtype=np.float32)
        rows = self._rows(where)
        res = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]], "embeddings": [[]]}
        if not rows:
            return res
        embs = np.stack([np.frombuffer(r[3], dtype=np.float32) for r in rows])
        sims = (embs @ q) / ((np.linalg.norm(embs, axis=1) + 1e-9) * (np.linalg.norm(q) + 1e-9))
        for idx in np.argsort(-sims)[:n_results]:
            i, d, m, _ = rows[idx]
            res["ids"][0].append(i)
            res["documents"][0].append(d)
            res["metadatas"][0].append(m)
            res["distances"][0].append(float(1.0 - sims[idx]))
            res["embeddings"][0].append(embs[idx].tolist())
        return res


class LocalClient:
    def __init__(self, path: str):
        Path(path).mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(Path(path) / "vectors.db"), check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("CREATE TABLE IF NOT EXISTS vec(coll TEXT, id TEXT, doc TEXT, meta TEXT, emb BLOB, PRIMARY KEY(coll,id))")
        self.conn.commit()

    def get_or_create_collection(self, name, metadata=None):
        return LocalCollection(self, name)
