# VAJRA-NET AI — Final Project Demo Guide

**Tagline:** Verify Intelligence. Detect Deception. Build Trust.

> **Disclaimer:** VAJRA-NET AI is an independent local research prototype, not affiliated with the Indian Armed Forces or any government authority. Model scores and retrieval ranks are not proof of authenticity; evidence absence always yields **Insufficient Evidence**.

---

## 1. Safe Local Startup (PowerShell, Repository Root)

- **Terminal 1 (Backend API):**
  ```powershell
  backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
  ```
  Health check: `http://127.0.0.1:8000/api/health` · OpenAPI: `http://127.0.0.1:8000/docs` · Models: `http://127.0.0.1:8000/api/models/status`.
  *(Relative SQLite paths automatically resolve to `backend/var/vajra_net.db` regardless of working directory.)*
- **Terminal 2 (Frontend UI):**
  ```powershell
  Set-Location frontend
  npm run dev
  ```
  Open `http://127.0.0.1:5173/`. Keep `CURATOR_API_KEY` private in `.env` — never show it in screenshots or slides.

---

## 2. Reproducible 8-Module Demo Matrix

| # | Demo Module | Objective | Setup / Input | Expected Result | Validation Status | Known Limitations |
|---:|---|---|---|---|---|---|
| 1 | **Dashboard** (`/dashboard`) | Show live database-backed overview & evidence-first policy | Backend running | Live counts only; zero simulated/seeded data | **PASS** *(owner browser QA + API tests)* | Local SQLite default |
| 2 | **Recruitment Verification** (`/recruitment`) | Verify PDF extraction, missing fields & approved-only citation | Upload synthetic notice PDF (`<=10 MB`) | Extracted fields, missing markers, `Insufficient Evidence` without matching approved ref (no file retained) | **PASS** *(automated PDF tests)* | Tesseract OCR optional; rules uncalibrated |
| 3 | **Phishing Detection** (`/website-risk`) | Demonstrate offline URL risk + redacted storage | Submit `http://user:pass@192.0.2.1/login?token=demo` | `High Risk`, credentials/path/query redacted, separate uncalibrated UCI Logistic Regression output, PDF export | **PASS** *(automated tests + live DB reports)* | Does not inspect live site/TLS/domain ownership |
| 4 | **Defence News Verification** (`/news`) | Show wrapped-sentence fix, single-source escalation & abstention | **(a)** `"Vice Admiral Rahul Vilas Gokhale assumed charge\nas Controller Personnel Services on 28 December 2026."` **(b)** `"India signed a submarine leasing agreement with Argentina at the Arctic summit."` | **(a)** `1` complete claim → `Human Review Required` (single source + year `2026`); **(b)** `Insufficient Evidence` (`0` evidence) | **PASS** *(automated + real model tests + live DB)* | `0` independent dual-annotated benchmark labels |
| 5 | **Evidence Citations** (`/news` + PDF) | Demonstrate exact verbatim citation & SHA-256 provenance | Inspect cited block on **(a)** above & download PDF | Verbatim passage, `www.pib.gov.in` link, UTC pub/retrieval dates, `correction_status: none_known`, SHA-256 | **PASS** *(automated + real model tests)* | Only `1` real approved source in active DB (`PRID=2356119`) |
| 6 | **PIB Headline Discovery** (`/news-review`) | Show SSRF-safe RSS ingestion for headline-only feeds | Enter `CURATOR_API_KEY`, click **Fetch feed to pending queue** on `pib-english-releases` *(use isolated DB if avoiding live writes)* | `20` `pending · discovery only` candidates; `0` fabricated excerpts; re-fetch deduplicates all `20` | **PASS** *(automated + live read-only RSS)* | Linked pages never auto-fetched; curator adds permitted excerpts manually |
| 7 | **Human Review & Completed Reviews** (`/news-review` & `/news`) | Show attested approval, audit history & verdict separation | Inspect `Claim review queue`, `Completed Reviews`, and reload `/news?report=<id>` | Original AI verdict preserved separately from human decision; completed reviews & audit persist across refresh | **PASS** *(automated tests)* · `3` live reviews **pending** | Shared `CURATOR_API_KEY` (not per-user IAM) |
| 8 | **Analytics & Reports** (`/analytics`, `/reports`) | Show aggregated metrics, filters & downloadable PDFs | Open `/analytics`, filter `/reports` by module/status | Persisted DB counts incl. `Pending discovery candidates`, live model badges, PDF downloads | **PASS** *(automated tests)* | Single-process rate limiting; Vite `519.59 kB` chunk warning |

---

## 3. Verification CLI Commands

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q                 # 59 passed, 4 skipped
$env:VAJRA_RUN_MODEL_TESTS="1"; backend\.venv\Scripts\python.exe -m pytest backend\tests\test_model_inference.py -v  # 4 passed
Set-Location frontend; npx tsc --noEmit; npm run build                      # PASS (519.59 kB warning)
```

---

## 4. Safety Reminders During Presentation
- Do **not** approve/reject real pending reviews unless you intend to record a genuine curator decision.
- Do **not** commit `.env`, `backend/var/*.db`, or `backups/*.db` (all git-ignored).
- State clearly during Q&A that real-world news accuracy is **`NOT TESTED`** until `backend/evaluation/annotation-worksheet.csv` is independently dual-annotated and adjudicated.
