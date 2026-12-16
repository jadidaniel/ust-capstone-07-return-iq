"""Verify pinned MCP servers (control 15). Usage: python scripts/verify_mcp.py [--pin]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.guardrails import mcp_pin  # noqa: E402

if "--pin" in sys.argv:
    print("pinned:", mcp_pin.write_lock())
    sys.exit(0)
problems = mcp_pin.verify()
print("MCP servers verified" if not problems else "MCP verification FAILED: " + "; ".join(problems))
sys.exit(1 if problems else 0)
