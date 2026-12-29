# VAJRA-NET AI — Phase 13 Evaluation Report

**Date:** 2026-12-29 · **Repository:** `C:\VAJRA-NET AI` · **Branch:** `main`

## 1. Real-World Evaluation Status

| Metric Group | Status | Value |
|---|---|---|
| Real-world defence-news classification accuracy / macro-F1 | **NOT TESTED** | No independently adjudicated ground-truth dataset exists yet |
| Real-world citation accuracy | **NOT TESTED** | `0` dual-annotated rows |
| Real-world evidence Recall@5 | **NOT TESTED** | `0` adjudicated relevance judgments |
| Real-world false-positive rate for `supported` | **NOT TESTED** | `0` adjudicated rows |
| Temporal consistency accuracy | **NOT TESTED** | `0` adjudicated temporal annotations |
| `evaluate_news.py` schema & unit tests | **PASS** *(automated)* | Verified by `backend/tests/test_news_evaluation.py` (5 passed as part of the 59-passed suite) |

> **Honesty statement:** No defence news, ground-truth labels, citations, or evaluation metrics were fabricated. Model predictions and NLI scores are never treated as ground truth.

---

## 2. Actual `evaluate_news.py` Input Schema (Verified from Source)

Inspected [`backend/scripts/evaluate_news.py`](../backend/scripts/evaluate_news.py). Each non-empty line in the input `.jsonl` file must be a JSON object with:

### Required fields (10)
| Field | Type / Rule |
|---|---|
| `record_id` | Unique non-empty `str` |
| `category` | `"genuine_evidence"` \| `"synthetic_alteration"` \| `"unverified_claim"` |
| `expected_verdict` | `"supported"` \| `"contradicted"` \| `"insufficient"` \| `"human_review_required"` |
| `predicted_verdict` | `"supported"` \| `"contradicted"` \| `"insufficient"` \| `"human_review_required"` |
| `relevant_source_ids` | `list[str]` |
| `retrieved_source_ids` | `list[str]` |
| `cited_source_ids` | `list[str]` |
| `valid_citation_source_ids` | `list[str]` |
| `expected_abstention` | `bool` — **must equal** `expected_verdict in {"insufficient", "human_review_required"}` |
| `predicted_abstention` | `bool` — **must equal** `predicted_verdict in {"insufficient", "human_review_required"}` |

*(Count note: `record_id` plus the 9 fields inside `_validate_row`'s `required` set = 10 required keys total.)*

### Optional fields (3)
| Field | Type / Rule |
|---|---|
| `expected_temporal_consistent` | `bool \| null` |
| `predicted_temporal_consistent` | `bool \| null` |
| `latency_ms` | finite non-negative `int \| float \| null` (booleans rejected) |

### Outputs computed by `evaluate_news.py`
- `record_count`, `category_counts` (`count`, per-category `macro_f1`)
- `classification`: `labels`, `macro_f1` (includes absent labels as `0.0`), `f1_by_label`, `confusion_matrix_expected_rows_predicted_columns`, `false_positive_rate_for_supported`
- `evidence_retrieval_recall_at_5` (`null` when no row has `relevant_source_ids`)
- `citation_accuracy` (`null` when no row has `cited_source_ids`)
- `temporal_consistency_accuracy` (`null` when no row has both temporal booleans)
- `abstention`: `rate`, `correct_rate_when_expected`, `false_abstention_rate_when_not_expected`, `label_consistency_violations`
- `response_latency_ms`: `mean`, nearest-rank `p95`

**Minor schema observation:** `evaluate_news.py` outputs per-label F1, macro-F1, and the full confusion matrix, rather than separate `precision` and `recall` keys per label (precision and recall can be derived directly from the confusion matrix).

---

## 3. Collection Artifacts Prepared in Phase 13

| Artifact | Purpose | Current State |
|---|---|---|
| [`backend/evaluation/source-provenance-manifest.json`](../backend/evaluation/source-provenance-manifest.json) | Tracks verified official source provenance, `terms_url`, UTC timestamps, SHA-256, and `correction_status` | **`1` real verified source** (approved PIB release `PRID=2356119`, `7a2752fe-6126-46fc-83d6-508c88af7063`) |
| [`backend/evaluation/annotation-worksheet.csv`](../backend/evaluation/annotation-worksheet.csv) | Blind dual-annotator worksheet with adjudication columns | **`3` unannotated candidate rows** taken from real workspace submissions; **all label columns intentionally blank** (`citation_verified=false`) |
| [`docs/final-project-demo-guide.md`](final-project-demo-guide.md) | Step-by-step live local demonstration script & safety notes | Ready for project walkthrough |

### Safety & Non-Mutation Verification
- Active SQLite DB (`backend/var/vajra_net.db`): **read-only inspection only** — not modified.
- All 3 pending Human Reviews (`05c804b9-...`, `7faeff43-...`, `c7ef8d59-...`): **left pending** — not approved or rejected.
- No Git mutation commands run; no deployment performed.

---

## 4. Remaining Blockers Before Reporting Real-World Metrics

1. **Insufficient approved source corpus:** only `1` real official source (`PRID=2356119`) is currently approved in the local database; no independent reporting domain is ingested yet (so multi-domain corroboration for `supported` cannot be triggered in real-world data).
2. **Zero independent human annotations:** two independent annotators must complete [`annotation-worksheet.csv`](../backend/evaluation/annotation-worksheet.csv) blind to VAJRA-NET AI outputs and adjudicate disagreements.
3. **Dataset size & class balance:** collect additional public/permitted defence releases covering appointments, procurement, recruitment, exercises, plus controlled `synthetic_alteration` and `unverified_claim` items across frozen `dev` and `test` splits.
4. **Pending operational items (carried forward):** 3 pending Human Reviews on `/news-review`, active DB Alembic baseline (`alembic stamp 4e7f8a92b1c3` awaiting explicit authorization), unresolved `pillow 13.0.0` advisory (`CVE-2026-137940`), and production IAM/egress/PostgreSQL validation.

---

## 5. How to Run Evaluation Once Annotated

1. Collect and manually verify official/permitted sources in `backend/evaluation/source-provenance-manifest.json`.
2. Have two independent annotators fill `backend/evaluation/annotation-worksheet.csv` blind to model output, then adjudicate disagreements.
3. Convert adjudicated rows (plus measured VAJRA-NET AI predictions and latencies) to `backend/evaluation/news-reviewed.jsonl` using [`backend/evaluation/templates/news-record.template.json`](../backend/evaluation/templates/news-record.template.json).
4. Run:
   ```powershell
   Set-Location backend
   .venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
   Set-Location ..
   ```
5. Report sample counts (`n`), per-category breakdowns, confusion matrix, precision/recall/F1, false-positive analysis, false-negative analysis, model revisions, and hardware alongside the JSON output.
