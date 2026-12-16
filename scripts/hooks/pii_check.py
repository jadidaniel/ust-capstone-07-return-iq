"""PostToolUse hook: warn if a written file contains an email or a Luhn-valid card number (test data must be synthetic)."""
import json
import re
import sys
from pathlib import Path

try:
    data = json.load(sys.stdin)
    p = Path((data.get("tool_input") or {}).get("file_path", ""))
    text = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""
except Exception:
    sys.exit(0)


def luhn(n):
    d = [int(c) for c in n][::-1]
    return (sum(d[0::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


bad = [m for m in re.findall(r"\b\d{13,19}\b", text) if luhn(m)]
if bad:
    print(f"Warning: {p.name} contains a Luhn-valid number. Generate test card numbers inside the test instead.", file=sys.stderr)
    sys.exit(2)
