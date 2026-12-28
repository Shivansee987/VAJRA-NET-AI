# VAJRA-NET AI — Project Status

**Tagline:** Verify Intelligence. Detect Deception. Build Trust.

This status reflects checks performed in the current workspace. It is not a claim that the system is ready for public deployment or that any real-world defence claim has been verified.

## Completed features

- React, TypeScript, and Vite dashboard with recruitment, website-risk, defence-news, analytics, reports, and curator-review workflows.
- FastAPI backend with PDF text extraction, reference-document curation, approved-evidence retrieval, report generation, and database-backed analytics.
- Offline website URL risk analysis with explainable indicators and an optional trained model artifact.
- News evidence intake through curator-configured RSS/Atom feeds and manual permitted excerpts. New evidence remains pending until curator review; source provenance, dates, content hashes, correction status, and review history are recorded.
- News claim review requests and separately audited curator decisions.
- Evidence-grounded claim assessment with source citations and explicit insufficient-evidence/human-review outcomes.
- Alembic migrations, local SQLite support, and a documented PostgreSQL/pgvector deployment foundation.
- Reproducible evaluation scripts for URL risk, model annotations/inference, and manually reviewed news collections.

## Verified functionality

- Backend test suite: **49 passed, 4 skipped**.
- Opt-in cached model inference tests: **4 passed**.
- Frontend TypeScript check and production build: **passed**. Vite reports a main-chunk size warning (over 500 KB); the build succeeds.
- `npm audit --audit-level=high`: **0 vulnerabilities**.
- Python `pip check`: **no broken requirements**.
- SQLite migration and news/review workflows are covered by automated tests.
- No Git staging, commit, push, reset, clean, or checkout operation was performed.

## Unvalidated functionality

- A live official Indian defence feed was not successfully accessed: the PIB endpoint attempt returned **HTTP 403**. No real article was ingested as a result.
- RSS retrieval was exercised with test fixtures, not a successfully retrieved live official feed.
- PostgreSQL/pgvector migrations and runtime were not validated against a live PostgreSQL server.
- Docker deployment, TLS termination, production load, backup/restore, and public operation were not performed.
- No licensed news API provider adapter or credentials are configured.
- The news evaluator has not been run against an independently reviewed real-world collection; therefore no real-world news classification or citation metrics are available.
- Four model tests were skipped by the regular suite and then run successfully in the separate opt-in test command.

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
