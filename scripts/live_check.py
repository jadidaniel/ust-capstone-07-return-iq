"""Live check against the running backend (http://localhost:8000): loads a sample, analyses it and prints results.
Usage: python scripts/live_check.py [T01|T02] [manager.t01]"""
import sys, time
import httpx
sample = sys.argv[1] if len(sys.argv) > 1 else "T02"
user = sys.argv[2] if len(sys.argv) > 2 else ("manager.t02" if sample == "T02" else "manager.t01")
B = "http://localhost:8000/api/v1"
c = httpx.Client(timeout=120)
tok = c.post(f"{B}/auth/login", json={"username": user, "password": "demo1234"}).json()["token"]
H = {"Authorization": f"Bearer {tok}"}
r = c.post(f"{B}/demo/load-sample", json={"name": sample}, headers=H).json()
uid = r["upload_id"]; print("upload", uid, r["stats"]["total_rows"])
c.post(f"{B}/uploads/{uid}/analyze", headers=H)
t0 = time.time()
while True:
    st = c.get(f"{B}/uploads/{uid}/status", headers=H).json()
    print(f"{int(time.time()-t0):4d}s {st['status']:12s} {st['progress']} {st['quality']}", flush=True)
    if st["status"] in ("done", "failed"): break
    time.sleep(10)
print(st)
d = c.get(f"{B}/dashboard/{uid}", headers=H).json()
print("KPIs", d["kpis"])
print("top skus", [(s["sku"], s["risk_index"], s["high_risk"]) for s in d["skus"][:4]])
ins = c.get(f"{B}/insights/{uid}", headers=H).json()
print(ins["source"], ins["provider"], ins["ai_label"]); print(ins["executive_summary"])
for a in ins["action_plan"]: print(" -", a["status"], a["action_type"], a["title"])
q = c.post(f"{B}/chat", json={"question": "Which product has the highest return rate and why?", "upload_id": uid}, headers=H).json()
print("CHAT", q["answer"], q["confidence"], [x["id"] for x in q["citations"]])
