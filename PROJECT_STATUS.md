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
- Alembic migrations (PostgreSQL-guarded `ix_reference_chunks_embedding_hnsw` in `091a8a3f036d`), project-root-anchored SQLite URL resolution (`resolve_database_url`), PostgreSQL connection pooling (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `pool_pre_ping=True`), and documented PostgreSQL/pgvector deployment foundation.
- Deployment & security hardening foundation: Redis-backed distributed rate limiting (`REDIS_URL`) with automatic process-local fallback and combined IP + token-fingerprint keys, `AUTH_MODE` (`shared_key` default + `oidc_jwt` fail-closed hook with `CuratorIdentity`), structured JSON logging (`LOG_FORMAT=json`), `X-Request-ID`, secret redaction (`observability.py`), `GET /api/ready` + `GET /api/metrics`, non-root `frontend/Dockerfile` (`nginxinc/nginx-unprivileged:1.27-alpine`), hardened `docker-compose.yml` (internal network, `redis:7-alpine`, `read_only`, resource limits), and `deploy/nginx-tls.conf` + `deploy/egress-allowlist.nft` templates.
- Reproducible evaluation scripts for URL risk, model annotations/inference, and manually reviewed news collections.

## Verified functionality

- Backend test suite (`pytest backend\tests -q`): **62 passed, 4 skipped** (124.94s), covering recruitment verification, URL phishing detection, news evaluation, RSS feed parsing, UTF-8 BOM handling, headline-only discovery queue parsing/batched deduplication/enrichment/dismissal/auth/approved-only retrieval, SQLite + PostgreSQL offline Alembic migration DDL (`ix_reference_chunks_embedding_hnsw` dialect guard), claim segmentation, batched NLI + hashed NLI cache, embedding cache reuse, completed claim reviews persistence/auth/refresh/verdict preservation, HTTP security headers, `/api/ready` + `/api/metrics` + secret redaction + Redis rate-limit fallback, `analytics_summary` query efficiency (<=8 SQL queries, no blob loading), and working-directory-independent `DATABASE_URL` normalization.
- Opt-in real AI model inference tests (`VAJRA_RUN_MODEL_TESTS=1 pytest backend\tests\test_model_inference.py -v`): **4 passed** (78.88s) against cached `all-MiniLM-L6-v2`, `nli-deberta-v3-small`, and `dslim/bert-base-NER`.
- Isolated E2E validation script (`e2e_validation.py`, temp SQLite DB, runtime DB untouched): all **6 discovery workflow tests (A–F)** and all **11 Human Review positive/negative checks** passed (missing/invalid key `401`, missing attestations `422`, invalid ID `404`, duplicate approval `409`, dismissed-candidate enrichment `409`, invalid URL `422`, oversized excerpt `422`, malformed payload `422`, pending exclusion before approval).
- Frontend TypeScript check and production build (`npx tsc --noEmit && npm run build`): **passed** (`7.76s`, **0 warnings**, `index-D3sdrUTO.js` `339.96 kB` / `94.50 kB` gzip, `index-DfG6hanU.css` `34.38 kB` / `7.85 kB` gzip).
- **Indian Defence Intelligence Command Centre Frontend** ([docs/brand-identity.md](docs/brand-identity.md), [docs/ui-ux-redesign-report.md](docs/ui-ux-redesign-report.md)): Implemented exact Dark Defence (`#07131D` / `#0B1A23` / `#142C2C` / `#19302D` / `#66DED9` / `#91C9A0` / `#E89B4B`) and Light Defence (`#F4F3EC` / `#F0F1EB` / `#F8F8F3` / `#425F36` / `#617A4C` / `#B8753C` / `#DDE5D7`) themes with anti-flash `index.html` theme-init script, dedicated `dark-defence-landscape.webp` and `light-defence-landscape.webp` assets in `frontend/public/brand/`, collapsible `78px`/`224px` `DefenceSidebar`, `DefenceHeader`, `VerificationProtocol`, 4-stage verification workflow, and `DefenceUI` component library (`frontend/src/components/DefenceUI.tsx`). Live browser visual QA across `375px`/`768px`/`1366px` remains pending manual check.
- Deployment & operations runbook suite created: [docs/deployment-architecture.md](docs/deployment-architecture.md), [docs/staging-deployment-guide.md](docs/staging-deployment-guide.md), [docs/production-security-checklist.md](docs/production-security-checklist.md), and [docs/database-migration-runbook.md](docs/database-migration-runbook.md).
- Live Docker, PostgreSQL/pgvector, Redis, Nginx TLS, and staging infrastructure: **`NOT TESTED`** (`docker`, `psql`, `redis-server`, and `nginx` are not installed in this Windows environment).
- Fresh SQLite backup created & verified (`backups/vajra_net_backup_20261229T170340Z.db`, `253,952` bytes, SHA-256 `6feede8b0dc612c42af0522d33be530d48fe55611349d8040fa16888847c55ed`, `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = []`, all 10 table counts match active DB). Active DB `backend/var/vajra_net.db` remains untouched (`alembic_version = []`, 1 approved article, 3 pending reviews).
- Phase 12 backup restore drill & isolated Alembic baseline dry run ([docs/phase12-validation-report.md](docs/phase12-validation-report.md)): verified `backups/vajra_net_backup_20261229T153904Z.db` SHA-256 (`6feede8b0dc612c42af0522d33be530d48fe55611349d8040fa16888847c55ed`), restored cleanly into a temp DB (`PRAGMA integrity_check = ok`, `foreign_key_check = []`, all 10 table counts match), and stamped `4e7f8a92b1c3` on the **temp copy only** (active DB confirmed byte-identical before and after: SHA-256 `90a3dfdaa63d6a71ff1b7dff58c933d6a235972df41f519b0c73fb6a60164063`, `alembic_version` still empty).
- Phase 12 decision-support audit of all 3 pending reviews (read-only, untouched): `05c804b9-b083-462a-8ff8-b8fa0da0710e` classified **Malformed / Requires fresh verification** (pre-fix line-wrap split); `7faeff43-b40b-47fa-b054-cf381e800b60` and `c7ef8d59-11dd-47b4-b145-abe95b6154f6` (TDF Scheme claims) have clean segmentation and **0 approved evidence excerpts** (**Insufficient evidence**).
- Real-world evaluation protocol & empty templates created in [docs/real-world-evaluation-protocol.md](docs/real-world-evaluation-protocol.md) and `backend/evaluation/templates/`, aligned with `backend/scripts/evaluate_news.py` (no fabricated records or metrics).
- Final B.Tech CSE documentation suite completed: [docs/final-project-report.md](docs/final-project-report.md), [docs/final-security-assessment.md](docs/final-security-assessment.md), [docs/final-evaluation-report.md](docs/final-evaluation-report.md), and [docs/final-project-demo-guide.md](docs/final-project-demo-guide.md).
- Official PIB source expansion verified read-only via SSRF-hardened `fetch_phase14_pib.py` (zero DB writes, zero auto-approval): **6 total verified official PIB releases** recorded in [backend/evaluation/source-provenance-manifest.json](backend/evaluation/source-provenance-manifest.json) (3 MoD: `PRID=2356119` [approved in DB], `PRID=2356769` DRDO Pinaka LRGR, `PRID=2356753` IAF HADR; plus 3 policy controls: `2356689`, `2356735`, `2356717`). The 5 newly retrieved releases remain `unreviewed_research_only`. [backend/evaluation/annotation-worksheet.csv](backend/evaluation/annotation-worksheet.csv) holds 9 real unannotated candidate claims (all labels blank). **Real-world accuracy: `NOT TESTED`**.
- `fetch_phase14_pib.py` offline security & parser test suite: **36 passed** (`0.36s`); live read-only check on `PRID=2356119` succeeded (`HTTP 200`, `prid_match=true`, `verified_identity=true`, zero warnings).
- Active SQLite DB & backup re-verified read-only: `backend/var/vajra_net.db` (`PRAGMA integrity_check = ok`, `foreign_key_check = []`, `alembic_version = []`, `news_evidence_articles: 1`, `news_claim_reviews: 3`, `news_verification_reports: 7`, `website_risk_reports: 2`, `audit_events: 14`, `news_discovery_candidates: 0`); `backups/vajra_net_backup_20261229T153904Z.db` (`integrity_check = ok`, SHA-256 `6feede8b0dc612c42af0522d33be530d48fe55611349d8040fa16888847c55ed`).
- Dependency checks re-verified: `npm audit --audit-level=high` (**0 vulnerabilities**), `pip check` (**no broken requirements**), and `pip-audit -r requirements.txt` (**1 unresolved advisory**: `pillow 13.0.0`, `CVE-2026-137940`, no fix version listed).
- FastAPI HTTP security headers middleware added in `backend/app/main.py` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`).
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
- Runtime E2E validation benchmarks (isolated temp SQLite DB, OS-cache-warm cached models): 20-item discovery ingest **`42.34 ms`** (60 SQL queries), 20-item duplicate re-ingest **`12.40 ms`** (20 SQL queries), all-3 model load **`4,122.93 ms`**, `GET /api/health` **`9.45 ms`** (1 SQL), `GET /api/analytics/summary` **`33.71 ms`** (16 SQL), `GET /api/news/articles` **`8.77 ms`** (1 SQL), `GET /api/news/discovery-queue` **`7.80 ms`** (1 SQL), 1-claim verify uncached **`233.02 ms`** (`processing_ms: 214.78 ms`, 5 SQL), 1-claim verify cached **`118.49 ms`** (`processing_ms: 84.67 ms`, 5 SQL).
- Previously verified (earlier solo runs): 5-claim repeat verification improved from **`1,897.68 ms` → `296.40 ms` (-84.4%)**.
- Interactive browser UI end-to-end tests: **not run** (no browser automation tool installed in this workspace); static TypeScript, build, XSS, link, and iframe sandbox checks passed.
- No Git commands, staging, commits, or pushes were performed.

## Unvalidated functionality

- Three claim-review requests in `backend/var/vajra_net.db` remain **`pending`** awaiting human curator decisions on `/news-review` (including pre-fix fragment `05c804b9-b083-462a-8ff8-b8fa0da0710e`, recommended for fresh single-claim verification). A duplicate empty SQLite file (`backend/backend/var/vajra_net.db`) created earlier by a relative `DATABASE_URL` was preserved untouched; `resolve_database_url()` now anchors relative SQLite paths to the repository root so future startups use `backend/var/vajra_net.db` regardless of working directory.
- Alternative official Indian defence endpoints probed on 2026-12-28 did not expose direct RSS/Atom XML (`www.mod.gov.in/rss.xml` and `/feed` returned HTML SPA shells; `www.ddpmod.gov.in/press-releases` and `www.drdo.gov.in/rss.xml` returned HTTP 404; `ddnews.gov.in` timed out on TLS handshake; `newsonair.gov.in/feed/` timed out on read).
- Because the live PIB RSS feed omits `<description>`/`<pubDate>`, automated RSS ingestion cannot populate body excerpts without either a summary-bearing official feed or curator-reviewed manual excerpt submission.
- The runtime SQLite database (`backend/var/vajra_net.db`) has all 10 tables created via `AUTO_CREATE_SCHEMA=true` (`create_all()`), so `alembic_version` is currently empty (`0` rows). Phase 9 read-only schema diff against Alembic head `4e7f8a92b1c3` confirmed **0 missing tables, 0 extra tables, and 100% matching columns, PKs, and FKs**, with 3 DDL-level differences: (1) `091a8a3f036d_initial_schema.py` creates `ix_reference_chunks_embedding_hnsw` unconditionally on SQLite while `models.py` restricts it with `.ddl_if(dialect="postgresql")`; (2) `news_evidence_articles.content_hash` and `news_discovery_candidates.discovery_hash` enforce uniqueness via unique indexes under `create_all()` rather than duplicate table-level `UNIQUE` constraints + unique indexes under Alembic. Do **not** run `alembic upgrade head` directly on the live DB without backing up and baselining first.
- PostgreSQL/pgvector migrations and runtime were not validated against a live PostgreSQL server.
- Docker deployment, TLS termination, production load, backup/restore, and public operation were not performed.
- No licensed news API provider adapter or credentials are configured.
- The news evaluator has not been run against an independently reviewed multi-article real-world collection; **real-world accuracy is `NOT TESTED`** (`0` adjudicated ground-truth labels in `backend/evaluation/annotation-worksheet.csv`).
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
