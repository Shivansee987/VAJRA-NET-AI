# Database schema and lifecycle

SQLAlchemy metadata creates the research schema on startup. SQLite is the local default. PostgreSQL requires the `vector` extension; when the app connects with sufficient privileges it runs `CREATE EXTENSION IF NOT EXISTS vector`. For managed/production PostgreSQL, provision the extension with a database administrator first.

## `verification_reports`

| Column | Type | Constraints / use |
|---|---|---|
| `id` | `VARCHAR(36)` | UUID primary key |
| `filename` | `VARCHAR(255)` | Sanitized basename |
| `verdict` | `VARCHAR(64)` | Required, indexed result |
| `organization`, `recruitment_title`, `notification_number` | bounded strings | Extracted summary fields |
| `report` | JSON/JSONB-compatible | Extraction, field outcomes, citations, model/retrieval state |
| `created_at` | timezone-aware datetime | Required, indexed |

Uploaded recruitment PDF bytes are not stored. Extracted details and evidence are retained in the report JSON.

## `reference_versions`

One immutable row per reviewed-source version.

| Column | Type | Constraints / use |
|---|---|---|
| `id` | UUID string | Primary key for this version; also cited by a report |
| `reference_id` | UUID string | Stable parent across revisions; indexed |
| `version` | integer | Unique with `reference_id` |
| `authority`, `organization`, `recruitment_title`, `notification_number` | strings | Curator-entered/extracted record identity |
| `publication_date`, `application_start_date`, `application_deadline` | strings | Source-reported values |
| `eligibility_requirements`, `age_requirements`, `educational_qualifications` | text | Source-backed metadata |
| `application_links` | JSON | HTTPS values; never fetched |
| `extracted_fields` | JSON | Comparison values, parser output, missing markers, uncalibrated confidence metadata |
| `source_url` | string | Curator-reviewed link; not fetched by the application |
| `document_sha256` | 64-char string | Required, unique content hash |
| `review_status` | string | Indexed `pending`, `approved`, `superseded` (and future rejection status) |
| `verification_timestamp`, `reviewed_by`, `review_notes` | nullable timestamp/string/text | Approval audit fields |
| `document_text`, `document_pages` | text/JSON | Parsed content/chunk provenance |
| `document_bytes` | BLOB | Curator reference PDF; source viewer requires `approved` |
| `created_at` | timezone-aware datetime | Ingestion timestamp |

Duplicate detection rejects an existing content hash or the same source URL + notification number. Revisions under the same `reference_id` can retain a URL/number when the bytes change. A new version stays pending; approval supersedes the earlier approved version. Reports cite a specific version ID/hash and remain auditable after supersession.

## `reference_chunks`

| Column | Type | Constraints / use |
|---|---|---|
| `id` | UUID string | Primary key |
| `reference_version_id` | FK | Version provenance; indexed, cascading ownership |
| `chunk_index`, `page_number` | integer | Unique chunk order within a version and source page |
| `content` | text | Retrieved citation passage |
| `embedding` | 384-dimensional vector / JSON | PostgreSQL uses `pgvector.Vector` with cosine HNSW index; SQLite stores JSON float lists |
| `created_at` | timezone-aware datetime | Index-build timestamp |

Chunks are created only after approval. Retrieval joins to reference versions and filters `review_status = 'approved'`; pending and superseded material is not returned. SQLite ranks vectors using a local cosine function. PostgreSQL uses the `<=>` cosine-distance operator. The HNSW index is an acceleration structure, not an evidence/authenticity signal.

## Versioning, migrations, retention

The current startup `create_all()` is suitable only for this research foundation. It does not update existing schemas safely when fields change. Production/concurrent environments must replace it with versioned Alembic migrations and define rollback, backups, audit/retention periods, reference revocation, curator identity, and deletion policy. A curator key is a shared role gate, not individual attribution.
