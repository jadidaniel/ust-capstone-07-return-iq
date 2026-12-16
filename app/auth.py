"""JWT auth (control 1). tenant_id and role come ONLY from the verified token, never from request bodies or the LLM."""
import hmac
import time
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config
from app.guardrails import audit

ALGO = "HS256"
TTL_S = 8 * 3600
DEMO_PASSWORD = "demo1234"
USERS = {
    "analyst.t01": {"tenant_id": "T-01", "role": "analyst"},
    "manager.t01": {"tenant_id": "T-01", "role": "manager"},
    "analyst.t02": {"tenant_id": "T-02", "role": "analyst"},
    "manager.t02": {"tenant_id": "T-02", "role": "manager"},
}
TENANT_NAMES = {"T-01": "Merchant One", "T-02": "Merchant Two"}
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class User:
    username: str
    tenant_id: str
    role: str


def issue_token(username: str, tenant_id: str, role: str, ttl: int = TTL_S) -> str:
    now = int(time.time())
    return jwt.encode({"sub": username, "tenant_id": tenant_id, "role": role, "iat": now, "exp": now + ttl},
                      config.jwt_secret(), algorithm=ALGO)


def authenticate(username: str, password: str) -> User | None:
    u = USERS.get((username or "").strip().lower())
    if not u or not hmac.compare_digest((password or "").encode(), DEMO_PASSWORD.encode()):
        return None
    return User(username.strip().lower(), u["tenant_id"], u["role"])


def decode_token(token: str) -> User:
    try:
        p = jwt.decode(token, config.jwt_secret(), algorithms=[ALGO], options={"require": ["exp", "sub", "tenant_id", "role"]})
    except jwt.PyJWTError as e:
        raise HTTPException(401, "Invalid or expired token. Please sign in again.") from e
    return User(p["sub"], p["tenant_id"], p["role"])


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    if cred is None or not cred.credentials:
        audit.log_event("auth.missing_token", None, security=True)
        raise HTTPException(401, "Sign in required.")
    try:
        return decode_token(cred.credentials)
    except HTTPException:
        audit.log_event("auth.invalid_token", None, security=True)
        raise


def require_manager(user: User = Depends(current_user)) -> User:
    if user.role != "manager":
        audit.log_event("auth.role_denied", user.tenant_id, security=True, username=user.username, needed="manager")
        raise HTTPException(403, "Only managers can do this.")
    return user
