# API documentation

Base URL: `http://127.0.0.1:8000/api`. Interactive Swagger/OpenAPI: `http://127.0.0.1:8000/docs`.

All responses are JSON except multipart upload requests. The API does not fetch submitted or extracted URLs.

## `GET /health`

Checks that the API can query its configured database.

```json
{"status": "ok", "database": "connected"}
```

## `POST /verify/recruitment`

Analyze one recruitment-notice PDF and save its report.

- Content type: `multipart/form-data`
- Form field: `file` (PDF; default limit 10 MB, 100 pages)
- Success: `200 OK`

Response shape (values below are illustrative and not real evidence):

```json
{
  "id": "saved-report-uuid",
  "filename": "notice.pdf",
  "created_at": "2026-01-01T10:00:00Z",
  "verdict": "Insufficient Evidence",
  "extracted": {
    "organization": null,
    "recruitment_title": null,
    "notification_number": null,
    "fields": {
      "organization": [],
      "recruitment_title": [],
      "notification_number": [],
      "important_dates": [],
      "eligibility": [],
      "application_links": []
    }
  },
  "evidence": [],
  "references_consulted": [],
  "metadata": {
    "pages_analyzed": 1,
    "ocr_used": false,
    "catalog_entries_available": 0,
    "matched_reference_count": 0
  },
  "disclaimer": "..."
}
```

Each evidence item contains a field key and label, `supported`, `discrepancy`, or `insufficient` status, submitted/reference values, an optional citation, and an explanation. The endpoint returns **Insufficient Evidence** when there is no candidate catalog entry.

Common errors:

- `413`: file exceeds the configured byte limit.
- `415`: extension, content type, or PDF signature is invalid.
- `422`: malformed, encrypted, over-page-limit, oversized-page, or unextractable PDF.
- `503`: the reference catalog is missing or malformed.

## `GET /reports?limit=20`

Return saved report summaries newest first. `limit` must be between 1 and 100.

Each row contains report id, filename, verdict, extracted organization/title/notice number, and creation time.

## `GET /reports/{report_id}`

Return one saved report with its original report shape and metadata. Returns `404` when the identifier is not present.

## Configuration

Settings are read from environment variables or the repository-root `.env` file:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | Local SQLite file | SQLAlchemy database URL, e.g. `postgresql+psycopg://user:password@host:5432/db` |
| `REFERENCE_CATALOG_PATH` | `backend/reference_catalog.json` | Local JSON reference catalog (the sample `.env` uses this repository-root-relative path) |
| `MAX_UPLOAD_MB` | `10` | Maximum accepted PDF size |
| `MAX_PDF_PAGES` | `100` | Maximum accepted PDF page count |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated browser origins |
