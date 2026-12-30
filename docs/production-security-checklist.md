# VAJRA-NET AI — Production Security Checklist

Classify every item before any public deployment (`PASS`, `FAIL`, `NOT TESTED`):

## Identity, Auth & RBAC
- [ ] Replace `AUTH_MODE=shared_key` with per-user OIDC/JWT authentication (`PyJWT` + JWKS verification against trusted IdP) — **NOT IMPLEMENTED FOR PROD** (hook prepared in `security.py`).
- [ ] Require MFA (`oidc_mfa_required=true`) and role claims (`curator`, `lead_curator`, `auditor`) with individual `reviewed_by` attribution in `audit_events`.
- [ ] Rotate secrets via secret manager (AWS Secrets Manager / Vault / K8s Secrets); zero secrets in `.env` on shared hosts or CI logs.

## Network, TLS & SSRF Egress
- [ ] Terminate HTTPS via `deploy/nginx-tls.conf` with valid CA certs (TLS 1.2/1.3, HSTS, HTTP→HTTPS 301).
- [ ] Confirm backend `:8000`, PostgreSQL `:5432`, and Redis `:6379` are unreachable from outside the `internal` network.
- [ ] Enforce OS/cloud outbound egress rules (`deploy/egress-allowlist.nft`) to eliminate pre-connect DNS-rebinding TOCTOU.
- [ ] Keep `follow_redirects=False`, `trust_env=False`, exact `NEWS_FEED_ALLOWED_HOSTS`, and XML DTD/entity rejection enabled.

## Rate Limiting, Headers & Dependencies
- [ ] Enable Redis-backed rate limiting (`REDIS_URL`) across all API replicas and verify `429` + `Retry-After` in staging.
- [ ] Confirm FastAPI + Nginx security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, CSP).
- [ ] Monitor `pillow 13.0.0` (`CVE-2026-137940`) and upgrade immediately when a fixed release is published.

## Data Governance & Observability
- [ ] Baseline or migrate database strictly via Alembic (`AUTO_CREATE_SCHEMA=false`).
- [ ] Enable `LOG_FORMAT=json`, verify `redact_secrets` strips all `Bearer` tokens and DB URIs, and ship logs + `audit_events` to centralized tamper-resistant storage.
- [ ] Execute automated encrypted `pg_dump` backups and periodic restore drills into isolated DBs.
- [ ] Complete dual blind human annotation and run `evaluate_news.py` before reporting real-world accuracy.
