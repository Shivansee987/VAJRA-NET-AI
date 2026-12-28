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

## Website risk analysis

### `POST /website-risk/analyze`

Body: `{"url":"https://example.org/recruitment"}`. This performs offline parsing only; it does not fetch the URL, resolve DNS, follow redirects, or inspect the website. The response includes redacted URL display, domain parsing, observable features, explainable rule indicators, a rule-derived category, optional classifier output, recommendations, and a safety disclaimer. Persisted reports omit URL credentials, path, query, and fragment.

The optional logistic-regression classifier predicts `phishing` or `legitimate` separately from the rule-based risk category. Its raw score is explicitly uncalibrated and must not be presented as confidence. The baseline uses a general public UCI URL dataset and is not trained specifically on defence recruitment domains. Without a local model artifact, status is `unavailable` and the explainable rules still run.

### `GET /website-risk/reports?limit=50`

Lists redacted URL-risk summaries (`limit` 1–100).

### `GET /website-risk/reports/{report_id}`

Returns one persisted assessment or `404`.

### `GET /website-risk/reports/{report_id}/pdf`

Returns a downloadable PDF with indicators, recommendation text, classifier state, and the URL-safety disclaimer.

## Defence news claims

### `POST /news/verify`

Body: `{"text":"A publicly supplied claim.", "top_k":5}` (`top_k` 1–10). Text is split into at most 10 sentence-level claims. Each claim is retrieved against approved reference chunks, optionally assessed by NLI, and returned with exact source/version/page citations where retrieval found approved evidence. Named entities are suggestions only.

Overall results are **Supported by Evidence**, **Contradicted by Evidence**, **Insufficient Evidence**, or **Human Review Required**. The route combines approved reference passages with approved news excerpts classified as official statements or independent reporting and marked `none_known` for corrections. Opinion/unverified content, pending/rejected articles, and articles with unknown/corrected/retracted status are not retrieval evidence. A supporting/contradicting automated label is promoted only with evidence from two distinct source domains and no explicit year in the claim; otherwise it requires human review. Mixed or absent evidence remains insufficient. Publication/retrieval dates are surfaced but do not alone prove or disprove a claim. Similarity and uncalibrated NLI outputs are not proof.

### `GET /news/reports?limit=50`, `GET /news/reports/{report_id}`, `GET /news/reports/{report_id}/pdf`

List summaries, retrieve a saved evidence report, or download a cited PDF. The report PDF contains the submitted text and source excerpts used by the assessment.

### `POST /news/articles` (curator-only)

Manually add source metadata and a permitted short excerpt/summary (`content` max 4,000 characters). Required fields: `source_name`, HTTPS `source_url`, `title`, `source_type` (`official_statement`, `independent_reporting`, `opinion`, `unverified_claim`), and `content`; `publication_timestamp` is optional. This endpoint never fetches the URL. It hashes `title + newline + content`, deduplicates by hash, records retrieval time and creates a `pending` record. Do not submit a full copyrighted article without an appropriate license.

### `GET /news/feeds` and `POST /news/feeds/{feed_id}/ingest` (curator-only)

`NEWS_FEED_SOURCES_JSON` configures up to 20 operator-reviewed RSS/Atom sources; each source has a unique ID, display name, exact HTTPS URL, source type, and optional terms URL. Its hostname must exactly match `NEWS_FEED_ALLOWED_HOSTS`. The server rejects non-public DNS addresses, ports other than 443, redirects, invalid/oversized XML, and unsupported roots. It uses a bounded request timeout/response size and fetches only the feed itself, never article pages. Articles are saved pending, not automatically approved. Retrieval failures return `502` and create no evidence. An empty source configuration returns an empty list. No source is configured by default.

### `GET /news/articles/review-queue`, `POST /news/articles/{article_id}/decision` (curator-only)

The queue exposes unapproved article provenance, excerpt, timestamps, hash, and current review state. Approving requires `source_reviewed`, `public_access_confirmed`, and review notes; the decision also records a source classification and correction state (`none_known`, `corrected`, or `retracted`). Every new record begins `pending`; source labels and feed metadata are not proof of authenticity. Only approved articles marked `none_known` and classified as official statements or independent reporting are considered for claim retrieval.

### `POST /news/articles/{article_id}/re-review` and `GET /news/articles/{article_id}/history` (curator-only)

Re-review an approved record after a publisher correction, retraction, access change, or source reclassification. The authenticated reviewer must re-attest to source and public access, provide notes, and set source type/correction state (including `unknown`). Every re-review is appended to the audit trail; corrected/retracted/unknown records are immediately excluded from future claim retrieval.

### `POST /news/reports/{report_id}/review-request`

Creates one pending human-review request for a claim index in a saved analysis. A duplicate request for the same report/claim returns `409`.

### `GET /news/review-queue`, `POST /news/reviews/{review_id}/decision`, `GET /news/reviews/{review_id}/history` (curator-only)

The review queue includes the submitted claim, automated assessment, and cited comparisons. Reviewer decisions are `supported`, `contradicted`, `insufficient`, or `needs_more_evidence`, with required rationale. They are stored separately and never rewrite the automated result. Decision and request events are auditable; the current shared curator token still does not identify an individual reviewer.

## Database analytics and unified history

### `GET /analytics/summary`

Returns persisted submission totals and verdict/category distributions for recruitment, website-risk, and news analyses; counts approved reference versions by authority; and current local-model status. Values are queried from the configured database, not seeded or simulated.

### `GET /analytics/history`

Query parameters: `kind=all|recruitment|website|news`, optional exact `status`, optional substring `search`, and `limit` 1–100. Returns newest-first summaries and PDF route paths across all persisted report types. Search text is bounded and SQL wildcard characters are escaped.

## Request controls and audit records

Expensive POST routes use the configured process-local rate window. Rejections return `429` and a `Retry-After` header. The default is 60 requests per client IP per 60 seconds; multiple API workers do not share counters, so production deployments should also enforce a gateway-level limit. When `TRUST_PROXY_HEADERS=true`, the API trusts the first `X-Forwarded-For` value; enable it only behind a proxy that overwrites that header (the included Nginx configuration does).

Reference ingestion, approval, and reindexing; news article ingestion/review; claim-review requests/decisions; and report creation write persistent audit events containing IDs and non-secret summary metadata. Curator authentication failures are logged without recording credentials. Audit events do not establish individual curator identity because the research system uses a shared token.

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
| `RATE_LIMIT_REQUESTS` | `60` | Per-process request limit for expensive POST endpoints |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding-window duration |
| `TRUST_PROXY_HEADERS` | `false` | Trust first X-Forwarded-For only behind a trusted proxy |
| `NEWS_FEED_ALLOWED_HOSTS` | empty | Comma-separated exact public host allowlist for configured feeds |
| `NEWS_FEED_SOURCES_JSON` | `[]` | Operator-reviewed RSS/Atom source configuration; no default feed is enabled |
| `AUTO_CREATE_SCHEMA` | `true` | Local development convenience; disable when managing schema with Alembic |
