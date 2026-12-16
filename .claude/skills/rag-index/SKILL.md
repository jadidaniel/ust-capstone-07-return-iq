---
name: rag-index
description: Index and retrieve reviews, playbooks and policies with tenant filters
---

Use app/rag/rag_service.py. Scan documents (poisoned ones are rejected), embed with nomic-embed-text (hash fallback), filter by tenant_id/upload_id in code, MMR top-6, spotlight chunks, cite sources.
