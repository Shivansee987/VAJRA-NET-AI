# VAJRA-NET AI — Phase 12 Validation Report

**Date:** 2026-12-29 · **Repository:** `C:\VAJRA-NET AI` · **Branch:** `main`

This report distinguishes **live database observations** (read-only), **temporary database tests** (isolated copies), **automated test results**, and **human decisions still pending**. No active database records, approved evidence, or historical migration files were modified. No Git mutation commands were run and no deployment was performed.

---

## A. Current Project State

| Component | Status | Verified Observation |
|---|---|---|
| Active SQLite DB | **PASS** *(live observation)* | `backend/var/vajra_net.db`, SHA-256 `90a3dfdaa63d6a71ff1b7dff58c933d6a235972df41f519b0c73fb6a60164063` (unchanged before and after Phase 12) |
| Tables & `alembic_version` | **PASS** *(live observation)* | 10 application tables present; `alembic_version` remains empty (`0` rows) |
| Expected Alembic head | **PASS** *(inspection)* | `4e7f8a92b1c3` (chain: `091a8a3f036d` → `3c6d9b21a7f4` → `4e7f8a92b1c3`) |
| Existing approved evidence | **PASS** *(live observation)* | 1 approved PIB release (`7a2752fe-6126-46fc-83d6-508c88af7063`, `PRID=2356119`, untouched) |
| Existing pending Human Reviews | **PASS** *(live observation)* | 3 reviews, all `review_status = pending`, `reviewer_decision = null`, `reviewed_at = null` |
| Backup file | **PASS** *(live observation)* | `backups/vajra_net_backup_20261229T153904Z.db` (SHA-256 matches `6feede8b0dc612c42af0522d33be530d48fe55611349d8040fa16888847c55ed`) |

---

## B. Three Human Review Audit Findings *(Live Read-Only — Human Decisions Pending)*

| Review ID | Report ID & Claim Index | AI Verdict | Evidence Count | Segmentation Check | Classification | Curator Recommendation |
|---|---|---|---:|---|---|---|
| `05c804b9-b083-462a-8ff8-b8fa0da0710e` | `8ddb7cdb-50e9-474a-a45c-b79cdb89db9d` (index `0`) | Report: `Human Review Required` · Claim: `human_review_required` (NLI `supported`, `0.9939`, sim `0.8207`) | `1` (PIB `PRID=2356119`, pub `2026-12-28T13:44:00`) | **Pre-fix line-wrap split** (stored `'Vice Admiral Rahul Vilas Gokhale assumed charge'`; dropped role & `28 December 2026`, so `explicit_year_mentions: []`). Current `split_sentences()` outputs **1 complete sentence**. | **Malformed / Requires fresh verification** | Leave unmodified automatically. Curator should record `needs_more_evidence` or `insufficient` noting pre-fix fragmentation, then re-verify the full sentence on `/news`. |
| `7faeff43-b40b-47fa-b054-cf381e800b60` | `5577a4b0-65ab-432d-b44c-be7065d40653` (index `0`) | Report: `Insufficient Evidence` · Claim: `insufficient` | `0` | **Clean** (matches current `split_sentences()` verbatim; complete standalone TDF Scheme financial-support sentence). | **Insufficient evidence** | Record `insufficient` or `needs_more_evidence` until an authorized official DRDO/TDF primary source is manually reviewed and approved. |
| `c7ef8d59-11dd-47b4-b145-abe95b6154f6` | `5577a4b0-65ab-432d-b44c-be7065d40653` (index `1`) | Report: `Insufficient Evidence` · Claim: `insufficient` | `0` | **Clean** (matches current `split_sentences()` verbatim; complete standalone TDF Scheme Service HQ requirements sentence). | **Insufficient evidence** | Record `insufficient` or `needs_more_evidence` until an authorized official DRDO/TDF primary source is manually reviewed and approved. |

> **Safety confirmation:** None of the three reviews were approved, rejected, or modified. All decisions remain pending authorized human curator action.

---

## C. Backup Restoration Results *(Temporary Database Test)*

| Check | Status | Actual Result |
|---|---|---|
| Backup file exists | **PASS** | `C:\VAJRA-NET AI\backups\vajra_net_backup_20261229T153904Z.db` |
| Backup SHA-256 matches expected | **PASS** | `6feede8b0dc612c42af0522d33be530d48fe55611349d8040fa16888847c55ed` |
| Backup `PRAGMA integrity_check` | **PASS** | `["ok"]` |
| Backup `PRAGMA foreign_key_check` | **PASS** | `[]` (0 violations) |
| Restore via `sqlite3.Connection.backup()` to temp DB | **PASS** | `253,952` bytes restored to isolated scratch path (original backup and active DB never overwritten) |
| Restored DB opens & passes integrity / FK checks | **PASS** | `PRAGMA integrity_check = ["ok"]`, `PRAGMA foreign_key_check = []` |
| All 10 table counts match backup | **PASS** | `alembic_version: 0`, `audit_events: 14`, `news_claim_reviews: 3`, `news_discovery_candidates: 0`, `news_evidence_articles: 1`, `news_verification_reports: 7`, `reference_chunks: 0`, `reference_versions: 0`, `verification_reports: 0`, `website_risk_reports: 2` |
| Approved evidence & pending reviews preserved | **PASS** | Exact IDs match |

---

## D. Alembic Baseline Dry-Run Results *(Temporary Restored Copy Only)*

| Check | Status | Actual Result |
|---|---|---|
| Isolated DB URL confirmed (`phase12_restored_dryrun.db`) | **PASS** | Active DB path asserted absent from temp URL before calling Alembic |
| `alembic stamp 4e7f8a92b1c3` on temp copy | **PASS** | `alembic_version` changed `[]` → `["4e7f8a92b1c3"]` (`1` row) |
| All other 9 table counts unchanged | **PASS** | Exact match |
| Approved evidence & pending reviews unchanged | **PASS** | Exact IDs match |
| Post-stamp `integrity_check` & `foreign_key_check` | **PASS** | `["ok"]` and `[]` |
| Active DB untouched byte-for-byte | **PASS** | SHA-256 `90a3dfdaa63d6a71ff1b7dff58c933d6a235972df41f519b0c73fb6a60164063` identical before & after; active `alembic_version` still `[]` |
| Historical migration DDL modification | **SKIPPED** | `091a8a3f036d_initial_schema.py:125` unconditional SQLite HNSW index left unmodified pending explicit authorization |
| `upgrade` / `downgrade` / live `AUTO_CREATE_SCHEMA` change | **SKIPPED** | Not authorized for Phase 12 |

---

## E. Database Integrity Checks

- **Live DB (`backend/var/vajra_net.db`):** `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = []`, SHA-256 unchanged.
- **Schema notes (from Phase 9 read-only diff):** 0 missing tables, 0 extra tables, 100% matching columns/PKs/FKs across all 10 tables; 3 non-breaking DDL differences remain between `create_all()` and Alembic (`ix_reference_chunks_embedding_hnsw` PostgreSQL-only guard mismatch, and duplicate table-level `UNIQUE` + unique index on `content_hash`/`discovery_hash`).

---

## F. Evaluation Preparation *(Templates Only — `PASS`)*

Created empty reusable templates under [`backend/evaluation/templates/`](../backend/evaluation/templates/) matching [`backend/scripts/evaluate_news.py`](../backend/scripts/evaluate_news.py) and [`docs/real-world-evaluation-protocol.md`](real-world-evaluation-protocol.md):

- `backend/evaluation/templates/README.md` — directory layout, annotation instructions, independent checklist, adjudication procedure, execution command.
- `backend/evaluation/templates/news-record.template.json` — single-record JSON schema example.
- `backend/evaluation/templates/source-provenance-manifest.template.json` — official source metadata manifest template.
- `backend/evaluation/templates/annotation-worksheet.template.csv` — dual-annotator blind worksheet headers.

No defence news, official statements, ground-truth labels, citations, or evaluation metrics were fabricated.

---

## G. Backend Test Results *(Automated)*

- `backend\.venv\Scripts\python.exe -m pytest backend\tests -q`: **`PASS` — 59 passed, 0 failed, 4 skipped** (`75.59s`).
- *Skipped in default suite:* 4 opt-in tests in `test_model_inference.py` (passed separately earlier: `4 passed`, `57.20s` with `VAJRA_RUN_MODEL_TESTS=1`).

---

## H. Frontend Build Results *(Automated)*

- `npx tsc --noEmit && npm run build`: **`PASS`** (`28.42s`, `2415 modules`).
- **Build warning:** `dist/assets/index-BsvMhBQj.js` is **`519.59 kB`** (`gzip: 154.78 kB`) — exceeds Vite's 500 kB chunk warning threshold.

---

## I. Security Findings

- **PASS:** Zero secrets exposed, no active DB mutation, no auto-approved evidence or reviews, strict SSRF/auth/rate-limit/XSS protections preserved.
- **FAIL (open advisory):** `pillow 13.0.0` remains affected by **`CVE-2026-137940`** (no vendor fix listed by `pip-audit`).
- **Residual production risks:** shared `CURATOR_API_KEY` (not per-user IAM/MFA), process-local rate limiting, pre-request DNS check requiring deployment-level outbound egress allowlisting.

---

## J. Remaining Production Blockers

1. **3 pending Human Reviews** awaiting manual curator decisions on `/news-review` (`05c804b9-...` recommended for fresh single-claim verification; `7faeff43-...` and `c7ef8d59-...` lack approved TDF/DRDO evidence).
2. **Active DB Alembic baseline not yet executed** (`alembic_version` empty in `backend/var/vajra_net.db`; dry run passed on isolated copy, awaiting explicit authorization to baseline live DB and guard the SQLite HNSW DDL).
3. **Unresolved Pillow advisory** (`CVE-2026-137940`).
4. **No independently annotated real-world defence-news evaluation corpus** (`NOT TESTED` — templates ready).
5. **No live PostgreSQL/pgvector, Docker, TLS, load, or production IAM/MFA/RBAC validation** (`NOT TESTED`).
6. **Stray empty DB file** (`backend/backend/var/vajra_net.db`) preserved untouched on disk.

**Production readiness:** **NOT production-ready** — suitable as a validated, backed-up local research prototype.
