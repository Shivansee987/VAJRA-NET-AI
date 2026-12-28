# Deployment and operations

The repository includes a Docker Compose profile for a single-instance deployment: PostgreSQL with pgvector, the FastAPI service, and an Nginx-served React build. It is a deployment foundation, not a public launch. No production credentials are included, and the stack has not been deployed or load-tested in this workspace.

## Container deployment

Prerequisites: Docker Engine/Compose and a private production `.env` file.

1. Create the private environment file and generate secrets locally:

   ```powershell
   Copy-Item .env.example .env
   backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

2. Set `CURATOR_API_KEY` and `POSTGRES_PASSWORD` to unique secrets. Set `DATABASE_URL` to:

   ```dotenv
   DATABASE_URL=postgresql+psycopg://vajra:URL_ENCODED_PASSWORD@database:5432/vajra_net
   ```

   Configure `POSTGRES_USER`, `POSTGRES_DB`, and the same database password. Use a URL-safe random password or percent-encode reserved characters in the connection URL. Set `AUTO_CREATE_SCHEMA=false`, `TRUST_PROXY_HEADERS=true`, and `CORS_ORIGINS=` for the included same-origin Nginx proxy. Never copy secrets into `VITE_*` variables.

3. Start the stack:

   ```powershell
   docker compose up --build -d
   docker compose ps
   Invoke-RestMethod http://127.0.0.1:8080/api/health
   ```

   The backend waits for PostgreSQL, runs `alembic upgrade head`, then starts Uvicorn. The Nginx container is the only service published to the host. The database and backend ports are internal to the Compose network.

4. Place a TLS-terminating reverse proxy/load balancer in front before exposing the UI publicly. Restrict its inbound origins, enforce HTTPS, configure request limits/timeouts, and retain the Nginx security headers. Do not expose port 8000, PostgreSQL, or the development Vite server directly.

## Database migration and rollback

- Fresh database: the container applies the Alembic baseline and subsequent news review migration before serving requests.
- Existing database created before the news tables by the research app's `create_all()`: stop writes, take and verify a backup, compare every table/index against the baseline, then stamp the matching baseline and upgrade:

  ```powershell
  docker compose run --rm backend alembic -c /app/alembic.ini stamp 091a8a3f036d
  docker compose run --rm backend alembic -c /app/alembic.ini upgrade head
  ```

  `stamp` only records a revision; it does not create, repair, or verify schema objects. If a database already contains the news tables from `create_all()`, compare it to the full migration head and stamp only the exact matching revision. Do not run `upgrade head` against an existing unversioned schema until compatibility has been checked.
- For each future revision, test upgrade against both an empty DB and a copy of the previous release DB. Back up PostgreSQL with `pg_dump` before deployment, review generated SQL, and have a restore/rollback procedure ready. Avoid destructive downgrades; restore a verified backup if rollback would lose data.
- The app does not run schema DDL at startup in the Compose configuration (`AUTO_CREATE_SCHEMA=false`). Local development retains `AUTO_CREATE_SCHEMA=true` for convenience.

## Configuration and model availability

- `.env` is ignored by Git; `.env.example` contains placeholders only.
- CORS is disabled in the same-origin Compose profile. If deploying the API on a separate origin, set an explicit allowlist and enforce TLS.
- URL risk rules operate without a model. The JSON classifier artifact is not included in the Docker image. To activate it, provision a reviewed artifact through a protected read-only mount and set `URL_RISK_MODEL_PATH`; do not bake credentials or user data into images.
- Sentence Transformer/NLI/NER weights are optional and are not included. They must be cached and mounted in the API container with `MODEL_CACHE_DIR` if local inference is required. Keep model provenance, licenses, and checksums with the operational release record.
- Rate limiting in the API is process-local. Use a shared gateway/distributed limiter for multiple workers or replicas.

## Operational checks

- Liveness/readiness endpoint: `GET /api/health` (checks database connectivity).
- Migration status: `alembic current` from the backend image.
- Logs: `docker compose logs backend frontend database`; exclude authorization headers and secrets from any centralized log pipeline.
- Persistent data: named volumes `postgres_data` and `backend_data`. Encrypt and restrict backups; do not run `docker compose down -v` during routine upgrades.
- Test upgrades and backups in a non-production environment. The shared curator key is not individual identity or production-grade IAM; add user-specific authentication/roles, key rotation, retention governance, monitoring, and incident response before public deployment.
