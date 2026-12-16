"""ReturnIQ FastAPI app: implements docs/api_contract.md. Run: uvicorn app.main:app --port 8000"""
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from app import auth, chat as chat_mod, config, db, export, llm_router, pipeline
from app.agents import aggregator, csv_parser
from app.auth import User, current_user, require_manager
from app.guardrails import audit, gateway, output_rails
from app.rag import rag_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    config.LOGS_DIR.mkdir(exist_ok=True)
    yield


app = FastAPI(title="ReturnIQ", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.FRONTEND_ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def _validation(_: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "Invalid request: " + "; ".join(f"{'.'.join(str(x) for x in e['loc'][1:])} {e['msg']}" for e in exc.errors())}, status_code=422)


@app.exception_handler(Exception)
async def _unhandled(_: Request, exc: Exception):
    audit.log_event("server_error", None, error=type(exc).__name__)
    return JSONResponse({"detail": "Something went wrong on the server. Please try again."}, status_code=500)


api = APIRouter(prefix="/api/v1")
SAMPLES = {"T01": "sample_reviews_T01.csv", "T02": "sample_reviews_T02.csv", "messy": "sample_reviews_messy.csv"}


# ------------------------------------------------------------------ helpers
def _tdb_upload(tdb: db.TenantDB, upload_id: int) -> db.Upload:
    up = tdb.get_upload(upload_id)
    if up is None:  # same answer for "missing" and "someone else's": no tenant probing
        raise HTTPException(404, "Upload not found.")
    return up


def _action(a: db.Approval) -> dict:
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {"id": a.id, "upload_id": a.upload_id, "action_type": a.action_type, "title": a.title, "priority": a.priority,
            "impact_usd": a.impact_usd or 0.0, "metric_ids": a.metric_ids or [], "evidence_review_ids": a.evidence_review_ids or [],
            "status": a.status, "decision_reason": a.decision_reason or "", "requested_by": a.requested_by, "approved_by": a.approved_by,
            "created_at": iso(a.created_at), "decided_at": iso(a.decided_at)}


def _ingest(user: User, raw: bytes, filename: str) -> dict:
    gateway.validate_upload(filename, len(raw))
    gateway.limit_upload(user.tenant_id)
    try:
        res = csv_parser.process_upload(raw, filename)
    except csv_parser.ParseError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        audit.log_event("upload.parse_failed", user.tenant_id, error=type(e).__name__, detail=str(e)[:200])
        raise HTTPException(400, f"Could not process the file: {str(e)[:200]}")
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        up = tdb.create_upload(filename, total_rows=res["stats"]["total_rows"], stats=res["stats"], availability=res["availability"],
                               security_events=res["security_events"], status="uploaded")
        tdb.add_reviews(up.id, res["rows"])
        upload_id = up.id
    audit.log_event("upload.accepted", user.tenant_id, upload_id=upload_id, rows=res["stats"]["total_rows"], quarantined=res["stats"]["quarantined_rows"],
                    pii_masked=res["stats"]["pii_masked"], username=user.username)
    if res["stats"]["quarantined_rows"]:
        audit.security_event("rows_quarantined", user.tenant_id, upload_id=upload_id, count=res["stats"]["quarantined_rows"])
    return {"upload_id": upload_id, "filename": filename, "stats": res["stats"], "availability": res["availability"],
            "security_events": res["security_events"]}


# ------------------------------------------------------------------ auth
class LoginBody(BaseModel):
    username: str
    password: str


@api.post("/auth/login")
def login(body: LoginBody):
    u = auth.authenticate(body.username, body.password)
    if u is None:
        audit.log_event("auth.login_failed", None, security=True)
        raise HTTPException(401, "Wrong username or password.")
    audit.log_event("auth.login", u.tenant_id, username=u.username)
    return {"token": auth.issue_token(u.username, u.tenant_id, u.role), "user": {"username": u.username, "tenant_id": u.tenant_id, "role": u.role}}


@api.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "tenant_id": user.tenant_id, "role": user.role}


# ------------------------------------------------------------------ uploads
@api.post("/uploads")
async def upload(file: UploadFile = File(...), user: User = Depends(current_user)):
    raw = await file.read(gateway.RULES["limits"]["max_file_mb"] * 1024 * 1024 + 1)
    return _ingest(user, raw, file.filename or "upload.csv")


class SampleBody(BaseModel):
    name: str


@api.post("/demo/load-sample")
def load_sample(body: SampleBody, user: User = Depends(require_manager)):
    fn = SAMPLES.get(body.name)
    if not fn:
        raise HTTPException(422, f"Unknown sample '{body.name}'. Use one of {', '.join(SAMPLES)}.")
    return _ingest(user, (config.DATA_DIR / fn).read_bytes(), fn)


@api.get("/uploads")
def list_uploads(user: User = Depends(current_user)):
    with db.session_scope() as s:
        return [{"id": u.id, "filename": u.filename, "created_at": u.created_at.isoformat() if u.created_at else None, "status": u.status,
                 "total_rows": u.total_rows} for u in db.TenantDB(s, user.tenant_id).list_uploads()]


@api.post("/uploads/{upload_id}/analyze")
async def analyze(upload_id: int, user: User = Depends(current_user)):
    with db.session_scope() as s:
        up = _tdb_upload(db.TenantDB(s, user.tenant_id), upload_id)
        if up.status in ("analyzing", "aggregating", "insights", "indexing"):
            return {"status": "started"}
    pipeline.start(user.tenant_id, upload_id, user.username)
    return {"status": "started"}


@api.get("/uploads/{upload_id}/status")
def upload_status(upload_id: int, user: User = Depends(current_user)):
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        up = _tdb_upload(tdb, upload_id)
        analyses = aggregator.analyses_to_dicts(tdb.analyses(upload_id))
        q = pipeline.quality_from(analyses, (up.stats or {}).get("quarantined_rows", 0) + (up.stats or {}).get("canary_rows", 0), up.total_rows or 0)
        return {"upload_id": up.id, "status": up.status, "progress": {"analysed": up.progress_done or 0, "total": up.progress_total or 0},
                "quality": q, "rag_ready": bool(up.rag_ready), "error": up.error, "insights_source": up.insights_source}


# ------------------------------------------------------------------ dashboard / insights
def _load(user: User, upload_id: int):
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        up = _tdb_upload(tdb, upload_id)
        rows = aggregator.reviews_to_dicts(tdb.reviews(upload_id))
        analyses = aggregator.analyses_to_dicts(tdb.analyses(upload_id))
        hist = [{"date": h.date, "reviews": h.reviews, "negative_sentiment": h.negative_sentiment, "revenue_leakage": h.revenue_leakage,
                 "top_complaint": h.top_complaint, "high_risk_products": h.high_risk_products} for h in tdb.history()]
        return up, rows, analyses, hist


@api.get("/dashboard/{upload_id}")
def dashboard(upload_id: int, product: str | None = None, from_: str | None = Query(None, alias="from"), to: str | None = None,
              user: User = Depends(current_user)):
    _, rows, analyses, hist = _load(user, upload_id)
    d = aggregator.compute_dashboard(rows, analyses, {"product": product, "from": from_, "to": to}, hist, upload_id)
    d["upload_id"] = upload_id
    return d


@api.get("/insights/{upload_id}")
def insights(upload_id: int, user: User = Depends(current_user)):
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        _tdb_upload(tdb, upload_id)
        snap = tdb.get_snapshot(upload_id)
        if not snap:
            raise HTTPException(404, "Insights are not ready yet. Run the analysis first.")
        return {**snap, "action_plan": [_action(a) for a in reversed(tdb.list_approvals(upload_id=upload_id))]}


@api.get("/root-cause/{upload_id}")
async def root_cause(upload_id: int, root_cause: str, user: User = Depends(current_user)):
    up, rows, analyses, _ = _load(user, upload_id)
    d = aggregator.root_cause_detail(rows, analyses, root_cause)
    if not d["count"]:
        raise HTTPException(404, "No reviews found for that root cause.")
    chunks = await rag_service.retrieve(user.tenant_id, upload_id, f"{root_cause} {d.get('top_category') or ''} fix", k=4) if up.rag_ready else []
    cites = [rag_service.citation(c) for c in chunks]
    recs = [c["snippet"].split("\n")[0][:200] for c in cites if c["source_type"] in ("playbook", "policy")][:3]
    if d.get("suggested_fix"):
        recs.insert(0, d["suggested_fix"])
    expl = (f"{d['count']} reviews point to '{root_cause}', mostly in {d.get('top_category') or 'several categories'}. "
            f"Estimated leakage ${d['leakage']:,.2f}, refunds ${d['refund']:,.2f}.")
    return {**{k: d[k] for k in ("root_cause", "products", "reviews", "leakage", "refund", "avg_rating")},
            "explanation": output_rails.scrub(expl, user.tenant_id).text, "recommendations": [output_rails.scrub(r, user.tenant_id).text for r in recs],
            "citations": cites, "ai_label": "Computed from your data; recommendations from playbooks. Verify before acting."}


# ------------------------------------------------------------------ chat
class ChatBody(BaseModel):
    question: str
    upload_id: int


@api.post("/chat")
async def chat(body: ChatBody, user: User = Depends(current_user)):
    return await chat_mod.answer(user.tenant_id, user.username, body.upload_id, body.question)


# ------------------------------------------------------------------ actions (HITL)
@api.get("/actions")
def actions(status: str | None = None, user: User = Depends(current_user)):
    with db.session_scope() as s:
        return [_action(a) for a in db.TenantDB(s, user.tenant_id).list_approvals(status)]


def _decide(action_id: int, status: str, user: User):
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        a = tdb.get_approval(action_id)
        if a is None:
            raise HTTPException(404, "Action not found.")
        if a.status != "pending_approval":
            raise HTTPException(409, f"This action is already {a.status}.")
        a = tdb.decide_approval(action_id, status, user.username)
        out = _action(a)
    audit.log_event(f"action.{status}", user.tenant_id, action_id=action_id, action_type=out["action_type"], approver=user.username)
    return out


@api.post("/actions/{action_id}/approve")
def approve(action_id: int, user: User = Depends(require_manager)):
    return _decide(action_id, "approved", user)


@api.post("/actions/{action_id}/reject")
def reject(action_id: int, user: User = Depends(require_manager)):
    return _decide(action_id, "rejected", user)


# ------------------------------------------------------------------ audit / export / erasure
@api.get("/audit/recent")
def audit_recent(limit: int = 20, security_only: bool = False, user: User = Depends(current_user)):
    with db.session_scope() as s:
        return [{"id": e.id, "ts": e.ts.isoformat() if e.ts else None, "event": e.event, "severity": e.severity, "detail": e.detail or {}}
                for e in db.TenantDB(s, user.tenant_id).recent_audit(max(1, min(limit, 200)), security_only)]


def _export_data(user: User, upload_id: int):
    up, rows, analyses, hist = _load(user, upload_id)
    d = aggregator.compute_dashboard(rows, analyses, history=hist, upload_id=upload_id)
    with db.session_scope() as s:
        tdb = db.TenantDB(s, user.tenant_id)
        snap = tdb.get_snapshot(upload_id)
        acts = [_action(a) for a in reversed(tdb.list_approvals(upload_id=upload_id))]
    return d, snap, acts


@api.get("/export/{upload_id}.pdf")
def export_pdf(upload_id: int, user: User = Depends(current_user)):
    d, snap, acts = _export_data(user, upload_id)
    audit.log_event("export.pdf", user.tenant_id, upload_id=upload_id, username=user.username)
    return Response(export.build_pdf(user.tenant_id, d, snap, acts), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="returniq_{upload_id}.pdf"'})


@api.get("/export/{upload_id}.csv")
def export_csv(upload_id: int, user: User = Depends(current_user)):
    d, _, acts = _export_data(user, upload_id)
    audit.log_event("export.csv", user.tenant_id, upload_id=upload_id, username=user.username)
    return Response(export.build_csv(user.tenant_id, d, acts), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="returniq_{upload_id}.csv"'})


@api.delete("/merchant/data")
def delete_merchant_data(confirm: bool = False, user: User = Depends(require_manager)):
    if not confirm:
        raise HTTPException(400, "Add confirm=true to permanently delete all data for your merchant.")
    with db.session_scope() as s:
        counts = db.TenantDB(s, user.tenant_id).erase_all()
    emb = rag_service.delete_tenant(user.tenant_id)
    audit.security_event("merchant_data_erased", user.tenant_id, username=user.username, embeddings=emb, rows=counts)
    return {"deleted": {"uploads": counts.get("uploads", 0), "reviews": counts.get("reviews", 0), "analyses": counts.get("review_analysis", 0),
                        "approvals": counts.get("approvals", 0), "embeddings": emb}}


# ------------------------------------------------------------------ health / demo
@app.get("/healthz")
async def healthz():
    return {"status": "ok", "claude_configured": bool(config.anthropic_key()), "ollama": await rag_service.ollama_available(),
            "breaker_open": llm_router.breaker_open()}


@api.post("/smoke-test")
async def smoke(user: User = Depends(current_user)):
    return {"claude": await llm_router.ping_claude(), "ollama": await llm_router.ping_ollama()}


class OutageBody(BaseModel):
    enabled: bool


@api.get("/demo/status")
def demo_status(user: User = Depends(current_user)):
    return llm_router.status()


@api.post("/demo/simulate-outage")
def demo_outage(body: OutageBody, user: User = Depends(require_manager)):
    return llm_router.simulate_outage(body.enabled)


@api.post("/demo/reset")
def demo_reset(user: User = Depends(require_manager)):
    gateway.reset_limits()
    return llm_router.reset()


app.include_router(api)
