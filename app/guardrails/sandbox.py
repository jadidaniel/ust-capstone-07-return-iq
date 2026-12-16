"""Control 16: process isolation. File parsing runs in a separate Python process with a 30 s time limit,
a size limit and a row ceiling. Excel is read with data_only (no formula/macro evaluation)."""
import json
import subprocess
import sys

from fastapi import HTTPException

from app.config import ROOT, RULES
from app.guardrails.audit import security_event


def run_parser(raw: bytes, filename: str) -> dict:
    max_bytes = RULES["limits"]["max_file_mb"] * 1024 * 1024
    if len(raw) > max_bytes:
        raise HTTPException(413, f"File too large: limit is {RULES['limits']['max_file_mb']} MB.")
    try:
        proc = subprocess.run([sys.executable, "-E", "-m", "app.agents.csv_worker", filename], input=raw,
                              capture_output=True, cwd=str(ROOT), timeout=RULES["limits"]["sandbox_timeout_s"])
    except subprocess.TimeoutExpired:
        security_event("parser_timeout", filename=filename)
        raise HTTPException(422, f"Parsing took longer than {RULES['limits']['sandbox_timeout_s']} seconds and was stopped.")
    if proc.returncode != 0:
        raise HTTPException(422, "The file could not be parsed safely.")
    try:
        result = json.loads(proc.stdout.decode("utf-8"))
    except Exception:
        raise HTTPException(422, "The file could not be parsed safely.")
    if not result.get("ok"):
        raise HTTPException(400, result.get("error", "Invalid file."))
    return result["data"]
