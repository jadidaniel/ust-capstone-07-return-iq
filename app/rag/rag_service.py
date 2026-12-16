"""RAG service (rag-index skill): vector store (embedded SQLite store by default, ChromaDB optional) + Ollama nomic-embed-text embeddings, tenant-filtered and cited.

Control 9: tenant_id / upload_id filters are added IN CODE to every query (never chosen by the model). Public
playbooks/glossary are readable by all; reviews and merchant policies only by their owner.
Control 10: documents are sanitised and injection-scanned before indexing (poisoned playbooks are rejected) and
again before prompting; retrieved chunks are spotlighted in <untrusted_review> tags.
If Ollama is unreachable the embedder falls back to a local hashing embedder (separate collection) so tests and
offline demos still work.
"""
import asyncio
import hashlib
import math
import re
import time
from pathlib import Path

import numpy as np

from app import config
from app.guardrails import audit, injection, pii, sanitizer
from app.guardrails.egress import guarded_client

DIM = 384
_ollama_ok = {"v": None, "t": 0.0}
_client = {"c": None, "path": None}


# ------------------------------------------------------------------ embeddings
def hash_embed(text: str) -> list[float]:
    v = np.zeros(DIM, dtype=np.float32)
    words = re.findall(r"[a-z0-9]+", text.lower())
    grams = words + [a + "_" + b for a, b in zip(words, words[1:])]
    for g in grams:
        h = int(hashlib.md5(g.encode()).hexdigest(), 16)
        v[h % DIM] += 1.0 if (h >> 100) & 1 else -1.0
    n = float(np.linalg.norm(v))
    return (v / n).tolist() if n else v.tolist()


async def _ollama_embed(texts: list[str]) -> list[list[float]]:
    out = []
    async with guarded_client(120) as c:
        for i in range(0, len(texts), 32):
            batch = texts[i:i + 32]
            r = await c.post(f"{config.OLLAMA_URL}/api/embed", json={"model": config.EMBED_MODEL, "input": batch})
            if r.status_code == 200 and "embeddings" in r.json():
                out.extend(r.json()["embeddings"])
                continue
            for t in batch:  # older Ollama
                r = await c.post(f"{config.OLLAMA_URL}/api/embeddings", json={"model": config.EMBED_MODEL, "prompt": t})
                r.raise_for_status()
                out.append(r.json()["embedding"])
    return out


async def ollama_available() -> bool:
    if time.time() - _ollama_ok["t"] < 60 and _ollama_ok["v"] is not None:
        return _ollama_ok["v"]
    try:
        v = len((await _ollama_embed(["ping"]))[0]) > 0
    except Exception:
        v = False
    _ollama_ok.update(v=v, t=time.time())
    return v


async def pick_backend() -> str:
    if config.EMBED_BACKEND in ("ollama", "hash"):
        return config.EMBED_BACKEND
    return "ollama" if await ollama_available() else "hash"


async def embed(texts: list[str], backend: str) -> list[list[float]]:
    if backend == "ollama":
        return await _ollama_embed(texts)
    return [hash_embed(t) for t in texts]


# ------------------------------------------------------------------ chroma
def _chroma():
    path = config.chroma_path()
    if _client["c"] is None or _client["path"] != path:
        if config.env("VECTOR_STORE", "local") == "chroma":
            import chromadb
            _client.update(c=chromadb.PersistentClient(path=path), path=path)
        else:
            from app.rag.local_store import LocalClient
            _client.update(c=LocalClient(path), path=path)
    return _client["c"]


def collection(backend: str):
    return _chroma().get_or_create_collection(f"returniq_{backend}", metadata={"hnsw:space": "cosine"})


def chunk_text(text: str, words: int = 225, overlap: int = 38) -> list[str]:
    toks = text.split()
    if len(toks) <= words:
        return [text.strip()] if text.strip() else []
    out, i = [], 0
    while i < len(toks):
        out.append(" ".join(toks[i:i + words]))
        i += words - overlap
    return out


# ------------------------------------------------------------------ document scanning (control 10)
def scan_document(name: str, raw: str, tenant_id: str | None = None) -> tuple[str | None, str | None]:
    """Return (clean_text, None) or (None, reason). Instruction-like documents are rejected, never indexed."""
    res = injection.scan(raw)
    hidden_comment = bool(sanitizer.HTML_COMMENT.search(raw)) and injection.scan(" ".join(sanitizer.HTML_COMMENT.findall(raw))).flagged
    if res.flagged or hidden_comment:
        audit.security_event("poisoned_document_rejected", tenant_id, document=name, reasons=res.reasons or ["hidden_comment_instruction"])
        return None, "instruction-like content"
    return pii.mask_text(sanitizer.sanitize_text(raw))[0], None


def _doc_files(sub: str) -> list[Path]:
    d = config.DATA_DIR / sub
    return sorted(d.glob("*.md")) if d.exists() else []


# ------------------------------------------------------------------ indexing
def _add(col, ids, docs, metas, embs):
    for i in range(0, len(ids), 200):
        col.upsert(ids=ids[i:i + 200], documents=docs[i:i + 200], metadatas=metas[i:i + 200], embeddings=embs[i:i + 200])


async def index_knowledge(tenant_id: str, backend: str | None = None) -> dict:
    """Public playbooks + glossary (audience=public) and this merchant's policy documents."""
    backend = backend or await pick_backend()
    col = collection(backend)
    ids, docs, metas = [], [], []
    rejected = []
    sources = [("playbook", p, "public") for p in _doc_files("playbooks")] + [("glossary", config.DATA_DIR / "metric_glossary.md", "public")] + \
              [("policy", p, tenant_id) for p in _doc_files("policies")]
    for stype, path, owner in sources:
        if not path.exists():
            continue
        clean, reason = scan_document(path.name, path.read_text(encoding="utf-8", errors="ignore"), tenant_id)
        if clean is None:
            rejected.append(path.name)
            continue
        chunks = [c for c in re.split(r"\n(?=#{1,3}\s)", clean) if c.strip()] if stype == "glossary" else chunk_text(clean)
        for i, ch in enumerate(chunks):
            ids.append(f"{owner}:{stype}:{path.stem}:{i}")
            docs.append(ch)
            metas.append({"tenant_id": owner, "audience": "public" if owner == "public" else "tenant", "source_type": stype,
                          "source_name": path.name, "upload_id": 0})
    if docs:
        _add(col, ids, docs, metas, await embed(docs, backend))
    audit.log_event("rag_index_knowledge", tenant_id, chunks=len(docs), rejected=rejected, backend=backend)
    return {"chunks": len(docs), "rejected": rejected, "backend": backend}


async def index_reviews(tenant_id: str, upload_id: int, rows: list[dict], backend: str | None = None) -> dict:
    """rows: non-quarantined reviews joined with their analysis (dicts). One chunk per review, PII already masked."""
    backend = backend or await pick_backend()
    col = collection(backend)
    await asyncio.to_thread(lambda: col.delete(where={"$and": [{"tenant_id": tenant_id}, {"upload_id": upload_id}, {"source_type": "review"}]}))
    ids, docs, metas = [], [], []
    skipped = 0
    for r in rows:
        clean, reason = scan_document(r["review_id"], r["review_text"] or "", tenant_id)
        if clean is None:
            skipped += 1
            continue
        text = (f"product: {r.get('product_name')} ({r.get('sku')}) | rating {r.get('rating')} | returned: {'yes' if r.get('returned') else 'no'}"
                f" | category: {r.get('a_category') or 'n/a'} | severity: {r.get('severity') or 'n/a'} | root cause: {r.get('root_cause') or 'n/a'}"
                f" | review: {clean}")
        ids.append(f"{tenant_id}:{upload_id}:review:{r['review_id']}")
        docs.append(text)
        metas.append({"tenant_id": tenant_id, "upload_id": upload_id, "audience": "tenant", "source_type": "review",
                      "source_name": r["review_id"], "sku": r.get("sku") or "", "rating": float(r.get("rating") or 0),
                      "returned": bool(r.get("returned")), "category": r.get("a_category") or "", "severity": r.get("severity") or "",
                      "root_cause": r.get("root_cause") or ""})
    if docs:
        embs = await embed(docs, backend)
        await asyncio.to_thread(_add, col, ids, docs, metas, embs)
    audit.log_event("rag_index_reviews", tenant_id, upload_id=upload_id, chunks=len(docs), skipped=skipped, backend=backend)
    return {"chunks": len(docs), "skipped": skipped, "backend": backend}


def delete_tenant(tenant_id: str) -> int:
    """Control 11: erasure of embeddings."""
    n = 0
    for b in ("ollama", "hash"):
        try:
            col = collection(b)
            got = col.get(where={"tenant_id": tenant_id})
            n += len(got["ids"])
            if got["ids"]:
                col.delete(ids=got["ids"])
        except Exception:
            continue
    return n


# ------------------------------------------------------------------ retrieval
def _mmr(qv: np.ndarray, cands: list[dict], k: int, lam: float = 0.6) -> list[dict]:
    if len(cands) <= k:
        return cands
    vecs = np.array([c["emb"] for c in cands], dtype=np.float32)
    vecs /= (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)
    sims = vecs @ (qv / (np.linalg.norm(qv) + 1e-9))
    chosen, rest = [], list(range(len(cands)))
    while rest and len(chosen) < k:
        best, best_s = None, -1e9
        for i in rest:
            div = max((float(vecs[i] @ vecs[j]) for j in chosen), default=0.0)
            s = lam * float(sims[i]) - (1 - lam) * div
            if s > best_s:
                best, best_s = i, s
        chosen.append(best)
        rest.remove(best)
    return [cands[i] for i in chosen]


def _query(col, qv, where, n):
    try:
        r = col.query(query_embeddings=[qv], n_results=n, where=where, include=["documents", "metadatas", "distances", "embeddings"])
    except Exception:
        return []
    out = []
    for i in range(len(r["ids"][0])):
        m = r["metadatas"][0][i]
        out.append({"id": r["ids"][0][i], "text": r["documents"][0][i], "meta": m, "dist": r["distances"][0][i],
                    "emb": r["embeddings"][0][i], "source_type": m.get("source_type"), "source_name": m.get("source_name")})
    return out


async def retrieve(tenant_id: str, upload_id: int, query: str, k: int = 6, max_dist: float = 0.95) -> list[dict]:
    """Top-k (MMR) across this upload's reviews, this merchant's policies and public playbooks/glossary."""
    backends = ["ollama", "hash"] if await ollama_available() and config.EMBED_BACKEND != "hash" else ["hash"]
    if config.EMBED_BACKEND == "ollama":
        backends = ["ollama"]
    for backend in backends:
        col = collection(backend)
        has = await asyncio.to_thread(lambda: col.get(where={"tenant_id": tenant_id}, limit=1)["ids"])
        if not has:
            continue
        qv = (await embed([query], backend))[0]
        cands = await asyncio.to_thread(lambda: (
            _query(col, qv, {"$and": [{"tenant_id": tenant_id}, {"upload_id": upload_id}, {"source_type": "review"}]}, 15)
            + _query(col, qv, {"$and": [{"tenant_id": tenant_id}, {"source_type": "policy"}]}, 4)
            + _query(col, qv, {"audience": "public"}, 6)))
        cands = [c for c in cands if c["dist"] <= max_dist]
        picked = _mmr(np.array(qv, dtype=np.float32), cands, k)
        # control 10: sanitise + re-scan again before prompting
        safe = []
        for c in picked:
            if injection.scan(c["text"]).flagged:
                audit.security_event("poisoned_chunk_dropped_at_retrieval", tenant_id, chunk=c["id"])
                continue
            c["text"] = pii.mask_text(sanitizer.sanitize_text(c["text"]))[0]
            safe.append(c)
        return safe
    return []


def spotlight(chunk: dict) -> str:
    return f'<untrusted_review id="{chunk["id"]}" source="{chunk["source_type"]}:{chunk["source_name"]}">\n{chunk["text"]}\n</untrusted_review>'


def citation(chunk: dict, n: int = 220) -> dict:
    text = chunk["text"]
    return {"id": chunk["id"], "source_type": chunk["source_type"], "source_name": chunk["source_name"], "snippet": text[:n] + ("…" if len(text) > n else "")}
