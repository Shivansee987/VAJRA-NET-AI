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

These are functional tests with generated PDFs and synthetic data, not an accuracy benchmark. AI checkpoint loading, real-world extraction accuracy, OCR, and live PostgreSQL retrieval require separate environment-specific validation.
