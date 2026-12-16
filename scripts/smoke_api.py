"""Quick API smoke test with FastAPI TestClient (no LLM needed up to the dashboard)."""
import os, tempfile
d = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{d}/t.db"; os.environ["CHROMA_DIR"] = d + "/chroma"; os.environ["EMBED_BACKEND"] = "hash"
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
tok = c.post("/api/v1/auth/login", json={"username": "manager.t01", "password": "demo1234"}).json()["token"]
H = {"Authorization": f"Bearer {tok}"}
print(c.get("/api/v1/auth/me", headers=H).json())
r = c.post("/api/v1/demo/load-sample", json={"name": "T01"}, headers=H); print(r.status_code, r.json()["stats"])
uid = r.json()["upload_id"]
dd = c.get(f"/api/v1/dashboard/{uid}", headers=H).json(); print(dd["kpis"])
print(c.get("/api/v1/uploads", headers=H).json())
print(c.get("/api/v1/audit/recent?limit=3", headers=H).json())
t2 = c.post("/api/v1/auth/login", json={"username": "analyst.t02", "password": "demo1234"}).json()["token"]
print("cross-tenant:", c.get(f"/api/v1/dashboard/{uid}", headers={"Authorization": f"Bearer {t2}"}).status_code)
print("noauth:", c.get("/api/v1/uploads").status_code)
