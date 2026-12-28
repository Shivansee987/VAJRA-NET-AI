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

## `website_risk_reports`

Stores URL risk outcomes and the offline feature assessment. `url_display` is sanitized before storage (credentials and path/query/fragment contents are omitted); the normalized domain, rule category/score, report indicators, and timestamp are indexed or retained for history and analytics. The full user-supplied path, query, and credentials are not persisted.

## `news_verification_reports`

Stores submitted claim text, final evidence-based verdict, claim-level NLI/retrieval output, exact approved-source citations, and timestamp. Treat this content as user-submitted data and protect the database and backups accordingly.

## `news_evidence_articles`

Stores feed-supplied or manually supplied permitted excerpts, never scraped article bodies. Each row includes source name/type, original URL, publication and retrieval timestamps, title, ingestion method, SHA-256 over the canonical title/excerpt payload, review status, correction status, reviewer, notes, and review timestamp. New rows are always `pending`. Only curator-approved `official_statement` or `independent_reporting` rows marked `none_known` are searchable; opinions, unverified claims, unknown correction state, corrected/retracted records are excluded. Content is capped at 4,000 characters for manual submissions and 2,000 characters for RSS excerpts.

## `news_claim_reviews`

Stores one human-review request per saved news report/claim index, the claim snapshot, pending/completed state, reviewer decision/rationale, and timestamps. Human decisions do not alter the automated report. Successful requests and decisions are also written to `audit_events`.

## `audit_events`

Stores reference mutation actions (`reference.ingested`, `reference.approved`, `reference.reindexed`), news article ingestion/approval/rejection, claim-review requests/decisions, and report creation actions. Entries contain report/version target IDs, non-secret metadata such as verdict/category/hash/source classification, and event time; raw claim text, URL credentials/paths, and curator tokens are not copied into audit details. Failed curator authentication is emitted to application logs without the supplied credential. The shared curator key does not identify a person.

## Versioning, migrations, retention

The repository includes an initial Alembic baseline and a follow-up news evidence/review revision. Local development defaults to `AUTO_CREATE_SCHEMA=true`; the deployment configuration disables `create_all()` and runs `alembic upgrade head` before starting the API. For a fresh database, apply migrations normally. For an existing baseline database, take a verified backup and apply the news revision; for older `create_all()` databases, compare every table/index against the migration chain before stamping any revision. Stamping does not create or validate missing objects. Never use a downgrade as a substitute for restoring data.

Retention periods, reference revocation, curator identity, and deletion policy still require deployment-specific decisions. A curator key is a shared role gate, not individual attribution.
