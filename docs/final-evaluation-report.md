# VAJRA-NET AI — Final Evaluation Report

**Date:** 2026-12-29 · **Repository:** `C:\VAJRA-NET AI` · **Branch:** `main`

---

## 1. Evaluation Summary Table

| Track | Dataset / Target | Status | Measured Result |
|---|---|---|---|
| **Real-world defence-news accuracy** | `backend/evaluation/annotation-worksheet.csv` (`9` candidate claims, `0` adjudicated labels) | **`NOT TESTED`** | No metrics reported — zero dual-annotated human ground truth |
| **Official source provenance expansion** | Live PIB RSS + SSRF-hardened retrieval (`fetch_phase14_pib.py`) | **`PASS`** | **`6` verified official PIB releases** (`3` MoD + `3` policy controls) in [`source-provenance-manifest.json`](../backend/evaluation/source-provenance-manifest.json); `5` newly fetched items held `unreviewed_research_only` (not ingested into active DB) |
| **Evaluation CLI schema & math** | `backend/scripts/evaluate_news.py` + `test_news_evaluation.py` | **`PASS`** | All 5 evaluator unit tests pass; strictly rejects empty/malformed/duplicate-ID inputs |
| **Cached AI model inference** | `all-MiniLM-L6-v2`, `nli-deberta-v3-small`, `dslim/bert-base-NER` | **`PASS`** | `4/4` opt-in real inference tests passed (`48.17s`) |
| **Backend & SQL query efficiency** | `pytest backend\tests -q` + `analytics_summary` + discovery dedup | **`PASS`** | **`60 passed, 4 skipped`** (`64.03s`); `analytics_summary` reduced from `16` to `<=8` SQL queries (no `ReferenceVersion` blob loads); discovery dedup batched into 1 `IN` query |
| **Frontend bundle optimization** | `frontend/vite.config.ts` (`manualChunks`) | **`PASS`** | `npx tsc --noEmit && npm run build` (`23.70s`, **0 warnings**); main `index` chunk reduced from `519.59 kB` → **`329.35 kB`** (`92.98 kB` gzip) |
| **URL risk baseline (general domain)** | UCI PhiUSIIL (`dataset 967`, CC BY 4.0, `47,409` host-grouped test rows) | **`PASS`** *(general split only)* | Accuracy `0.97427`, Macro F1 `0.97362`, Phishing P/R/F1 `0.98888 / 0.95085 / 0.96949` ([dataset-url-risk.md](dataset-url-risk.md)) — **not** defence-site accuracy |
| **News verification latency (solo CPU)** | 10 approved articles, identical verdict `Human Review Required` | **`PASS`** | 5-claim uncached: `1,821.05 ms` → **`1,165.64 ms`** (-36.0%); 5-claim repeat cached: `1,897.68 ms` → **`296.40 ms`** (-84.4%, 6.4× faster); SQL `13` → `5` |
| **Discovery queue throughput** | 20 headline-only items (isolated temp DB) | **`PASS`** | First ingest: **`42.34 ms`** (60 SQL); duplicate re-ingest: **`12.40 ms`** (20 SQL) |

---

## 2. Verified Official Source Expansion (Read-Only, Zero DB Writes)

All 6 sources verified with exact HTTPS `www.pib.gov.in` URLs, matching body `Release ID`, UTC publication timestamp, and SHA-256 hash. Copyright reuse terms: [PIB Copyright Policy](https://www.pib.gov.in/content/102_2_Copyright-Policy.aspx?reg=3&lang=1).

| Source ID | PRID | Category | Title | Published (UTC) | Local DB Status |
|---|---|---|---|---|---|
| `7a2752fe-6126-46fc-83d6-508c88af7063` | `2356119` | `defence_personnel` | Vice Admiral Rahul Vilas Gokhale assumes charge as CPS | `2026-12-28T13:44:00Z` | **`approved`** *(existing)* |
| `pib-2356769` | `2356769` | `defence_research_and_technology` | DRDO successfully flight-tests advanced version of Pinaka LRGR | `2026-12-29T15:05:00Z` | `unreviewed_research_only` |
| `pib-2356753` | `2356753` | `defence_operations_hadr` | IAF launches HADR operations across Kashmir and Ladakh | `2026-12-29T14:49:00Z` | `unreviewed_research_only` |
| `pib-2356689` | `2356689` | `official_policy_control` | ECI reviews poll-preparedness in Punjab | `2026-12-29T13:48:00Z` | `unreviewed_research_only` |
| `pib-2356735` | `2356735` | `official_policy_control` | Ministry of Mines 3rd Tranche limestone block e-auction | `2026-12-29T14:37:00Z` | `unreviewed_research_only` |
| `pib-2356717` | `2356717` | `official_policy_control` | CAQM SuVaS Steering Committee meeting | `2026-12-29T14:23:00Z` | `unreviewed_research_only` |

*Minor parser quirk noted:* `PRID=2356689` and `PRID=2356735` use two-line PIB headers where the top line landed in `ministry` and sub-headline in `title`; `PRID`, timestamps, excerpts, and SHA-256 verified cleanly.

---

## 3. Dataset & Human Annotation Readiness

- **Manifest:** [`backend/evaluation/source-provenance-manifest.json`](../backend/evaluation/source-provenance-manifest.json) (`6` verified official sources).
- **Blind dual-annotator worksheet:** [`backend/evaluation/annotation-worksheet.csv`](../backend/evaluation/annotation-worksheet.csv) (`9` real atomic candidate claims: `7` `genuine_evidence` from verified PIB releases + `2` `unverified_claim` TDF Scheme claims). **All annotator IDs, labels, justifications, timestamps, and adjudication fields are intentionally blank** (`citation_verified=false`).
- **Missing categories still needed before benchmark run:** official defence procurement, official defence recruitment notices, independent reporting (multi-domain corroboration), and clearly labeled `synthetic_alteration` counterfactuals.

---

## 4. Required Next Steps to Unlock Real-World Metrics

1. Complete independent dual annotation in `annotation-worksheet.csv` (blind to model output) and adjudicate disagreements.
2. Freeze `dev` and `test` splits before tuning thresholds.
3. Export adjudicated rows + measured system predictions to `backend/evaluation/news-reviewed.jsonl` matching [`news-record.template.json`](../backend/evaluation/templates/news-record.template.json).
4. Execute:
   ```powershell
   Set-Location backend
   .venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
   Set-Location ..
   ```
5. Publish confusion matrix, per-label precision/recall/F1, macro-F1, `false_positive_rate_for_supported`, Recall@5, citation accuracy, abstention metrics, temporal accuracy, and p95 latency alongside model revisions and hardware.
