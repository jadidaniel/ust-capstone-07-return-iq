Check the demo is ready: backend healthz, MCP pins, full test run.

```
curl localhost:8000/healthz
.venv\Scripts\python scripts/verify_mcp.py
.venv\Scripts\python -m pytest -q
```
