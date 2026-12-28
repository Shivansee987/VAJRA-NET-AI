# API documentation

Base URL: `http://127.0.0.1:8000/api`. Interactive OpenAPI: `http://127.0.0.1:8000/docs`.

All verification/retrieval routes consult only `reference_versions.review_status = 'approved'`. URL inputs are syntax/host-validated but never fetched. Uploaded recruitment notices are analyzed in memory; curator reference PDFs are persisted for review and source viewing.

## Health and model status

### `GET /health`

Returns API/database connectivity:

```json
{"status": "ok", "database": "connected"}
```

### `GET /models/status`

Reports `loaded`, `not_loaded`, `unavailable`, or `lexical_fallback` states for Sentence Transformers, NLI, and NER, plus the deterministic explanation status. The NLI status includes its configured score cutoff, which is not a calibrated probability. It does not claim model weights have loaded merely because a model ID is configured.

## Recruitment verification and reports

### `POST /verify/recruitment`

Submit one PDF as `multipart/form-data` field `file` (default 10 MB / 100 pages). Returns a saved report with:

- Extracted label-rule fields and explicit missing-field markers.
- `extraction_confidence` entries with `score: null` and an uncalibrated method; no fabricated probabilities.
- Field outcomes: `supported`, `discrepancy`, or `insufficient`.
- Citation source URL, approved reference/version ID, SHA-256, page, and the retrieved excerpt when available.
- Retrieval score (ranking only), NLI model/method/score status, model availability, and deterministic explanation text.

Overall verdicts are **Supported by Official Evidence**, **Discrepancy Detected**, or **Insufficient Evidence**. Exact normalized structured metadata checks take precedence over NLI. NLI cannot override an exact metadata conflict. Missing fields or unresolved model output remain insufficient. Semantic similarity is never treated as proof.

Errors: `413` file too large; `415` unsupported type/signature; `422` malformed/encrypted/oversized/unreadable PDF; database errors surface as server errors rather than success-shaped reports.

### `GET /reports?limit=20`

Returns saved summaries newest first (`limit` 1–100).

### `GET /reports/{report_id}`

Returns one persisted report or `404`. Recruitment PDF bytes are not retained.

## Curator reference lifecycle

Curator endpoints require `Authorization: Bearer <CURATOR_API_KEY>`. Configure a private key of at least 32 characters. Missing/invalid credentials return `401`; an unset or too-short server key returns `503`. Do not send this key in frontend build variables or non-TLS production traffic.

### `POST /references/ingest`

Multipart fields: `metadata` (JSON string validated by `ReferenceSubmission`) and `file` (PDF under upload/page limits). Creates version 1 with `review_status: "pending"`, document SHA-256, parsed fields, source URL, extracted text/pages, and bytes.

Metadata JSON fields:

```json
{
  "authority": "Curator-entered authority label",
  "organization": "Curator-reviewed organization",
  "recruitment_title": "Notice title",
  "notification_number": "Notice identifier",
  "publication_date": "2026-03-15",
  "application_start_date": "2026-03-20",
  "application_deadline": "2026-04-15",
  "eligibility_requirements": "Source-backed text",
  "age_requirements": "Source-backed text",
  "educational_qualifications": "Source-backed text",
  "application_links": ["https://public.example.gov/apply"],
  "source_url": "https://public.example.gov/notice.pdf"
}
```

Example values are schema examples, not real notice records. URLs must use HTTPS and a non-local/public host; the application does not fetch or independently authenticate them. A duplicate document hash or duplicate source URL/notification number returns `409`.

### `POST /references/{reference_id}/versions`

Creates the next pending version under an existing stable reference ID. A byte-identical file is still a duplicate. The currently approved version remains active until the new version is separately approved.

### `GET /references/review-queue`

Curator-only list of pending versions.

### `POST /references/versions/{version_id}/approve`

Curator-only. Body:

```json
{
  "source_reviewed": true,
  "public_access_confirmed": true,
  "review_notes": "Describe the independent source and metadata review."
}
```

Both attestations and at least 10 characters of review notes are required. The server records reviewer role/timestamp and indexes text chunks. When a newer version is approved, its previous approved version is marked `superseded`.

### `GET /references/{reference_id}/versions`

Curator-only version history, including pending and superseded versions.

### `GET /references`

Returns approved versions only.

### `GET /references/versions/{version_id}/document`

Returns the stored PDF inline only when the version is approved. Pending versions return `404`.

### `GET /references/versions/{version_id}/review-document`

Curator-only preview endpoint. Returns the PDF only while that version is pending review. After approval, use the public approved-source document endpoint. The reviewer UI fetches this document with the curator bearer token and displays it from a temporary browser object URL.

## Retrieval and claim assessment

### `POST /references/search`

Body: `{"query":"...", "top_k":5}`. Returns ranked excerpts from approved versions only, with source/version/hash/page citation. The similarity value is a ranking score, not a verification confidence. SQLite stores vectors as JSON and ranks them by cosine similarity; PostgreSQL uses `pgvector` cosine-distance ranking. Cached Sentence Transformers weights generate semantic vectors; a clearly labeled lexical feature-hash fallback is used only when the model is unavailable.

### `POST /claims/verify`

Body: `{"claim":"...", "reference_id":null, "top_k":5}`. Retrieves approved excerpts and applies the configured NLI model. If the model is unavailable, the result stays `insufficient`; citations are still returned when retrieval finds them. Mixed support/contradiction is insufficient. No LLM is called.

## Configuration

Environment variables or repository-root `.env`:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | Local SQLite file | SQLAlchemy URL; PostgreSQL uses `postgresql+psycopg://...` |
| `MAX_UPLOAD_MB` | `10` | PDF byte limit |
| `MAX_PDF_PAGES` | `100` | PDF page limit |
| `MAX_REFERENCE_CHUNKS` | `1500` | Per-reference chunk cap |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed development origins |
| `CURATOR_API_KEY` | unset | Required shared curator secret (minimum 32 characters) |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Local Sentence Transformers checkpoint |
| `NLI_MODEL_NAME` | `cross-encoder/nli-deberta-v3-small` | Local sequence-classification checkpoint |
| `NER_MODEL_NAME` | `dslim/bert-base-NER` | Local NER checkpoint |
| `MODEL_CACHE_DIR` | `~/.cache/vajra-net-ai/models` | Direct local model cache outside the repository |
| `AI_MODELS_LOCAL_ONLY` | `true` | Never download weights during API inference |
| `NLI_MIN_CONFIDENCE` | `0.55` | Provisional, uncalibrated model-score cutoff |
