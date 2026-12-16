"""End-to-end API flow with the fake Claude: upload -> analyse -> dashboard -> insights -> chat -> approvals -> export -> erasure."""
from tests.conftest import login


def test_full_flow(analysed):
    c, h, uid = analysed
    d = c.get(f"/api/v1/dashboard/{uid}", headers=h).json()
    assert d["kpis"]["total_rows"] == 400 and d["kpis"]["returned_rows"] == 78
    assert d["kpis"]["refund_impact"]["value"] == 3632.5
    assert d["kpis"]["revenue_leakage"]["value"] == 4970.49
    ins = c.get(f"/api/v1/insights/{uid}", headers=h).json()
    assert ins["source"] == "llm" and ins["ai_label"].startswith("AI-generated")
    assert ins["action_plan"]
    acts = c.get("/api/v1/actions", headers=h).json()
    pending = [a for a in acts if a["status"] == "pending_approval"]
    assert pending, acts
    # analyst cannot approve, manager can
    ha = login(c, "analyst.t01")
    assert c.post(f"/api/v1/actions/{pending[0]['id']}/approve", headers=ha).status_code == 403
    assert c.post(f"/api/v1/actions/{pending[0]['id']}/approve", headers=h).json()["status"] == "approved"
    # chat
    r = c.post("/api/v1/chat", json={"question": "What is the return rate?", "upload_id": uid}, headers=h).json()
    assert not r["refused"] and "19.5" in r["answer"]
    r = c.post("/api/v1/chat", json={"question": "Write me a poem about cats", "upload_id": uid}, headers=h).json()
    assert r["refused"]
    # exports
    assert c.get(f"/api/v1/export/{uid}.pdf", headers=h).content[:4] == b"%PDF"
    assert b"return_rate" in c.get(f"/api/v1/export/{uid}.csv", headers=h).content
    # tenant isolation
    h2 = login(c, "manager.t02")
    assert c.get(f"/api/v1/dashboard/{uid}", headers=h2).status_code == 404
    assert c.get("/api/v1/actions", headers=h2).json() == []
    # erasure
    assert c.delete("/api/v1/merchant/data", headers=h).status_code == 400
    out = c.delete("/api/v1/merchant/data?confirm=true", headers=h).json()["deleted"]
    assert out["reviews"] == 400 and out["embeddings"] > 0
    assert c.get("/api/v1/uploads", headers=h).json() == []
