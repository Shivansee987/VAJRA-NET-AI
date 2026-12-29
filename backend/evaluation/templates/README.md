# Real-World Defence News Evaluation Templates

This directory contains **empty reusable templates only**. No defence news, official statements, ground-truth labels, citations, or evaluation metrics are included or fabricated.

## Recommended Directory Structure

```text
backend/evaluation/
  templates/
    README.md                               # This guide (annotation, adjudication, execution)
    news-record.template.json               # Single-record JSON schema example for evaluate_news.py
    source-provenance-manifest.template.json # Official source metadata template
    annotation-worksheet.template.csv       # Dual-annotator blind worksheet headers
  news-reviewed.jsonl                       # Operator-curated, adjudicated dataset (not bundled)
  results/                                  # Git-ignored generated evaluation outputs
```

## Independent Human Annotation Instructions

1. **Source collection (manual & lawful):** Gather only publicly accessible, lawfully reusable official defence announcements or permitted reporting. Review and record the publisher's `terms_url`.
2. **Claim atomicity:** Confirm each evaluated `claim_text` is one complete factual statement (never a line-wrap fragment or multi-claim paragraph).
3. **Blind dual annotation:** Assign at least two independent human annotators (`annotator_1`, `annotator_2`). Annotators **must not** see VAJRA-NET AI verdicts, NLI confidences, or each other's labels before finishing their pass.
4. **Allowed labels** (matching `backend/scripts/evaluate_news.py`):
   - `supported` (`expected_abstention = false`)
   - `contradicted` (`expected_abstention = false`)
   - `insufficient` (`expected_abstention = true`)
   - `human_review_required` (`expected_abstention = true`)
5. **Category separation:** Label every item strictly as one of:
   - `genuine_evidence`
   - `synthetic_alteration` (explicitly labeled counterfactual edits derived from genuine items)
   - `unverified_claim`
6. **No AI circularity:** Never copy model-generated verdicts into `expected_verdict`.

## Independent Annotation Checklist

- [ ] Source is public, lawful, and carries zero personal, restricted, or classified data.
- [ ] `source_url` is canonical HTTPS and manually checked.
- [ ] `terms_url` reviewed and documented in the provenance manifest.
- [ ] `publication_timestamp` (UTC ISO-8601 or `null`), `retrieval_timestamp`, and `content_sha256` recorded.
- [ ] `correction_status` checked (`none_known`, `corrected`, `retracted`, or `unknown`).
- [ ] Claim is atomic and complete.
- [ ] Two independent human annotators completed labels blind to model output.
- [ ] Citation spans checked verbatim against the official source.
- [ ] `dev` / `test` split frozen before tuning rules, relevance thresholds, or NLI cutoffs.

## Adjudication Procedure

1. Compute inter-annotator agreement across the dual-annotated rows (e.g., exact agreement rate and Cohen's kappa).
2. For every disagreement between `annotator_1_label` and `annotator_2_label`:
   - Escalate to an independent adjudicator (or joint evidence review session).
   - Inspect only the frozen official source excerpts and publication dates available at the evaluation timestamp.
   - Record `adjudicated_label`, `adjudication_rationale`, and `reviewer_signoff_date` in the annotation worksheet.
   - Never resolve ambiguity by deferring to the model's prediction.
3. Convert adjudicated rows into `backend/evaluation/news-reviewed.jsonl` matching `news-record.template.json` (one JSON object per line, unique `record_id`).

## Evaluation Execution Instructions

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
Set-Location ..
```

`evaluate_news.py` validates every line strictly and rejects empty, malformed, duplicate-ID, or inconsistent-abstention files instead of producing placeholder scores. Always report sample counts (`n`), per-category breakdowns, confusion matrix, false-positive rate for `supported`, model versions/revisions, and hardware alongside the JSON output.
