# VAJRA-NET AI — Staging Deployment Guide

> **Safety notice:** Staging prerequisites (Docker Engine, PostgreSQL/`pgvector`, Redis, and TLS domain/certificates) are not present in this local Windows workspace (`NOT TESTED`). Do **not** deploy to a public internet host without completing every item below and in [production-security-checklist.md](production-security-checklist.md).

---

## 1. Prerequisites
- Linux host or VM with Docker Engine + Docker Compose v2.
- Registered staging domain + CA-issued TLS certificate (e.g., Let's Encrypt). **Never** generate self-signed fake certificates for public use.
- Private `.env` file (never committed).

## 2. Environment Preparation
```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```
Set in `.env`:
- `CURATOR_API_KEY=<32+-char random secret>` (or configure external OIDC IdP when `AUTH_MODE=oidc_jwt` is integrated)
- `POSTGRES_DB=vajra_net`
- `POSTGRES_USER=vajra`
- `POSTGRES_PASSWORD=<url-safe random password>`
- `DATABASE_URL=postgresql+psycopg://vajra:<PASSWORD>@database:5432/vajra_net`
- `REDIS_URL=redis://redis:6379/0`
- `AUTO_CREATE_SCHEMA=false`
- `TRUST_PROXY_HEADERS=true`
- `CORS_ORIGINS=` (empty for same-origin proxy)
- `LOG_FORMAT=json`
- `NEWS_FEED_ALLOWED_HOSTS=www.pib.gov.in`
- `NEWS_FEED_SOURCES_JSON=[...]`

## 3. Isolated Staging Launch
```bash
docker compose up --build -d
docker compose ps
```
Verify internal health and readiness from the host:
```bash
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS http://127.0.0.1:8080/api/ready
curl -fsS http://127.0.0.1:8080/api/metrics
```
Verify Alembic head inside the backend container:
```bash
docker compose exec backend alembic -c /app/alembic.ini current
# Expected: 4e7f8a92b1c3 (head)
```

## 4. TLS Reverse Proxy Setup
1. Install `deploy/nginx-tls.conf` on the edge Nginx host, replacing `<DOMAIN_NAME>` with your staging domain.
2. Confirm `nginx -t` passes and reload Nginx.
3. Verify HTTP → HTTPS `301` redirect, TLS 1.2/1.3, HSTS header, and `X-Request-ID` / `X-Content-Type-Options: nosniff` headers.

## 5. Outbound Egress & Model Cache
- Apply `deploy/egress-allowlist.nft` (or equivalent firewall/egress proxy) so `backend` cannot access cloud metadata (`169.254.169.254`) or private networks.
- Mount pre-cached verified model weights read-only into `MODEL_CACHE_DIR` with `AI_MODELS_LOCAL_ONLY=true`.

## 6. Staging Smoke & Rollback Plan
1. Confirm `GET /api/ready` returns `{"status":"ready","database":"connected","tables":10}`.
2. Confirm unauthenticated `GET /api/news/discovery-queue` returns `401`.
3. Confirm rate limiter returns `429` + `Retry-After` when threshold is exceeded across workers.
4. **Rollback:** Restore pre-upgrade `pg_dump` backup into a clean DB and redeploy the previous image tag (do not run destructive `alembic downgrade`).
