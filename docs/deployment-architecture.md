# VAJRA-NET AI — Deployment Architecture

**Status:** Container-ready foundation (live Docker, PostgreSQL/`pgvector`, Redis, and TLS stack `NOT TESTED` in this workspace because Docker/PostgreSQL/Redis binaries are not installed locally).

---

## 1. Topology

```text
Internet / Trusted Users
        │  HTTPS (443)
        ▼
┌─────────────────────────────────────────┐
│  External TLS Reverse Proxy (Nginx)     │  deploy/nginx-tls.conf
│  - TLS 1.2/1.3, HSTS, HTTP->HTTPS 301   │
│  - 12 MiB body limit, X-Forwarded-For   │
└───────────────────┬─────────────────────┘
                    │  HTTP (8080, internal/host)
                    ▼
┌─────────────────────────────────────────┐
│  Frontend Container (edge + internal)   │  frontend/Dockerfile
│  - nginxinc/nginx-unprivileged (UID 101)│
│  - Read-only rootfs, /tmp + /var/run    │
│  - Serves SPA + proxies /api/ -> :8000  │
└───────────────────┬─────────────────────┘
                    │  internal Docker network (no public ports)
                    ▼
┌─────────────────────────────────────────┐
│  Backend API Container (internal)       │  backend/Dockerfile
│  - Non-root appuser (UID 10001)         │
│  - FastAPI + Uvicorn + /api/ready       │
│  - Structured JSON logs + X-Request-ID  │
│  - Read-only rootfs + /app/var volume   │
└──────┬──────────────────────┬───────────┘
       │                      │
       ▼                      ▼
┌──────────────┐      ┌───────────────────┐
│ PostgreSQL   │      │ Redis 7 (internal)│
│ pgvector:pg16│      │ - Ephemeral RL    │
│ - HNSW index │      │ - Read-only rootfs│
│ - Pool 10+20 │      │ - No public ports │
└──────────────┘      └───────────────────┘
```

## 2. Key Architectural Controls

- **Zero public data ports:** `database` (`5432`), `redis` (`6379`), and `backend` (`8000`) are attached only to the `internal` Docker network (`internal: true`).
- **PostgreSQL + `pgvector`:** `EmbeddingVector` in `backend/app/models.py` switches to `pgvector.sqlalchemy.Vector(384)` on PostgreSQL, and `091a8a3f036d_initial_schema.py` creates `ix_reference_chunks_embedding_hnsw` (`m=16, ef_construction=64`, `vector_cosine_ops`) only on PostgreSQL. Connection pooling (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `DB_POOL_TIMEOUT=30`, `DB_POOL_RECYCLE=1800`, `pool_pre_ping=True`) is configured in `backend/app/database.py`.
- **Distributed rate limiting:** `REDIS_URL` activates Redis-backed per-IP and per-token-fingerprint limiting in `backend/app/security.py`, with automatic fallback to the process-local limiter if Redis is unavailable.
- **Outbound egress restriction:** Pair application-level SSRF controls (`news_feeds.py`) with `deploy/egress-allowlist.nft` (or cloud security groups) permitting outbound port `443` only to reviewed official feeds (`www.pib.gov.in` / `pib.gov.in`).
- **Observability:** `LOG_FORMAT=json` enables `StructuredJsonFormatter` with `X-Request-ID` correlation and automatic secret redaction (`Bearer ...`, `CURATOR_API_KEY=...`, DB credentials). Health/readiness/metrics endpoints: `/api/health`, `/api/ready`, `/api/metrics`.
