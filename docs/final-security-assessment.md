# VAJRA-NET AI — Final Security Assessment

**Date:** 2026-12-29 · **Scope:** Local codebase, runtime configuration, dependency scans, and SSRF-hardened research retrieval (`fetch_phase14_pib.py`).
**Assessment Verdict:** **Hardened for local research prototype — NOT approved for public internet deployment.**

---

## 1. Security Control Matrix

| # | Control Area | Status | Evidence / Implementation |
|---:|---|---|---|
| 1 | Authentication | **PASS (local) / GAP (prod)** | `secrets.compare_digest` on `Authorization: Bearer <CURATOR_API_KEY>` (min 32 chars; returns `503` if unconfigured, `401` if missing/invalid). **Gap:** single shared secret, no per-user identity or MFA. |
| 2 | Curator API key handling | **PASS** | Stored only in ignored `.env` (`len=64`); never committed, never printed in logs or errors, never in `VITE_*` or browser storage (`localStorage`/`sessionStorage`). |
| 3 | Authorization | **PASS** | Every mutation/review/discovery/reference endpoint enforces `Curator` dependency (`reference_routes.py`, `news_routes.py`). Approved-only public retrieval enforced at SQL query level. |
| 4 | Rate limiting | **PASS (local) / GAP (prod)** | Sliding-window limiter on expensive POST routes including `/api/news/discovery/*`, returning `429` + `Retry-After`. **Gap:** process-local, single-worker memory only. |
| 5 | SSRF protections | **PASS** | Offline URL risk module makes zero network/DNS calls. News feed fetcher & `fetch_phase14_pib.py` enforce HTTPS-only, port 443, exact host allowlist (`www.pib.gov.in` / `pib.gov.in`), public DNS/IP validation, `follow_redirects=False`, `trust_env=False`, timeouts, size caps (`2 MiB` RSS / `1 MiB` HTML), and DTD/entity rejection. |
| 6 | CORS | **PASS** | Restricted explicitly to `http://localhost:5173,http://127.0.0.1:5173`; methods `GET, POST`; headers `Content-Type, Authorization`. |
| 7 | Input validation | **PASS** | Pydantic v2 `extra="forbid"`, strict `Literal` enums, URL syntax/length checks, PDF signature/size/page/encryption validation, excerpt caps (`4,000` manual / `2,000` RSS). |
| 8 | XSS & clickjacking prevention | **PASS** | Static scan found 0 occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `eval(`, `new Function`, or `document.write`. External links use `rel="noreferrer"`; PDF previews use `<iframe sandbox="" referrerPolicy="no-referrer">`. FastAPI `security_headers_middleware` enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, and `Permissions-Policy` on all responses. |
| 9 | SQL injection protection | **PASS** | Parameterized SQLAlchemy ORM queries throughout; `LIKE` wildcards escaped with `escape="\\"` in analytics search. Zero unsafe `f"SELECT ..."` formatting in app code. |
| 10 | Secret exposure | **PASS** | `.env`, `*.db`, `backups/*.db`, and model artifacts excluded by `.gitignore`. Auth rejection logs omit supplied tokens. |
| 11 | Dependency advisories | **FAIL (1 open advisory)** | `npm audit --audit-level=high`: **0 vulnerabilities**. `pip check`: **no broken requirements**. `pip-audit -r requirements.txt`: **1 unresolved advisory — `pillow 13.0.0`, `CVE-2026-137940`**, no fixed version listed. (See context below.) |
| 12 | Audit log integrity | **PASS (local) / GAP (prod)** | Non-secret mutation events persisted in `audit_events` (`reference.*`, `news.*`, `report.*`). **Gap:** no tamper-evident/append-only external SIEM shipping and no per-user reviewer ID. |

---

## 2. Contextual Review of Open Dependency Advisory

- **Package / ID:** `pillow 13.0.0` · `CVE-2026-137940` · Fix version: *none listed by `pip-audit` on 2026-12-29*.
- **Affected path:** integer divide/modulo overflow in `PIL.ImageMath` on crafted signed 32-bit TIFF pixel data.
- **Current reachability:** the app does not decode user TIFF files or call `PIL.ImageMath`; OCR constructs RGB images from PyMuPDF-rendered PDF pages.
- **Status:** remains **flagged / unresolved** in release governance — monitor upstream Pillow releases and upgrade once a verified fix is published.

---

## 3. Residual Risks & Production Blockers

1. **Pre-request DNS TOCTOU:** Python validates DNS before `httpx` resolves independently; enforce deployment-level outbound egress allowlisting permitting only approved hosts.
2. **Identity & Access Management:** replace shared `CURATOR_API_KEY` with individual accounts, RBAC, MFA, and secret rotation.
3. **Distributed Controls & Observability:** add gateway-level rate limiting, managed TLS termination, centralized immutable audit logs, and automated restore drills.
4. **Live Infrastructure Validation:** PostgreSQL/`pgvector`, Docker Compose, Nginx proxy headers, and load testing remain `NOT TESTED`.
5. **Database Migration Governance:** active SQLite DB has empty `alembic_version`; execute authorized backup + baseline (`stamp 4e7f8a92b1c3`) and guard `ix_reference_chunks_embedding_hnsw` for PostgreSQL before managed upgrades.
6. **Gzip transfer cap:** `fetch_phase14_pib.py` caps decoded response bytes (`1 MiB`) rather than raw compressed socket bytes.
