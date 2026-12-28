# Database design

## Phase 1 entity

`verification_reports` is created from SQLAlchemy metadata at application startup.

| Column | Type | Constraints / use |
|---|---|---|
| `id` | `VARCHAR(36)` | Primary key; generated UUID string |
| `filename` | `VARCHAR(255)` | Sanitized basename only; required |
| `verdict` | `VARCHAR(64)` | Required; indexed outcome |
| `organization` | `VARCHAR(255)` | Nullable extracted summary |
| `recruitment_title` | `VARCHAR(255)` | Nullable extracted summary |
| `notification_number` | `VARCHAR(128)` | Nullable extracted summary |
| `report` | JSON / JSONB-compatible | Required structured extraction, evidence, citations, and processing metadata |
| `created_at` | timezone-aware datetime | Required; indexed creation time |

The original PDF is never stored. API report routes query the same configured database used for health checks. SQLite is the local zero-service option. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL and install the server/client dependencies for a PostgreSQL deployment.

## Future semantic retrieval

`pgvector` is included in Python requirements to support future experimentation, but Phase 1 does **not** create an embedding table, generate embeddings, or perform vector similarity search. An extension migration would be required before enabling that feature:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Future schema candidates include curator/source metadata with version history, extracted document spans, evidence provenance, and an embedding table tied to a source version. Any migration should preserve citation provenance, separate user uploads from reviewed source material, and define deletion/retention behavior before production use.

## Production migrations

`Base.metadata.create_all()` bootstraps the research database and is intentionally simple for this foundation. It is not a schema migration strategy. Before concurrent or production deployment, replace it with versioned Alembic migrations; document schema rollback, backup, access control, and retention.
