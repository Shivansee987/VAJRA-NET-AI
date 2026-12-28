# VAJRA-NET AI

**Verify Intelligence. Detect Deception. Build Trust.**

An evidence-led B.Tech CSE project foundation for analyzing public defence recruitment notices. Phase 1 extracts information from PDF notices, compares extracted values with a locally maintained reference catalog, and presents field-level evidence and citations.

> **Evidence policy:** The included official-reference catalog is empty. With no matching catalog record, the application returns **Insufficient Evidence**. It does not browse the web, invent sources, or treat a document as verified merely because it looks official.

## What works in this phase

- Responsive landing page, dashboard, recruitment verification, report history, report detail, and platform notes.
- FastAPI health, PDF analysis, and saved-report APIs.
- Bounded PDF uploads (10 MB and 100 pages by default), PDF signature and content-type checks, text extraction with PyMuPDF, and optional OCR for scanned pages.
- Conservative extraction of labeled organization, recruitment title, notification number, important dates, eligibility, and HTTPS application links.
- Exact, field-level comparison against an administrator-curated JSON reference catalog, with citations, discrepancy details, and explicit coverage gaps.
- Persisted verification reports using SQLite by default, or PostgreSQL when configured.
- Automated backend tests for extraction, evidence decisions, upload validation, and report persistence.

Website risk analysis, defence-news claim checking, semantic retrieval, and generated explanations are **not implemented in Phase 1**. See [the methodology and future work](docs/methodology.md).

## Prerequisites

- Python 3.11 or later (tested with Python 3.13).
- Node.js 20 or later and npm.
- Optional for scanned PDFs: the Tesseract OCR executable installed and available on `PATH`. Python OCR/image packages are included in backend requirements.
- Optional for PostgreSQL: PostgreSQL 15+ and a database/user. SQLite requires no separate service.

## Setup

Run commands from the repository root in PowerShell.

### Backend

```powershell
py -3 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The default database is created at `backend\var\vajra_net.db`. The sample `.env` points to that same location. To use PostgreSQL, edit `.env` and set `DATABASE_URL`, for example:

```dotenv
DATABASE_URL=postgresql+psycopg://vajra_user:change-me@localhost:5432/vajra_net
```

Do not commit `.env` or real credentials. See [.env.example](.env.example) and [database design](docs/database.md).

### Frontend

In a second terminal at the repository root:

```powershell
Set-Location frontend
npm install
npm run dev
```

The UI uses `http://127.0.0.1:8000/api` by default. To point it elsewhere, set `VITE_API_BASE_URL` before starting/building the frontend (for example `http://127.0.0.1:8000/api`). Never put secrets in `VITE_*` variables.

### Tests and production build

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm run build
```

## Reference catalog

`backend\reference_catalog.json` starts as an empty JSON array. Add an entry only after a human curator has checked the public source and its provenance. Required shape:

```json
[
  {
    "id": "reviewed-record-id",
    "authority": "Issuing authority as shown by the curator",
    "title": "Public notice title",
    "source_url": "https://official.example.gov/public-notice",
    "reviewed_at": "2026-01-15",
    "fields": {
      "organization": ["Authority name"],
      "recruitment_title": ["Post title"],
      "notification_number": ["Notice identifier"],
      "important_dates": ["application_start: 15 January 2026"],
      "eligibility": ["Eligibility text"],
      "application_links": ["https://official.example.gov/recruitment/apply"]
    }
  }
]
```

This example shows the schema only; its domain and values are not real official evidence. The application validates that the citation URL is HTTPS, but **does not independently authenticate the source or fetch the URL**. Catalog curation, source review, and timely updates are administrator responsibilities. Empty/omitted fields provide no comparison evidence.

## Project structure

```text
backend/
  app/                 FastAPI routes, settings, database models, PDF and comparison services
  tests/               Focused unit and API tests
  reference_catalog.json
frontend/
  src/                 React + TypeScript application and reusable UI components
docs/
  api.md
  architecture.md
  database.md
  methodology.md
  test-cases.md
requirements.txt       Python dependency entry point
```

## Documentation

- [Architecture and data flow](docs/architecture.md)
- [API contract](docs/api.md) (interactive OpenAPI at `http://127.0.0.1:8000/docs`)
- [Database design](docs/database.md)
- [AI/ML methodology, evaluation plan, and future scope](docs/methodology.md)
- [Test cases and validation plan](docs/test-cases.md)

## Safety and limitations

- The tool is an informational comparison aid, not an official determination or legal advice.
- PDFs are parsed in memory and their contents are **not** saved as uploaded files. Reports store extracted values and comparison evidence in the configured database.
- Links embedded in PDFs are treated as text; the backend never fetches a supplied or extracted URL, reducing SSRF exposure.
- OCR is optional at runtime and requires the Tesseract executable. Oversized pages, encrypted documents, invalid PDFs, and unextractable documents are rejected with an actionable error.
- Labeled text extraction is deliberately simple. Unusual layouts, tables, scanned pages without OCR, and unlabeled claims may not be extracted.
- The default development server is intended for local development; production deployment needs TLS, authentication/authorization, rate limiting, managed database migrations, operational monitoring, and a reviewed catalog-governance process.
