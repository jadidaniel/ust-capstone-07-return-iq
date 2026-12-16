"""Control 15: MCP server pinning. .mcp.json lists the tool servers; .mcp.lock.json pins the SHA-256 of every local
server script. Any mismatch (or an unpinned server) fails verification, so a swapped tool server is never started."""
import hashlib
import json
from pathlib import Path

from app.config import ROOT


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _server_files(cfg: dict, base: Path) -> dict[str, Path]:
    out = {}
    for name, spec in (cfg.get("mcpServers") or {}).items():
        for a in spec.get("args", []):
            p = (base / a)
            if str(a).endswith(".py") and p.exists():
                out[name] = p
    return out


def verify(config_path: Path = ROOT / ".mcp.json", lock_path: Path = ROOT / ".mcp.lock.json") -> list[str]:
    """Return a list of problems (empty = OK)."""
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8")) if Path(lock_path).exists() else {}
    problems = []
    files = _server_files(cfg, Path(config_path).parent)
    for name in (cfg.get("mcpServers") or {}):
        if name not in files:
            problems.append(f"{name}: server file not found")
        elif name not in lock:
            problems.append(f"{name}: not pinned")
        elif lock[name] != sha256_file(files[name]):
            problems.append(f"{name}: hash mismatch (server file changed)")
    return problems


def write_lock(config_path: Path = ROOT / ".mcp.json", lock_path: Path = ROOT / ".mcp.lock.json") -> dict:
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    lock = {n: sha256_file(p) for n, p in _server_files(cfg, Path(config_path).parent).items()}
    Path(lock_path).write_text(json.dumps(lock, indent=2), encoding="utf-8")
    return lock
