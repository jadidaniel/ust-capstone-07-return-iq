"""Shared fixtures: temp DB/Chroma/audit log, hash embeddings, and a deterministic fake Claude (no network, no key)."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("EMBED_BACKEND", "hash")

KEYWORDS = [  # (keyword, category, severity, root_cause)
    ("size", "sizing", "high", "runs small sizing inconsistent"), ("small", "sizing", "high", "runs small sizing inconsistent"),
    ("tight", "sizing", "high", "runs small sizing inconsistent"), ("battery", "battery_issues", "high", "battery drains fast"),
    ("charge", "battery_issues", "high", "battery drains fast"), ("stitch", "manufacturing_defect", "high", "weak stitching"),
    ("broke", "manufacturing_defect", "high", "poor build quality"), ("defect", "manufacturing_defect", "high", "poor build quality"),
    ("late", "late_delivery", "medium", "slow courier"), ("deliver", "late_delivery", "medium", "slow courier"),
    ("pack", "packaging", "medium", "weak packaging"), ("color", "color_mismatch", "low", "photos differ from product"),
    ("expect", "expectation_gap", "medium", "listing overpromises")]


def fake_claude_factory():
    async def _claude(task, system, user, max_tokens):
        if "You classify customer reviews" in system:
            out = []
            for m in re.finditer(r'<untrusted_review id="(.*?)">\n(.*?)</untrusted_review>', user, re.S):
                rid, body = m.group(1), m.group(2).lower()
                rating = re.search(r"rating: ([\d.]+)", body)
                rating = float(rating.group(1)) if rating else 3
                cat, sev, rc = "other", "low", "none"
                for kw, c, s, r in KEYWORDS:
                    if kw in body:
                        cat, sev, rc = c, s, r
                        break
                neg = rating <= 2.5 or cat != "other"
                out.append({"review_id": rid, "sentiment": "negative" if neg else ("positive" if rating >= 4 else "neutral"),
                            "category": cat, "issue": "none" if cat == "other" else cat.replace("_", " "), "severity": sev if neg else "low",
                            "root_cause": rc, "confidence": 0.9, "suggested_fix": "review listing details" if neg else None})
            text = json.dumps(out)
        elif "executive briefings" in system:
            m = json.loads(re.search(r"<computed_metrics>(.*?)</computed_metrics>", user, re.S).group(1))
            sku = next((k.split(":")[1] for k in m if k.startswith("sku:")), None)
            ids = [f"sku:{sku}:return_rate_pct"] if sku else ["return_rate_pct"]
            text = json.dumps({"executive_summary": f"Return rate is {m['return_rate_pct']}% and refund impact is {m['refund_impact']}.",
                               "key_insights": [{"text": f"Return rate is {m['return_rate_pct']}%.", "metric_ids": ["return_rate_pct"]}] * 5,
                               "action_plan": [{"action": f"Pause the listing for {sku}", "priority": "High", "metric_ids": ids, "evidence_review_ids": []},
                                               {"action": "Generate the weekly returns report", "priority": "Low", "metric_ids": ["return_rate_pct"], "evidence_review_ids": []}]})
        else:  # chat
            m = json.loads(re.search(r"<computed_metrics>(.*?)</computed_metrics>", user, re.S).group(1))
            text = json.dumps({"answer": f"The overall return rate is {m['return_rate_pct']}%.", "citations": ["return_rate_pct"], "confidence": 0.9})
        return {"text": text, "input_tokens": 100, "output_tokens": 100}
    return _claude


@pytest.fixture
def env(tmp_path, monkeypatch):
    from app import config, db, llm_router
    from app.guardrails import audit, gateway
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "chroma"))
    monkeypatch.setenv("EMBED_BACKEND", "hash")
    monkeypatch.setattr(config, "EMBED_BACKEND", "hash")
    monkeypatch.setattr(audit, "AUDIT_FILE", tmp_path / "audit.jsonl")
    db.configure(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    gateway.reset_limits()
    llm_router.reset()
    yield tmp_path
    gateway.reset_limits()


@pytest.fixture
def fake_llm(env, monkeypatch):
    from app import config, llm_router
    monkeypatch.setattr(config, "anthropic_key", lambda: "test-key")
    monkeypatch.setattr(llm_router, "_claude", fake_claude_factory())
    return llm_router


@pytest.fixture
def client(fake_llm):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def login(client, username="manager.t01"):
    tok = client.post("/api/v1/auth/login", json={"username": username, "password": "demo1234"}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture
def analysed(client):
    """T01 loaded and fully analysed via the API (fake Claude)."""
    import time
    h = login(client)
    r = client.post("/api/v1/demo/load-sample", json={"name": "T01"}, headers=h)
    assert r.status_code == 200, f"load-sample failed ({r.status_code}): {r.text[:200]}"
    uid = r.json()["upload_id"]
    assert client.post(f"/api/v1/uploads/{uid}/analyze", headers=h).status_code == 200
    for _ in range(120):
        st = client.get(f"/api/v1/uploads/{uid}/status", headers=h).json()
        if st["status"] in ("done", "failed"):
            break
        time.sleep(0.5)
    assert st["status"] == "done", st
    return client, h, uid
