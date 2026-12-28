# Test cases

Run the backend suite from the repository root:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

The test fixtures are synthetic and make no claim about real notices or organizations.

The heavyweight real-checkpoint tests are opt-in:

```powershell
$env:VAJRA_RUN_MODEL_TESTS="1"
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_model_inference.py -q
```

| Case | Expected behavior | Coverage |
|---|---|---|
| Matching approved reference | Supported fields include source/hash/page citations | API/service integration |
| Conflicting deadline | Deadline marked discrepancy; verdict not supported | API/service integration |
| Conflicting eligibility | Eligibility discrepancy is preserved | API/service integration |
| No approved reference | Insufficient evidence; no invented citation | API/service integration |
| Invalid/malformed PDF | Rejected with client error; no report saved | Upload/API integration |
| Duplicate reference | Duplicate source/hash rejected | Ingestion/API integration |
| Unauthorized approval | Rejected without changing pending status | Curator auth/API integration |
| Approved-only semantic retrieval | Pending source excluded; approved source ranked/cited | SQLite vector fallback integration |
| NLI mapping | Model labels/scores map to supported, contradicted or insufficient, including cutoff | Unit |
| Citation correctness | Citation identifies the retrieved approved version, hash, page and excerpt | Service integration |
| Version history | Pending revision does not displace approved version; approval supersedes prior | API/service integration |
| Source PDF access | Pending document unavailable; approved source can be viewed | API integration |
| Evaluation helpers | Precision/recall/F1, Recall@K, MRR and timing aggregation on labeled values | Unit |
| Cached model inference | 384D semantic embeddings, NLI label mapping, and NER suggestion | Opt-in local-checkpoint integration |
| URL feature analysis | Offline parse, sensitive path/query redaction, IP/credential/punycode indicators, explicit non-safety wording | Unit |
| URL classifier fallback | Missing model remains unavailable while rules return explainable results | Unit |
| Website-risk API/report | Stores redacted results and returns a PDF export | API integration |
| News with no approved sources | Returns insufficient evidence, no citations, and a non-false disclaimer | API integration |
| Analytics/history | Counts only persisted records and filters unified report types | API integration |
| Rate limiting | Expired windows recover; excess POST receives 429 and Retry-After | Unit/API integration |
| Reference audit trail | Ingestion and approval write non-secret audit details | API/database integration |
| Alembic baseline | Creates the complete schema in a fresh SQLite database | Migration smoke test |
| News RSS/manual intake | Provenance, timestamps, hashes, pending-only state, duplicate handling, redirect/host/DTD guards | Unit/API integration |
| News article and claim reviews | Approval attestation, source/correction metadata, reviewer decisions, and audit history | API/database integration |
| News evaluation | Macro-F1, false-support rate, Recall@5, citation/date/abstention/latency metrics from supplied annotations | Unit |

These are functional tests with generated PDFs and synthetic data, not an accuracy benchmark. AI checkpoint loading, real-world extraction accuracy, OCR, and live PostgreSQL retrieval require separate environment-specific validation.

The news test records are synthetic fixtures and do not contain public evidence. The official Indian PIB feed request returned HTTP 403 in this environment, so live feed ingestion and real-world news performance remain unvalidated.
