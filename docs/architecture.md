# Architecture and data flow

## Components

- **React + TypeScript + Vite** provides a landing page, evidence dashboard, PDF verification form, report list/detail, and platform notes. Tailwind CSS defines the visual system; Framer Motion provides a restrained page transition; Recharts only plots counts from saved reports.
- **FastAPI** exposes health, recruitment verification, and report retrieval endpoints. Pydantic validates reference-record structure; SQLAlchemy persists report metadata and evidence.
- **PyMuPDF** opens PDFs and extracts text. If the document has no meaningful text layer, an optional Tesseract/Pillow OCR path is used when Tesseract is installed.
- **Local reference catalog** is an administrator-curated JSON list. It begins empty; there is no remote crawl, default source, model-generated citation, or hidden sample evidence.
- **SQLite** is the zero-configuration local default. SQLAlchemy accepts a PostgreSQL connection string for deployment. `pgvector` is a future retrieval dependency; Phase 1 does not create embeddings or query vector columns.

## Request flow

1. The browser sends one selected PDF as multipart form data to `POST /api/verify/recruitment`.
2. The API checks the filename extension, declared MIME type, file signature, byte limit, PDF encryption, page count, and page dimensions.
3. PDF text is extracted in memory. OCR is attempted only when the text layer is effectively empty and the optional runtime is available.
4. Labeled details and application-like HTTPS links are extracted. This is a rule-based parser, not a learned entity-recognition model.
5. Catalog entries are schema-validated. Candidate records are associated using an exact notification number, or an exact organization and recruitment-title pair when the number is unavailable/unmatched.
6. Only populated extracted fields are compared; each comparable value must match after case/punctuation/whitespace normalization. A different value becomes a discrepancy. Missing sources or missing field coverage remain insufficient.
7. The API saves the report, parsed values, verdict, and citations to the configured SQLAlchemy database. Original PDF bytes are not retained.
8. The UI renders the result, reference links and extraction metadata. Report pages retrieve the saved result from the API.

## Trust boundaries

- **User-provided PDF:** untrusted input. It is parsed by a PDF library with byte, page-count, and page-dimension limits. The upload is not executed and its URLs are not fetched.
- **Reference catalog:** trusted only to the extent of its human review. Schema validation checks shape and HTTPS URL syntax; it cannot establish that a domain or claim is genuinely official.
- **Browser:** no API secret or credential is embedded. The development API allows only configured CORS origins.
- **Database:** stores extracted/report data, which may contain personal information from uploaded notices. Operators must secure access, retention, backups, and deployment credentials.

## Deployment boundaries

Local run commands bind development servers to loopback. A production deployment must add HTTPS termination, authenticated access, request rate and body limits at the ingress, migrations, audit/retention policy, secure PostgreSQL provisioning, structured operational logging, and reviewed catalog change control. Do not expose this development configuration directly to the public internet.
