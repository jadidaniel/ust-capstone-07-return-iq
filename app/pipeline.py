"""Background analysis pipeline: analyze -> aggregate -> insights -> index (RAG) -> done."""
import asyncio
import traceback
from datetime import date

from app import db
from app.agents import ai_analyzer, aggregator, insights_engine
from app.guardrails import audit
from app.rag import rag_service

_tasks: set = set()


def quality_from(analyses: list[dict], quarantined: int, total: int) -> dict:
    ok = [a for a in analyses if a["analysis_status"] in ("success", "fallback")]
    return {"success": sum(1 for a in analyses if a["analysis_status"] == "success"),
            "fallback": sum(1 for a in analyses if a["analysis_status"] == "fallback"),
            "failed": sum(1 for a in analyses if a["analysis_status"] == "failed"),
            "quarantined": quarantined, "total": total,
            "ollama_share": round(sum(1 for a in ok if a.get("provider") == "ollama_fallback") / len(ok), 3) if ok else 0.0}


def _set(tenant_id: str, upload_id: int, **fields):
    with db.session_scope() as s:
        db.TenantDB(s, tenant_id).update_upload(upload_id, **fields)


def start(tenant_id: str, upload_id: int, username: str) -> None:
    t = asyncio.create_task(run(tenant_id, upload_id, username))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


async def run(tenant_id: str, upload_id: int, username: str) -> None:
    try:
        with db.session_scope() as s:
            tdb = db.TenantDB(s, tenant_id)
            rows = aggregator.reviews_to_dicts(tdb.reviews(upload_id))
        to_analyse = [r for r in rows if not r["quarantined"]]
        _set(tenant_id, upload_id, status="analyzing", progress_done=0, progress_total=len(to_analyse), error=None, rag_ready=False)
        audit.log_event("pipeline.start", tenant_id, upload_id=upload_id, reviews=len(to_analyse))

        def progress(done, total):
            _set(tenant_id, upload_id, progress_done=done)

        analyses, _meta = await ai_analyzer.analyze_reviews(to_analyse, tenant_id, on_progress=progress)
        with db.session_scope() as s:
            db.TenantDB(s, tenant_id).save_analyses(upload_id, analyses)

        _set(tenant_id, upload_id, status="aggregating")
        with db.session_scope() as s:
            hist = [{"date": h.date, "reviews": h.reviews, "negative_sentiment": h.negative_sentiment, "revenue_leakage": h.revenue_leakage,
                     "top_complaint": h.top_complaint, "high_risk_products": h.high_risk_products}
                    for h in db.TenantDB(s, tenant_id).history() if h.upload_id != upload_id]
        dash = aggregator.compute_dashboard(rows, analyses, history=hist, upload_id=upload_id)

        _set(tenant_id, upload_id, status="insights")
        ins = await insights_engine.build_insights(tenant_id, upload_id, dash, rows, analyses, username)
        with db.session_scope() as s:
            tdb = db.TenantDB(s, tenant_id)
            insights_engine.register_actions(tdb, upload_id, ins["plan"], username, tenant_id)
            tdb.save_snapshot(upload_id, {k: v for k, v in ins.items() if k != "plan"})
            k = dash["kpis"]
            tdb.add_history(upload_id, date=date.today().isoformat(), reviews=k["reviews_analysed"], negative_sentiment=k["negative_pct"],
                            revenue_leakage=k["revenue_leakage"]["value"] or 0.0, top_complaint=k["top_complaint"] or "n/a",
                            high_risk_products=dash["metrics"].get("high_risk_products", 0))
        _set(tenant_id, upload_id, insights_source=ins["source"])

        _set(tenant_id, upload_id, status="indexing")
        try:
            an = {a["review_id"]: a for a in analyses}
            idx_rows = []
            for r in to_analyse:
                a = an.get(r["review_id"], {})
                idx_rows.append({**r, "a_category": a.get("category"), "severity": a.get("severity"), "root_cause": a.get("root_cause")})
            await rag_service.index_knowledge(tenant_id)
            await rag_service.index_reviews(tenant_id, upload_id, idx_rows)
            _set(tenant_id, upload_id, rag_ready=True)
        except Exception as e:  # RAG failure must not fail the dashboard
            audit.log_event("pipeline.rag_failed", tenant_id, upload_id=upload_id, error=type(e).__name__)
        _set(tenant_id, upload_id, status="done")
        audit.log_event("pipeline.done", tenant_id, upload_id=upload_id)
    except Exception as e:
        traceback.print_exc()
        _set(tenant_id, upload_id, status="failed", error=f"{type(e).__name__}: {str(e)[:200]}")
        audit.log_event("pipeline.failed", tenant_id, upload_id=upload_id, error=type(e).__name__)
