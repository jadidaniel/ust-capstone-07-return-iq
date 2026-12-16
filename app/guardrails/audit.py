"""Control 24: JSON audit trail. One line per event in logs/audit.jsonl (+ audit_events table).
Never writes raw review text, prompts, questions or answers."""
import json
import threading
import uuid
from datetime import datetime, timezone

from app.config import AUDIT_FILE
from app.guardrails.pii import mask_text

_lock = threading.Lock()
FORBIDDEN_KEYS = {"text", "prompt", "review_text", "review", "raw", "content", "question", "answer", "system", "user_text"}


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def _clean(v, depth=0):
    if isinstance(v, str):
        return mask_text(v)[0][:300]
    if isinstance(v, dict) and depth < 3:
        return {k: _clean(x, depth + 1) for k, x in v.items() if k not in FORBIDDEN_KEYS}
    if isinstance(v, (list, tuple)) and depth < 3:
        return [_clean(x, depth + 1) for x in list(v)[:50]]
    if isinstance(v, (int, float, bool)) or v is None:
        return v
    return str(v)[:100]


def log_event(event: str, tenant_id: str | None = None, security: bool = False, request_id: str | None = None, **detail) -> dict:
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "tenant_id": tenant_id,
        "event": event,
        "severity": "security" if security or event.startswith("security.") else "info",
        "request_id": request_id or new_request_id(),
        "detail": _clean({k: v for k, v in detail.items() if k not in FORBIDDEN_KEYS}),
    }
    line = json.dumps(rec, ensure_ascii=False)
    with _lock:
        AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(AUDIT_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    try:  # table copy powers GET /audit/recent (tenant-filtered)
        from app import db
        db.record_audit(rec)
    except Exception:
        pass
    return rec


def security_event(event: str, tenant_id: str | None = None, **detail) -> dict:
    return log_event(f"security.{event}", tenant_id, security=True, **detail)
