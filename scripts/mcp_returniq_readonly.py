"""Minimal read-only MCP stdio server exposing ReturnIQ docs (metric glossary) to Claude Code. No network, no writes."""
import json
import sys
from pathlib import Path

GLOSSARY = Path(__file__).resolve().parent.parent / "data" / "metric_glossary.md"


def handle(req: dict) -> dict | None:
    m, i = req.get("method"), req.get("id")
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                                                       "serverInfo": {"name": "returniq-readonly", "version": "1.0"}}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": [{"name": "metric_glossary", "description": "Read the ReturnIQ metric glossary",
                                                                   "inputSchema": {"type": "object", "properties": {}}}]}}
    if m == "tools/call":
        text = GLOSSARY.read_text(encoding="utf-8") if GLOSSARY.exists() else "glossary not found"
        return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": text}]}}
    return {"jsonrpc": "2.0", "id": i, "result": {}} if i is not None else None


for line in sys.stdin:
    try:
        out = handle(json.loads(line))
    except Exception:
        continue
    if out:
        print(json.dumps(out), flush=True)
