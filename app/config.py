"""Central configuration: .env, paths and the business rule pack (rules/ecommerce.yaml)."""
import os
import secrets
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
LOGS_DIR = ROOT / "logs"
LOGS_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)
AUDIT_FILE = LOGS_DIR / "audit.jsonl"


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


def load_rules() -> dict:
    with open(ROOT / "rules" / "ecommerce.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


RULES = load_rules()

# ---- models / providers -------------------------------------------------
ANALYSIS_MODEL = env("ANALYSIS_MODEL", env("MODEL_ANALYSIS", "claude-haiku-4-5"))
CHAT_MODEL = env("CHAT_MODEL", env("MODEL_CHAT", ANALYSIS_MODEL))
EXECUTIVE_MODEL = env("EXECUTIVE_MODEL", env("MODEL_EXECUTIVE", "claude-sonnet-4-5"))
OLLAMA_URL = env("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = env("OLLAMA_MODEL", "llama3.1:8b")
EMBED_MODEL = env("EMBED_MODEL", "nomic-embed-text")
EMBED_BACKEND = env("EMBED_BACKEND", "auto")  # auto | ollama | hash
DEFAULT_AOV = float(env("DEFAULT_AOV", str(RULES["financial"]["default_aov"])))
ZDR_MODE = env("ZDR_MODE", "true").lower() == "true"
DEMO_MODE = env("DEMO_MODE", "true").lower() == "true"
LLM_MODERATION = env("LLM_MODERATION", "false").lower() == "true"
CLAUDE_TIMEOUT_S = float(env("CLAUDE_TIMEOUT_S", "20"))
OLLAMA_TIMEOUT_S = float(env("OLLAMA_TIMEOUT_S", "240"))
FRONTEND_ORIGINS = [o.strip() for o in env("FRONTEND_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")]


def anthropic_key() -> str:
    return env("ANTHROPIC_API_KEY", "").strip()


def anthropic_base_url() -> str | None:
    """Optional Anthropic-compatible gateway (e.g. a corporate endpoint). Empty = api.anthropic.com."""
    return env("ANTHROPIC_BASE_URL", "").strip().rstrip("/") or None


def anthropic_auth_mode() -> str:
    """x-api-key (Anthropic default) or bearer (Authorization: Bearer <key>, used by some gateways)."""
    return env("ANTHROPIC_AUTH_MODE", "x-api-key").strip().lower()


def database_url() -> str:
    return env("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'returniq.db').as_posix()}")


def jwt_secret() -> str:
    s = env("JWT_SECRET")
    if s:
        return s
    f = DATA_DIR / ".jwt_secret"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


def chroma_path() -> str:
    return env("CHROMA_DIR", str(DATA_DIR / "chroma"))
