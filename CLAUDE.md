# ReturnIQ: AI Returns & Review Intelligence Platform

Local-only capstone build. Backend FastAPI (`app/`), UI Next.js (`ui/`), SQLite + embedded vector store, Claude primary with Ollama (`llama3.1:8b`) fallback.

## Hard rules
- Never edit `.env`, never print or commit secrets. `ANTHROPIC_API_KEY` is set by the user only.
- Never write raw review text, prompts, questions or answers to `logs/` or the audit table.
- All numbers are computed in pandas (`app/agents/aggregator.py`). The LLM only explains computed metrics.
- Tenant id comes ONLY from the JWT. Every DB query goes through `db.TenantDB`; every vector query carries tenant/upload filters added in code.
- Approval of actions is decided by `app/policies/policy_engine.py`, never by the model.
- Test data must be synthetic. Card numbers are generated inside tests (Luhn) and never stored in files. No government ID samples.
- No customer profiling; the user id is salted-hashed, usernames are dropped.

## Layout
`app/guardrails/` six-layer controls (pii, sanitizer, injection, canary, audit, egress, topic, gateway, sandbox, groundedness, output_rails, mcp_pin) | `app/agents/` csv_parser, ai_analyzer, aggregator, insights_engine | `app/rag/` rag_service + local_store | `app/llm_router.py` Claude/Ollama + circuit breaker | `app/main.py` API (contract in `docs/api_contract.md`) | `tests/` 24-control tests, red-team (17), eval gate.

## Commands
- Tests: `.venv\Scripts\python -m pytest -q` (eval gate needs a real model)
- Run: `.\run_local.ps1` (backend :8000, UI :3001)
- Verify pinned MCP servers: `python scripts/verify_mcp.py`

## Style
Python 3.13, type hints, small functions, no new dependencies without a reason. Update `docs/api_contract.md` and `ui/types/index.ts` together when the API changes.
