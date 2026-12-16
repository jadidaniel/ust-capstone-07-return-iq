"""Control 17: egress allowlist. All outgoing calls go through safe_request(); only api.anthropic.com and
localhost (Ollama) are reachable. Blocked attempts are logged as security events."""
from urllib.parse import urlparse

import httpx

from app.guardrails.audit import security_event

ALLOWED_HOSTS = {"api.anthropic.com", "localhost", "127.0.0.1"}


class EgressBlocked(Exception):
    pass


def _gateway_host() -> str | None:
    """The single configured Anthropic gateway host (ANTHROPIC_BASE_URL), https only. Read live so tests can set it."""
    from app.config import anthropic_base_url
    url = anthropic_base_url()
    if not url:
        return None
    p = urlparse(url)
    return (p.hostname or "").lower() if p.scheme == "https" else None


def allowed_hosts() -> set[str]:
    gw = _gateway_host()
    return ALLOWED_HOSTS | ({gw} if gw else set())


def check_host(url: str) -> str:
    host = (urlparse(str(url)).hostname or "").lower()
    if host not in allowed_hosts():
        security_event("egress_blocked", host=host)
        raise EgressBlocked(f"Outbound call to '{host}' is not on the allowlist")
    return host


async def _hook(request: httpx.Request):
    check_host(str(request.url))


def guarded_client(timeout: float = 30.0) -> httpx.AsyncClient:
    """httpx client whose every request is checked against the allowlist (also used by the Anthropic SDK)."""
    return httpx.AsyncClient(timeout=timeout, event_hooks={"request": [_hook]})


def guarded_sdk_client(timeout: float = 30.0):
    """Allowlist-checked client for the Anthropic SDK. Newer SDKs require `httpx2`; older ones take `httpx`."""
    try:
        import anthropic._base_client as base
        lib = __import__("httpx2") if hasattr(base, "httpx2") else httpx
    except ImportError:
        lib = httpx
    return lib.AsyncClient(timeout=timeout, event_hooks={"request": [_hook]})


async def safe_request(method: str, url: str, timeout: float = 30.0, **kwargs) -> httpx.Response:
    check_host(url)
    async with guarded_client(timeout) as c:
        return await c.request(method, url, **kwargs)


def safe_request_sync(method: str, url: str, timeout: float = 30.0, **kwargs) -> httpx.Response:
    check_host(url)
    with httpx.Client(timeout=timeout) as c:
        return c.request(method, url, **kwargs)
