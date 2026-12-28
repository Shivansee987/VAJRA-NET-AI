# Model evaluation guide

## What this evaluates

There are two evaluation paths:

- `backend/scripts/evaluate_models.py` computes metrics from caller-supplied expected/predicted annotations; it does not run inference.
- `backend/scripts/run_inference_evaluation.py` runs the locally cached pretrained models, extraction, approved-reference retrieval, and end-to-end verification against a labeled JSONL dataset. It writes the actual JSON results and Markdown summary under `backend/evaluation/results/`.

The bundled `backend/evaluation/synthetic-inference.jsonl` has three explicitly synthetic scenarios (matching reference, conflicting deadline, and no reference). It contains no official notice or real-world performance claim. The generated scores describe only these fixtures.

The bundled [`labeled-example.jsonl`](../backend/evaluation/labeled-example.jsonl) is conspicuously synthetic and exists only to demonstrate input shape. Running it produces toy metrics that **must not** be reported as model performance or real-world accuracy.

Run the demonstration from the repository root:

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_models evaluation\labeled-example.jsonl
Set-Location ..
```

For defensible results, build an independently annotated, permissioned corpus that is separate from training/tuning data. Document sampling, source dates, class balance, annotator instructions, disagreements, adjudication, exclusion criteria, and train/dev/test separation. Avoid personal or restricted data. Keep test labels unavailable during prompt/rule/model tuning.

## JSONL contract

One JSON object per line; each field is optional unless needed for the metric:

```json
{
  "record_id": "opaque evaluation row identifier",
  "expected_fields": {
    "notification_number": "N-123",
    "application_deadline": ["2026-04-15"]
  },
  "predicted_fields": {
    "notification_number": "N-123",
    "application_deadline": ["2026-04-15"]
  },
  "expected_nli_label": "supported",
  "predicted_nli_label": "supported",
  "relevant_reference_ids": ["approved-reference-id"],
  "retrieved_reference_ids": ["approved-reference-id"],
  "latency_ms": 12.3
}
```

Example values above only describe the data format. Use field values as strings or lists of strings. NLI labels must be `supported`, `contradicted`, or `insufficient`. Retrieval IDs are ranked in the order actually returned. `latency_ms` should be measured end-to-end using a documented environment and load policy; omit it if it was not measured.

## Metrics

- **Extraction precision / recall / F1:** computed per field over normalized exact string sets, plus macro averages over fields present in the annotations. This is strict exact-match scoring, not fuzzy entity resolution.
- **NLI accuracy / macro F1:** computed only for rows that include valid expected and predicted labels; macro F1 includes all three labels, including absent classes.
- **Evidence retrieval Recall@K:** fraction of annotated relevant reference IDs present in the first K retrieved IDs, averaged over rows with relevance judgments (`K=1,3,5`).
- **Mean Reciprocal Rank (MRR):** average reciprocal rank of the first relevant retrieved reference over rows with relevance judgments; zero when no relevant item is retrieved.
- **Response time:** mean and nearest-rank p95 of finite, non-negative `latency_ms` annotations. The evaluator does not measure runtime itself.

The report prints the number of dataset rows, applicable sample counts, and a warning that metrics apply only to supplied labels. Empty datasets fail instead of returning fabricated scores. A missing annotation group appears as `null`/no metric.

The real-inference runner additionally reports end-to-end correct-verdict rate and a false-positive rate defined as a `Supported by Official Evidence` prediction on a labeled discrepancy or insufficient-evidence case. Its timing is warm-model service time and excludes process startup and PDF rasterization. It refuses to write a result when the embedding, NLI, or NER adapters did not actually load. Model weights are cached outside the repository and their resolved commit revisions are recorded in each result.

The website URL classifier has a separate training/evaluation pipeline and stores its measured JSON under ignored `backend/evaluation/results/url-risk-evaluation.json`. Dataset provenance, exact preprocessing/split, the observed confusion matrix and metrics, and generalization limits are documented in [dataset-url-risk.md](dataset-url-risk.md). Do not combine these general-domain URL results with recruitment/news model metrics or describe them as defence-site accuracy.

## Defence-news evaluation

`backend/scripts/evaluate_news.py` evaluates a caller-supplied JSONL collection using claim macro-F1 and confusion counts, false-positive rate for a `supported` prediction, evidence Recall@5, citation accuracy, temporal-consistency accuracy, abstention behavior, and mean/p95 supplied response latency. It does not execute inference, validate a publisher license, or establish that a source is authentic. Rows require a reviewed category (`genuine_evidence`, `synthetic_alteration`, or `unverified_claim`), labels, relevant/retrieved/cited source IDs, citation-validity annotations, and abstention labels. Temporal and latency metrics are omitted (`null`) when corresponding annotations are absent. The script refuses empty or malformed data.

Run it only after independent collection and review:

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
Set-Location ..
```

No manually reviewed real-world defence-news collection is available in this workspace: the attempted official Indian PIB feed request returned HTTP 403, and there is no independent reviewer to adjudicate labels. No real-world news metric is therefore reported. Do not mix genuine public evidence, synthetic alterations, and unverified claims in one category; record source provenance/terms, event and publication dates, reviewer rationale, disagreements/adjudication, and split IDs before evaluating. Synthetic fixtures in automated tests are not a benchmark.

## Reporting requirements

Publish sample counts and uncertainty intervals (for example, bootstrap confidence intervals) alongside point estimates, include per-field/class breakdowns and error analysis, state model/checkpoint versions and hardware, and label synthetic demonstrations separately from measured test results. Do not equate retrieval rank, NLI score, or extraction accuracy with source authenticity or verification guarantees.
