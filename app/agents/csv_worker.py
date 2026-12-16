"""Sandbox worker (control 16): runs in a separate Python process with a time limit set by the parent.
Usage: python -m app.agents.csv_worker <filename>   (raw file bytes on stdin, JSON result on stdout)"""
import json
import sys


def main():
    from app.agents.csv_parser import ParseError, parse_bytes
    filename = sys.argv[1] if len(sys.argv) > 1 else "upload.csv"
    raw = sys.stdin.buffer.read()
    try:
        result = {"ok": True, "data": parse_bytes(raw, filename)}
    except ParseError as e:
        result = {"ok": False, "error": e.message, "missing": e.missing}
    except Exception as e:  # never leak internals
        result = {"ok": False, "error": f"Could not parse the file ({type(e).__name__})."}
    sys.stdout.write(json.dumps(result, default=str))


if __name__ == "__main__":
    main()
