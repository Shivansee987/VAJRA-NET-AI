# VAJRA-NET AI — Project Status

**Tagline:** Verify Intelligence. Detect Deception. Build Trust.

This status reflects checks performed in the current workspace. It is not a claim that the system is ready for public deployment or that any real-world defence claim has been verified.

## Completed features

- React, TypeScript, and Vite dashboard with recruitment, website-risk, defence-news, analytics, reports, and curator-review workflows.
- FastAPI backend with PDF text extraction, reference-document curation, approved-evidence retrieval, report generation, and database-backed analytics.
- Offline website URL risk analysis with explainable indicators and an optional trained model artifact.
- News evidence intake through curator-configured RSS/Atom feeds, a separate headline-only **News Discovery Queue** (`news_discovery_candidates` + Alembic revision `4e7f8a92b1c3`), and manual permitted excerpts. Headline-only items are never used as evidence; curators open the original URL manually, add a permitted excerpt (`ingestion_method = rss_discovery`), and must still approve the resulting pending article before claim verification. Source provenance, dates, content hashes, correction status, and review history are recorded.
- News claim review requests, separately audited curator decisions, read-only completed claim reviews (`GET /api/news/reviews/completed`) with persistent audit trails, and backend-synced review status on saved reports (`GET /api/news/reports/{report_id}/reviews`).
- Evidence-grounded claim assessment with exact sentence-level citations, abbreviation- and line-wrap-aware claim segmentation (`text_segmentation.py`), thread-safe cached embeddings/NLI results, batched NLI inference, and explicit insufficient-evidence/human-review outcomes.
- Alembic migrations, project-root-anchored SQLite URL resolution (`resolve_database_url`), and a documented PostgreSQL/pgvector deployment foundation.
- Reproducible evaluation scripts for URL risk, model annotations/inference, and manually reviewed news collections.

## Verified functionality

- Backend test suite: **59 passed, 4 skipped** (84.11s), covering UTF-8 BOM RSS XML, headline-only discovery queue parsing/deduplication/enrichment/dismissal/auth/approved-only retrieval, Alembic migration schema including `news_discovery_candidates`, redirect diagnostics, stopword filtering, relevance gating, sentence-level passage citation, claim segmentation for wrapped/abbreviated factual sentences, batched NLI + hashed NLI cache, embedding cache reuse, completed claim reviews persistence/auth/refresh/verdict preservation, and working-directory-independent `DATABASE_URL` normalization.
- Frontend TypeScript check and production build (`npm run build`): **passed** (29.55s). Vite reports a main-chunk size warning (`index-BsvMhBQj.js`, 519.59 kB, over 500 KB); the build succeeds.
- Live configured PIB English RSS feed (`pib-english-releases` in local `.env` with `NEWS_FEED_ALLOWED_HOSTS=www.pib.gov.in`) verified read-only via `fetch_configured_feed_entries()`: **20 total entries**, **0 excerpt-bearing articles**, **20 headline-only discovery candidates**, **0 invalid URLs**, **0 incomplete entries**. No article content was fabricated and no linked release pages were fetched automatically.
- Live official PIB RSS feed diagnosed on 2026-12-28:
  - The RSS directory URL listed by PIB (`https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3`) returns **HTTP 301** to `https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3`, which returns **HTTP 302** to `/RssMain.aspx?ModId=6&Lang=2&Regid=3&reg=48` (Hindi regional feed) because `reg=` is omitted. Both are blocked by `follow_redirects=False`.
  - The canonical non-redirecting English RSS endpoint (`https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3`) returned **HTTP 200 `text/xml`** (20 items), but each `<item>` contains only `<title>` and `<link>` with no `<description>`, `<summary>`, `<content>`, or `<pubDate>`. The feed parser now strips UTF-8 BOMs, reports `skipped_missing_excerpt`, includes redirect HTTP status/location in errors, and warns operators instead of silently dropping items or scraping linked pages.
  - PIB Copyright Policy (`https://www.pib.gov.in/content/102_2_Copyright-Policy.aspx?reg=3&lang=1`) explicitly allows free accurate reproduction without prior approval (excluding third-party material) with prominent source acknowledgment.
- One genuine Ministry of Defence announcement from that live RSS feed (`PRID=2356119`, *"VICE ADMIRAL RAHUL VILAS GOKHALE ASSUMES CHARGE AS CONTROLLER PERSONNEL SERVICES"*, `https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1`, published `2026-12-28T13:44:00Z`, retrieved `2026-12-28T20:23:24.562672Z`, SHA-256 `5fb6592e39c172110f8636b9c2a325ec31ab4ca1dc5ff3605e91b547df88e17f`) was ingested into `backend/var/vajra_net.db` (`id: 7a2752fe-6126-46fc-83d6-508c88af7063`) and subsequently approved by curator review (`review_status = approved`, `correction_status = none_known`, `reviewed_at = 2026-12-29T13:43:51.733883`).
- Human claim-review state in `backend/var/vajra_net.db` was preserved untouched: 1 claim review request (`05c804b9-b083-462a-8ff8-b8fa0da0710e`) remains `pending` with `news.claim_review.requested` in `audit_events` and no `news.claim_review.completed` event yet.
- News verification performance profile (solo runs, 10 approved articles, identical verdict `Human Review Required`): repeat 5-claim requests improved from **`1,897.68 ms` → `296.40 ms` (-84.4%, 6.4× faster)**, first-seen 5-claim requests from **`1,821.05 ms` → `1,165.64 ms` (-36.0%)**, repeat 1-claim requests from **`314.25 ms` → `141.33 ms` (-55.0%)**, SQL queries per 5-claim request from **`13` → `5`**, repeat NLI time from **`783.11 ms` → `0.15 ms`**, and repeat MiniLM embedding time from **`916.44 ms` → `44.96 ms`**.
- Claim verification checks against real cached models (`sentence-transformers/all-MiniLM-L6-v2` and `cross-encoder/nli-deberta-v3-small`):
  - Against the real local database while the article is `pending`: both the factual claim and an unsupported claim returned **Insufficient Evidence** with 0 retrieved evidence items.
  - Against an isolated temporary database after simulated approval (leaving the real database `pending`):
    - Discovered and fixed a real-world NLI issue where feeding the full multi-paragraph press release caused `cross-encoder/nli-deberta-v3-small` to predict `insufficient` (`0.9942`) on the exact factual claim and `insufficient` (`0.9932`) on a contradicted claim.
    - After adding stopword filtering, a lexical relevance gate, and best-matching sentence-level passage extraction in `backend/app/services/news_evidence.py`:
      - Factual claim: NLI `supported` (`0.9814`, retrieval similarity `0.802965`), exact sentence cited with source URL, publication/retrieval timestamps, and SHA-256; final verdict **Human Review Required** (single source and explicit year `2026`).
      - Contradicted claim (*"retired from the Indian Navy on 28 Dec 2026"*): NLI `contradicted` (`0.9973`), exact sentence cited; final verdict **Human Review Required**.
      - Unrelated unsupported claim (*"submarine leasing agreement with Argentina at the Arctic summit"*): **Insufficient Evidence** (0 evidence).
      - Loosely related unsupported claim (*"Indian Air Force inducted a new squadron in Tezpur"*): **Insufficient Evidence** (0 evidence, blocked by relevance gate to prevent high-confidence false NLI contradictions).
- Previously verified (not re-run in this session): opt-in cached model inference tests (`4 passed`), `npm audit --audit-level=high` (`0 vulnerabilities`), and Python `pip check` (`no broken requirements`).
- No Git commands, staging, commits, or pushes were performed.

## Unvalidated functionality

- The single claim-review request (`05c804b9-b083-462a-8ff8-b8fa0da0710e`) in `backend/var/vajra_net.db` remains **`pending`** awaiting a curator decision on `/news-review`. A duplicate empty SQLite file (`backend/backend/var/vajra_net.db`) created earlier by a relative `DATABASE_URL` was preserved untouched; `resolve_database_url()` now anchors relative SQLite paths to the repository root so future startups use `backend/var/vajra_net.db` regardless of working directory.
- Alternative official Indian defence endpoints probed on 2026-12-28 did not expose direct RSS/Atom XML (`www.mod.gov.in/rss.xml` and `/feed` returned HTML SPA shells; `www.ddpmod.gov.in/press-releases` and `www.drdo.gov.in/rss.xml` returned HTTP 404; `ddnews.gov.in` timed out on TLS handshake; `newsonair.gov.in/feed/` timed out on read).
- Because the live PIB RSS feed omits `<description>`/`<pubDate>`, automated RSS ingestion cannot populate body excerpts without either a summary-bearing official feed or curator-reviewed manual excerpt submission.
- PostgreSQL/pgvector migrations and runtime were not validated against a live PostgreSQL server.
- Docker deployment, TLS termination, production load, backup/restore, and public operation were not performed.
- No licensed news API provider adapter or credentials are configured.
- The news evaluator has not been run against an independently reviewed multi-article real-world collection; therefore no benchmark classification or citation metrics are claimed.
- Four model tests are skipped by the regular pytest run unless enabled with `VAJRA_RUN_MODEL_TESTS=1`.

## Security and dependency notes

- URL risk analysis is offline and does not visit submitted URLs. Manual source URLs are provenance only; configured feed retrieval is restricted to curator-configured HTTPS hosts and bounded responses.
- Feed fetching still requires deployment-level outbound egress controls; DNS is checked before the HTTP client independently resolves the host.
- Curator access uses a shared environment-configured key, not individual identity or production-grade IAM. Rate limiting is process-local.
- Python dependency audits of both `requirements.txt` and `requirements-ai.txt` reported **one unresolved advisory**, `CVE-2026-137940`, affecting Pillow 13.0.0; no fixed version was listed by the audit tool. See [docs/security.md](docs/security.md). Do not treat dependency status as clean.
- No production credentials are included. Public deployment has not been performed.

## Known limitations and remaining real-world requirements

1. Configure only verified, permitted official/public feeds after reviewing source terms; do not treat the documented example feed URL as valid.
2. Obtain any required licensed-news API access and implement an approved provider adapter if needed.
3. Curate a permissioned, source-verified news collection with independent annotations, adjudication, temporal labels, and separated genuine evidence, synthetic alterations, and unverified claims before reporting evaluation metrics.
4. Add deployment-grade identity/roles, distributed rate limiting, outbound egress enforcement, centralized audit monitoring, secret rotation, and operational backup/restore procedures before public use.
5. Validate PostgreSQL migrations, container deployment, and production security controls in a controlled environment.
6. Monitor the Pillow advisory and update the dependency when a verified fixed release is available.

The platform's model scores and retrieval ranks are not proof of authenticity. Evidence absence does not mean a claim is false. Curator review and source verification remain necessary.

## Local startup

Run these commands from the repository root in PowerShell. For initial setup, see [README.md](README.md).

```powershell
# Backend (after creating backend\.venv and installing requirements)
Copy-Item .env.example .env
# Set CURATOR_API_KEY to a private random value in .env.
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Default local addresses are `http://127.0.0.1:5173/` and `http://127.0.0.1:8000/api`; health check: `http://127.0.0.1:8000/api/health`.
