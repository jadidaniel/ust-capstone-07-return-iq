"""Claude primary -> Ollama fallback with circuit breaker (doc Section 2.4)."""
import asyncio

import httpx
import pytest

from app import llm_router as L


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def ok(text="{}"):
    async def f(*a, **k):
        return {"text": text, "input_tokens": 1, "output_tokens": 1}
    return f


@pytest.mark.parametrize("exc", [httpx.HTTPStatusError("429", request=None, response=None), RuntimeError("500 server error"), asyncio.TimeoutError(), httpx.ConnectError("down")])
def test_claude_errors_fall_back_to_ollama(fake_llm, monkeypatch, exc):
    async def boom(*a, **k):
        raise exc
    monkeypatch.setattr(L, "_claude", boom)
    monkeypatch.setattr(L, "_ollama", ok())
    r = run(L.call_llm("chat", "s", "u", 10))
    assert r["provider"] == "ollama_fallback" and r["fallback_reason"]


def test_breaker_closes_after_cooldown(fake_llm, monkeypatch):
    async def boom(*a, **k):
        raise RuntimeError("503")
    monkeypatch.setattr(L, "_claude", boom)
    monkeypatch.setattr(L, "_ollama", ok())
    for _ in range(3):
        run(L.call_llm("chat", "s", "u", 10))
    assert L.breaker_open()
    L._opened_at -= 61  # cooldown (60 s) elapsed
    assert not L.breaker_open()
    monkeypatch.setattr(L, "_claude", ok('{"a":1}'))
    assert run(L.call_llm("chat", "s", "u", 10))["provider"] == "claude"


def test_simulated_outage_uses_ollama_then_reset(fake_llm, monkeypatch):
    monkeypatch.setattr(L, "_claude", ok())
    monkeypatch.setattr(L, "_ollama", ok())
    L.simulate_outage(True)
    assert L.status()["outage"] and run(L.call_llm("chat", "s", "u", 10))["fallback_reason"] == "simulated_outage"
    assert L.status()["fallback_share"] > 0
    L.reset()
    assert not L.status()["outage"] and run(L.call_llm("chat", "s", "u", 10))["provider"] == "claude"


def test_no_api_key_uses_ollama(env, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "anthropic_key", lambda: "")
    monkeypatch.setattr(L, "_ollama", ok())
    assert run(L.call_llm("chat", "s", "u", 10))["fallback_reason"] == "no_api_key"


def test_both_down_raises_clear_error(fake_llm, monkeypatch):
    async def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(L, "_claude", boom)
    monkeypatch.setattr(L, "_ollama", boom)
    with pytest.raises(L.LLMUnavailable):
        run(L.call_llm("chat", "s", "u", 10))


def test_token_budget_enforced(fake_llm, monkeypatch):
    from app import db
    from app.guardrails import gateway
    monkeypatch.setattr(gateway, "daily_budget", lambda: 50)
    monkeypatch.setattr(L, "_claude", ok())
    with db.session_scope() as s:
        db.TenantDB(s, "T-01").add_tokens(gateway.today(), 60)
    with pytest.raises(gateway.BudgetExceeded):
        run(L.call_llm("chat", "s", "u", 10, tenant_id="T-01"))
