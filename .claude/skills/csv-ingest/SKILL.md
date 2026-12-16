---
name: csv-ingest
description: Parse and validate a merchant CSV/XLSX upload safely
---

Use app/guardrails/sandbox.run_parser (subprocess, 30 s) then csv_parser.process_upload: alias columns, dedupe, validate ratings, sanitise, mask PII, quarantine injections. Never evaluate Excel formulas. Limits: 10 MB, 5,000 rows.
