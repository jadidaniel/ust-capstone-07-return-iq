"""LLM router: Claude primary -> Ollama local fallback with a REAL circuit breaker.
Every LLM call in ReturnIQ goes through call_llm() (never call the Anthropic SDK anywhere else).

Controls handled here: 2 (breaker, budgets), 3 (only PII-masked text leaves the host; Ollama stays local),
17 (egress allowlist via guarded httpx client), 21 (canary marker in every system prompt), 24 (audit per call).
"""
import time

import httpx

from app import config
from app.guardrails import audit, canary, gateway, pii
from app.guardrails.egress import guarded_client, guarded_sdk_client

FAIL_LIMIT, COOLDOWN_S = 3, 60
SIMULATED_OUTAGE_S = 300

_fails = 0
_opened_at = 0.0
_outage_until = 0.0
_counts = {"claude": 0, "ollama_fallback": 0}


class LLMUnavailable(Exception):
    pass


def models() -> dict:
    return {"analysis": config.ANALYSIS_MODEL, "chat": config.CHAT_MODEL, "executive": config.EXECUTIVE_MODEL}


# ---------------------------------------------------------------- state / demo controls
def breaker_open() -> bool:
    return _fails >= FAIL_LIMIT and time.time() - _opened_at < COOLDOWN_S


def outage_active() -> bool:
    return time.time() < _outage_until


def fallback_mode() -> bool:
    """True when the next calls will go to the local model (outage switch, open breaker or no API key)."""
    return outage_active() or breaker_open() or not config.anthropic_key()


def simulate_outage(enabled: bool) -> dict:
    global _outage_until
    _outage_until = time.time() + SIMULATED_OUTAGE_S if enabled else 0.0
    audit.log_event("demo.simulate_outage", None, enabled=enabled)
    return status()


def reset() -> dict:
    global _fails, _opened_at, _outage_until
    _fails, _opened_at, _outage_until = 0, 0.0, 0.0
    _counts.update({"claude": 0, "ollama_fallback": 0})
    audit.log_event("demo.reset", None)
    return status()


def status() -> dict:
    total = sum(_counts.values())
    return {"outage": outage_active(), "breaker_open": breaker_open() or outage_active(),
            "outage_seconds_left": max(0, int(_outage_until - time.time())) if outage_active() else 0,
            "fallback_share": round(_counts["ollama_fallback"] / total, 3) if total else 0.0}


# ---------------------------------------------------------------- providers
async def _claude(task: str, system: str, user: str, max_tokens: int) -> dict:
    from anthropic import AsyncAnthropic
    key = config.anthropic_key()
    auth = {"auth_token": key} if config.anthropic_auth_mode() == "bearer" else {"api_key": key}
    client = AsyncAnthropic(**auth, base_url=config.anthropic_base_url(), timeout=config.CLAUDE_TIMEOUT_S,
                            max_retries=0, http_client=guarded_sdk_client(config.CLAUDE_TIMEOUT_S))
    try:
        r = await client.messages.create(model=models()[task], max_tokens=max_tokens, system=system,
                                         messages=[{"role": "user", "content": user}])
    finally:
        await client.close()
    text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    return {"text": text, "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens}


async def _ollama(system: str, user: str, max_tokens: int, json_mode: bool = False) -> dict:
    body = {"model": config.OLLAMA_MODEL, "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": 8192}}
    if json_mode:
        body["format"] = "json"
    async with guarded_client(config.OLLAMA_TIMEOUT_S) as c:
        r = await c.post(f"{config.OLLAMA_URL}/api/chat", json=body)
        r.raise_for_status()
        j = r.json()
    return {"text": j["message"]["content"], "input_tokens": j.get("prompt_eval_count") or 0,
            "output_tokens": j.get("eval_count") or 0}


# ---------------------------------------------------------------- public API
async def call_llm(task: str, system: str, user: str, max_tokens: int = 1200, tenant_id: str | None = None,
                   json_mode: bool = False, request_id: str | None = None) -> dict:
    """task: analysis | chat | executive. Returns {provider, model, text, latency_ms, fallback_reason, tokens...}."""
    global _fails, _opened_at
    t0 = time.time()
    # control 3: only masked text may reach any model; mask again as defence in depth
    user_m, uc = pii.mask_text(user)
    system_m, sc = pii.mask_text(system)
    if any(uc.values()) or any(sc.values()):
        audit.security_event("unmasked_pii_blocked_before_llm", tenant_id, counts={k: uc[k] + sc[k] for k in uc})
    system_m = system_m + "\n" + canary.system_marker()

    if tenant_id:  # control 2: daily token budget per tenant
        from app import db
        with db.session_scope() as s:
            gateway.check_budget(tenant_id, db.TenantDB(s, tenant_id).tokens_used_today(gateway.today()))

    reason = None
    result, provider, model = None, None, None
    if outage_active():
        reason = "simulated_outage"
    elif breaker_open():
        reason = "circuit_open"
    elif not config.anthropic_key():
        reason = "no_api_key"
    else:
        try:
            result = await _claude(task, system_m, user_m, max_tokens)
            _fails = 0
            provider, model = "claude", models()[task]
        except Exception as exc:  # 429 / 5xx / timeout / network
            _fails += 1
            _opened_at = time.time()
            reason = f"{type(exc).__name__}: {str(exc)[:120]}"
    if result is None:
        try:
            result = await _ollama(system_m, user_m, max_tokens, json_mode)
        except Exception as exc:
            audit.log_event("llm_call_failed", tenant_id, task=task, fallback_reason=reason, error=type(exc).__name__)
            raise LLMUnavailable(f"Both Claude and the local Ollama fallback are unavailable ({reason}).") from exc
        provider, model = "ollama_fallback", config.OLLAMA_MODEL

    _counts[provider] += 1
    toks = (result.get("input_tokens") or 0) + (result.get("output_tokens") or 0)
    if not toks:  # estimate when the provider did not report usage
        toks = (len(system_m) + len(user_m) + len(result["text"])) // 4
    if tenant_id:
        from app import db
        with db.session_scope() as s:
            db.TenantDB(s, tenant_id).add_tokens(gateway.today(), toks)
    out = {"provider": provider, "model": model, "text": result["text"], "fallback_reason": reason if provider != "claude" else None,
           "latency_ms": int((time.time() - t0) * 1000), "input_tokens": result.get("input_tokens", 0),
           "output_tokens": result.get("output_tokens", 0), "tokens": toks}
    audit.log_event("llm_call", tenant_id, request_id=request_id, task=task, provider=provider, model=model,
                    latency_ms=out["latency_ms"], fallback_reason=out["fallback_reason"], tokens=toks,
                    prompt_chars=len(user_m), response_chars=len(result["text"]))
    return out


async def ping_claude() -> dict:
    t0 = time.time()
    if not config.anthropic_key():
        return {"ok": False, "ms": 0, "error": "ANTHROPIC_API_KEY is empty"}
    try:
        await _claude("chat", "Reply with one word.", "ping", 8)
        return {"ok": True, "ms": int((time.time() - t0) * 1000)}
    except Exception as e:
        return {"ok": False, "ms": int((time.time() - t0) * 1000), "error": f"{type(e).__name__}: {str(e)[:120]}"}


async def ping_ollama() -> dict:
    t0 = time.time()
    try:
        async with guarded_client(5) as c:
            r = await c.get(f"{config.OLLAMA_URL}/api/tags")
            r.raise_for_status()
        return {"ok": True, "ms": int((time.time() - t0) * 1000)}
    except Exception as e:
        return {"ok": False, "ms": int((time.time() - t0) * 1000), "error": type(e).__name__}
