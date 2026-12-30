# VAJRA-NET AI — Database Migration & Backup Runbook

---

## 1. Current Migration Chain
```text
091a8a3f036d (initial_schema)  ──▶  3c6d9b21a7f4 (news_ingestion_and_reviews)  ──▶  4e7f8a92b1c3 (news_discovery_candidates, HEAD)
```
- `091a8a3f036d_initial_schema.py` now guards `ix_reference_chunks_embedding_hnsw` with `if op.get_bind().dialect.name == "postgresql":`, matching `models.py`.

## 2. Active Local SQLite Baseline Procedure (When Authorized)
The active local database (`backend/var/vajra_net.db`) was created via `create_all()`, so `alembic_version` is empty (`0` rows). **Do not run `alembic upgrade head` directly on it.**

1. Take a consistent online backup using SQLite's backup API:
   ```powershell
   backend\.venv\Scripts\python.exe -c "import sqlite3; from datetime import datetime, timezone; ts=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'); s=sqlite3.connect('file:backend/var/vajra_net.db?mode=ro', uri=True); d=sqlite3.connect(f'backups/vajra_net_backup_{ts}.db'); s.backup(d); d.close(); s.close()"
   ```
2. Verify `PRAGMA integrity_check` returns `ok` and `PRAGMA foreign_key_check` returns `[]`.
3. Set `AUTO_CREATE_SCHEMA=false` in `.env` for managed operation.
4. Baseline the revision table:
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini stamp 4e7f8a92b1c3
   ```
5. Confirm `alembic current` reports `4e7f8a92b1c3 (head)`.

## 3. PostgreSQL / `pgvector` Staging Migration Procedure
1. Provision database & enable extension as DBA:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
2. Configure `DATABASE_URL=postgresql+psycopg://vajra:<PASSWORD>@database:5432/vajra_net` and `AUTO_CREATE_SCHEMA=false`.
3. Run `alembic -c backend/alembic.ini upgrade head` (creates all 10 tables, `vector(384)` column, and `ix_reference_chunks_embedding_hnsw` HNSW index).
4. Verify `/api/ready` returns `{"status":"ready","database":"connected","tables":10}`.

## 4. PostgreSQL Backup & Restore Strategy
- **Schedule:** Daily full encrypted `pg_dump -Fc` + continuous WAL archiving (PITR) for production.
- **Encryption & Access:** Encrypt backups at rest (AES-256 / KMS) outside the database volume with least-privilege IAM.
- **Retention:** Retain 7 daily, 4 weekly, and 3 monthly snapshots (align with institutional policy).
- **Restore & Integrity Drill (Isolated Target Only):**
  ```bash
  pg_restore --clean --if-exists --no-owner -d vajra_net_restore_test backup_YYYYMMDD.dump
  psql -d vajra_net_restore_test -c "SELECT COUNT(*) FROM news_evidence_articles; SELECT version_num FROM alembic_version;"
  ```
- **Rollback Rule:** Never run destructive `alembic downgrade` in production; restore the pre-migration verified backup instead.
