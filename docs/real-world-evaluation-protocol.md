# Real-World Defence News Evaluation Protocol

This protocol defines how to build and run a reproducible, independently annotated evaluation for **VAJRA-NET AI**'s defence-news verification pipeline. It aligns directly with the existing evaluation CLI at [`backend/scripts/evaluate_news.py`](../backend/scripts/evaluate_news.py) and does **not** contain fabricated news, ground truth, or model metrics.

> **Integrity rule:** Model-generated outputs (including NLI scores, retrieval ranks, and LLM outputs) are **never** valid ground-truth labels. Do not collect personal, classified, or restricted data.

## 1. Dataset Inclusion Criteria

Every item in the evaluation corpus must meet all of the following:

- **Publicly accessible & lawfully reusable:** official government press releases, public defence announcements, or independently licensed/permitted reporting whose terms allow research evaluation.
- **Defence or recruitment relevance:** relates to Indian defence appointments, procurement, exercises, policy announcements, official advisories, or defence recruitment notices.
- **Temporal traceability:** records event date (if stated), publication date/timestamp (UTC ISO-8601), and retrieval timestamp.
- **Strict category separation** (matching `evaluate_news.py`):
  - `genuine_evidence`: authentic, unaltered public claims paired with official/permitted primary evidence.
  - `synthetic_alteration`: explicitly labeled, controlled counterfactual edits (e.g., altered date, rank, amount, or inverted action) derived from genuine announcements to measure contradiction sensitivity. Never mix into genuine evidence counts.
  - `unverified_claim`: public or out-of-scope claims lacking approved evidence in the test catalog, used to test safe abstention (`insufficient` / `human_review_required`).
- **No leakage / split discipline:** separate tuning/dev items from held-out test items. Keep test labels unavailable during prompt, threshold, or rule tuning.
- **Exclusion criteria:** paywalled full copyrighted articles without permission, opinion/editorial commentary treated as fact, retracted items without explicit correction metadata, duplicate URLs, and personal/restricted data.

## 2. Official Source Provenance Requirements

For each evidence source stored in the evaluation manifest, record:

| Field | Requirement |
|---|---|
| `source_id` | Stable opaque identifier matching `relevant_source_ids` / `cited_source_ids` |
| `authority` / `source_name` | Issuing body (e.g., PIB – Ministry of Defence) |
| `source_url` | Canonical public HTTPS URL (exact link verified manually) |
| `source_type` | `official_statement` or `independent_reporting` |
| `terms_url` | Link to copyright / reuse policy reviewed by the operator |
| `publication_timestamp` | UTC ISO-8601 date from the official source (or `null` if absent) |
| `retrieval_timestamp` | UTC ISO-8601 time the source was captured |
| `content_sha256` | SHA-256 hex digest of canonical `title + "\n" + excerpt` |
| `correction_status` | `none_known`, `corrected`, `retracted`, or `unknown` at evaluation time |

## 3. Independent Human Annotation Workflow

1. **Two-annotator minimum:** at least two human annotators independently label each claim without seeing VAJRA-NET AI's output.
2. **Claim-level atomicity:** verify each claim is a complete, standalone factual statement (not a truncated fragment or multi-claim paragraph).
3. **Blind evidence review:** annotators inspect only the permitted official source excerpts and dates available at the simulated evaluation timestamp.
4. **Disagreement adjudication:** record initial labels, compute inter-annotator agreement (e.g., Cohen's kappa), and resolve disagreements through a third reviewer or documented adjudication note.
5. **No AI circularity:** never copy `predicted_verdict` or NLI confidence into `expected_verdict`.

## 4. Label Taxonomy (Claim-Level Ground Truth)

Mapping from standard fact-verification categories to `backend/scripts/evaluate_news.py`:

| Standard Category | CLI Label | `expected_abstention` | Definition |
|---|---|---:|---|
| Supported | `supported` | `false` | Complete factual claim is explicitly entailed by corroborated, permitted, uncorrected evidence available at evaluation time |
| Refuted | `contradicted` | `false` | Complete factual claim is directly contradicted by corroborated, permitted, uncorrected evidence |
| Insufficient Evidence | `insufficient` | `true` | Evidence is absent, incomplete, mixed, or out of scope; absence never implies falsity |
| Human Review Required | `human_review_required` | `true` | Single-source evidence, explicit-year temporal sensitivity, or ambiguous provenance requires human sign-off before promotion |

## 5. Evidence Citation Quality Criteria

A cited source in `cited_source_ids` counts inside `valid_citation_source_ids` **only** if all hold:

1. The `source_url` resolves to the exact official/permitted document reviewed.
2. The `content_sha256` matches the approved excerpt on record.
3. The quoted passage (`snippet`) is verbatim and actually entails/contradicts/contextualizes the claim (not an unrelated sentence).
4. `publication_timestamp` and `correction_status` are accurately surfaced.

## 6. Metrics & Error Analysis

`backend/scripts/evaluate_news.py` computes and outputs:

- **Classification metrics (4-class):** per-label **Precision, Recall, and F1** (note: `evaluate_news.py` reports F1 per label + macro-F1 across all 4 labels; record exact TP/FP/FN from the confusion matrix to report precision and recall alongside F1).
- **Confusion matrix:** `expected_verdict` rows × `predicted_verdict` columns across `supported`, `contradicted`, `insufficient`, `human_review_required`.
- **False-positive rate for `supported`:** fraction of non-`supported` claims erroneously predicted as `supported` (highest-severity safety error).
- **False-positive analysis:** inspect every row where `predicted_verdict = supported` and `expected_verdict != supported` (check stopword/lexical leakage, NLI overconfidence, stale/corrected source, missing corroboration).
- **False-negative analysis:** inspect every row where `expected_verdict ∈ {supported, contradicted}` and `predicted_verdict = insufficient` (check segmentation errors, relevance-gate false rejections, synonym mismatch, overly long premise truncation).
- **Evidence retrieval Recall@5:** fraction of `relevant_source_ids` appearing in the top 5 `retrieved_source_ids`.
- **Citation accuracy:** fraction of `cited_source_ids` present in `valid_citation_source_ids`.
- **Temporal consistency accuracy:** when `expected_temporal_consistent` and `predicted_temporal_consistent` are annotated.
- **Abstention metrics:** abstention rate, correct abstention rate when expected, false abstention rate when not expected, and consistency violations.
- **Response latency (ms):** mean and nearest-rank p95 over measured end-to-end values.

Always report sample counts (`n`), per-category breakdowns, model checkpoint names/revisions, hardware, and uncertainty intervals (e.g., bootstrap 95% CI) when publishing results.

## 7. Reusable JSONL Dataset Schema (Template Only)

> **Template notice:** The JSON block below is an **illustrative schema template only** — not an evaluated real record or measured latency. Do not pass template placeholders to `evaluate_news.py`.

One JSON object per line matching `backend/scripts/evaluate_news.py` verbatim (10 required keys, 3 optional keys):

```json
{
  "record_id": "unique-opaque-id-001",
  "category": "genuine_evidence | synthetic_alteration | unverified_claim",
  "expected_verdict": "supported | contradicted | insufficient | human_review_required",
  "predicted_verdict": "supported | contradicted | insufficient | human_review_required",
  "relevant_source_ids": ["source-id-1"],
  "retrieved_source_ids": ["source-id-1"],
  "cited_source_ids": ["source-id-1"],
  "valid_citation_source_ids": ["source-id-1"],
  "expected_abstention": false,
  "predicted_abstention": false,
  "expected_temporal_consistent": true,
  "predicted_temporal_consistent": true,
  "latency_ms": 233.0
}
```

> Companion annotation manifest (stored separately from the CLI input JSONL) should retain `claim_text`, `event_date`, `publication_timestamp`, `source_url`, `content_sha256`, `annotator_1_label`, `annotator_2_label`, `adjudicated_label`, `adjudication_rationale`, `split_id` (`dev`/`test`), and `reviewer_signoff_date`.

## 8. Evaluation Execution Command

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
Set-Location ..
```

`evaluate_news.py` refuses empty, duplicate-ID, or malformed JSONL files instead of emitting placeholder metrics.

## 9. Pre-Evaluation Checklist

- [ ] All sources are public/permitted with reviewed `terms_url` and SHA-256 recorded.
- [ ] Zero personal, restricted, or classified information included.
- [ ] `genuine_evidence`, `synthetic_alteration`, and `unverified_claim` are separated and balanced.
- [ ] At least two independent human annotators labeled claims blind to model output.
- [ ] Disagreements adjudicated and inter-annotator agreement recorded.
- [ ] Claim segmentation verified atomic (no truncated line-wrap fragments).
- [ ] Held-out `test` split frozen before tuning thresholds or rules.
- [ ] Model versions, cache commit hashes, and hardware recorded alongside JSON output.
- [ ] Confusion matrix, precision/recall/F1, FP analysis, and FN analysis reviewed before reporting.
