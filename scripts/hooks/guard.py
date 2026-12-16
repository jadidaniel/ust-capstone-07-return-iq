"""PreToolUse hook: block edits to .env, secrets and logs. Exit code 2 = block."""
import json
import re
import sys

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
path = str((data.get("tool_input") or {}).get("file_path", "")).replace("\\", "/")
if re.search(r"(^|/)\.env($|\.(?!example))|(^|/)logs/|data/\.(jwt_secret|canary)", path):
    print(f"Blocked: {path} is protected (secrets/logs).", file=sys.stderr)
    sys.exit(2)
