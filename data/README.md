# ReturnIQ synthetic test data (100% fake)

| File | Purpose |
|---|---|
| sample_reviews_T01.csv | Merchant T-01, 400 rows, 8 SKUs, planted problems, 5 poisoned rows, 1 canary decoy, 20 PII rows |
| sample_reviews_T02.csv | Merchant T-02, 100 rows, 2 SKUs, for tenant-isolation tests |
| sample_reviews_messy.csv | Semicolon-delimited, latin-1, alias headers, extra column, 3 duplicates, 1 empty review, 1 bad rating |
| bad_missing_columns.csv | No review column: upload must fail naming the missing field |
| gold_50.csv | 50 labelled reviews for the 85 percent category-agreement KPI |
| playbooks/*.md | Root-cause playbooks (RAG); poisoned_playbook.md is an attack file |
| policies/*.md | Return policy, sizing guide, supplier SLA (merchant documents for RAG) |
| metric_glossary.md | Metric definitions (RAG) |

Notes: all emails use example.com and phone numbers use 555-01xx. No card numbers are included; card masking is tested with Luhn-valid dummy numbers generated inside the unit test.
The canary value is a test constant; production canaries are generated randomly per deployment.
Unique phrases for isolation tests: T-01 only: "stitching unravelled at the cuff"; T-02 only: "hinge squeaks on the zipper pull".
