"""Layer 1 gateway: upload validation (control 8 limits), sliding-window rate limits and token budgets (control 2)."""
import threading
import time
from collections import defaultdict, deque
from datetime import date

from fastapi import HTTPException

from app.config import RULES

_lock = threading.Lock()
_hits: dict[tuple, deque] = defaultdict(deque)


class RateLimiter:
    def __init__(self, limit: int, window_s: int):
        self.limit, self.window_s = limit, window_s

    def check(self, tenant_id: str, bucket: str) -> None:
        now = time.time()
        key = (tenant_id, bucket)
        with _lock:
            q = _hits[key]
            while q and now - q[0] > self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                raise HTTPException(429, f"Rate limit exceeded: {self.limit} {bucket} per {self.window_s // 60 or 1} min. Try again later.")
            q.append(now)


def reset_limits():
    with _lock:
        _hits.clear()


def limit_upload(tenant_id: str):
    RateLimiter(RULES["rate_limits"]["uploads_per_hour"], 3600).check(tenant_id, "uploads")


def limit_chat(tenant_id: str):
    RateLimiter(RULES["rate_limits"]["chat_per_minute"], 60).check(tenant_id, "chat requests")


def validate_upload(filename: str, size: int, content_type: str | None = None) -> None:
    """Control 8: 10 MB, CSV/XLSX only. (Row limit is applied by the parser.)"""
    name = (filename or "").lower()
    if not any(name.endswith(e) for e in RULES["allowed_extensions"]):
        raise HTTPException(400, "Only .csv and .xlsx files are accepted.")
    max_bytes = RULES["limits"]["max_file_mb"] * 1024 * 1024
    if size > max_bytes:
        raise HTTPException(413, f"File too large: limit is {RULES['limits']['max_file_mb']} MB.")
    if size == 0:
        raise HTTPException(400, "The file is empty.")
    if content_type and content_type.split(";")[0].strip().lower() in {"text/html", "application/x-msdownload", "application/zip-compressed"}:
        raise HTTPException(400, "Unsupported content type.")


class BudgetExceeded(Exception):
    pass


def daily_budget() -> int:
    return int(RULES["budget"]["daily_tokens_per_tenant"])


def check_budget(tenant_id: str, used_today: int) -> None:
    if used_today >= daily_budget():
        from app.guardrails.audit import security_event
        security_event("budget_exceeded", tenant_id, used=used_today)
        raise BudgetExceeded("Daily AI token budget reached for this merchant. Analysis paused until tomorrow.")


def today() -> str:
    return date.today().isoformat()
