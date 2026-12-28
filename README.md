# VAJRA-NET AI

**Verify Intelligence. Detect Deception. Build Trust.**

An evidence-led B.Tech CSE project for reviewing public defence recruitment notices, suspicious URL patterns, and public defence-related claims. It includes curated reference governance, approved-only retrieval, optional pretrained NLP/NLI models, explainable URL analysis, database-backed analytics, deterministic cited explanations, and evaluation tooling.

> **Evidence policy:** The runtime reference database starts empty. A reference is searchable only after an authorized curator reviews and approves its public source. No official notices are bundled. A missing match or coverage gap yields **Insufficient Evidence**. Similarity scores are retrieval ranks, not proof of authenticity.

## What is implemented

- Responsive React/TypeScript dashboard, recruitment report, report history, source review, model status, and about pages.
- FastAPI APIs for PDF analysis, reference ingestion/review/versioning, approved-only search, claim assessment, model status, and saved reports.
- Offline website URL risk analysis with 16 URL features, explainable rule indicators, safe redaction, and an optional UCI-trained Logistic Regression artifact.
- Defence-news claim assessment using approved evidence retrieval, optional NLI, optional NER suggestions, exact citations, and an explicit insufficient-evidence outcome.
- Curator-controlled RSS/Atom and manual news-evidence intake, source/correction review, human claim review, article provenance hashes, and audited reviewer decisions.
- Database-derived analytics, unified searchable/filterable report history, and downloadable PDF reports across recruitment, URL, and news analyses.
- Reference/news audit events, process-local expensive-request rate limiting, and Alembic schema migrations.
- PDF type/signature/size/page validation, PyMuPDF extraction, optional Tesseract OCR, field-label rules, optional NER suggestions, and explicit missing fields.
- SHA-256 reference deduplication, HTTPS/public-host checks, shared curator-token authorization, required human approval attestation, version history, and source-document viewing only after approval.
- Chunk-level reference citations and cosine vector retrieval. PostgreSQL uses `pgvector`; SQLite stores vectors as JSON and ranks them locally. Sentence Transformers is used when its model is cached; otherwise a clearly labeled lexical vector fallback is used.
- Optional pretrained NLI comparison. Without model weights, NLI is marked unavailable and uncategorized claims remain insufficient; exact field comparisons still work.
- Deterministic evidence-grounded explanation templates (no LLM calls and no generated citations).
- Evaluation CLI for extraction precision/recall/F1, NLI accuracy/macro-F1, retrieval Recall@K/MRR, and response-time statistics. No real-world model metrics are claimed.
- A reproducible host-grouped URL classifier training pipeline; its actual UCI test-split metrics and dataset limitations are documented in [docs/dataset-url-risk.md](docs/dataset-url-risk.md).

## Prerequisites

- Python 3.11+ (validated in this workspace with Python 3.13).
- Node.js 20+ and npm.
- Optional scanned-PDF OCR: Tesseract executable on `PATH`.
- Optional pretrained inference: install [backend/requirements-ai.txt](backend/requirements-ai.txt) and cache the configured weights (details below).
- Optional PostgreSQL: PostgreSQL with the `vector` extension available. SQLite is the local default.

## Setup (PowerShell, repository root)

### Backend

```powershell
py -3.13 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `CURATOR_API_KEY` in `.env` to a private random value of at least 32 characters. Generate one locally:

```powershell
backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Never put this key in `VITE_*`, source code, or a committed file. The reference- and news-review UIs accept the key in memory for the current page; they do not persist it in browser storage.

Run the API:

```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Default SQLite file: `backend\var\vajra_net.db`. To use PostgreSQL, configure `DATABASE_URL`, for example:

```dotenv
DATABASE_URL=postgresql+psycopg://vajra_user:change-me@localhost:5432/vajra_net
```

Have a PostgreSQL administrator enable `CREATE EXTENSION vector` before first startup if the database role cannot create extensions itself. PostgreSQL was not available for validation in this workspace; SQLite is the tested runtime.

### Frontend

In another terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Default UI/API: `http://127.0.0.1:5173/` and `http://127.0.0.1:8000/api`. Set `VITE_API_BASE_URL` before starting the UI only when the API is elsewhere; never put secrets in frontend variables.

### Optional pretrained models

The base API works without ML packages. To activate local CPU inference, install the optional dependencies into `backend\.venv` and cache the configured public Hugging Face model snapshots. The API itself remains local-only and will not download weights when serving requests.

```powershell
backend\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple -r backend\requirements-ai.txt
Set-Location backend
.venv\Scripts\python.exe -m scripts.cache_models
Set-Location ..
```

The cache command pins each public model repository to its resolved commit and downloads its safe tensor weights into `~/.cache/vajra-net-ai/models` (outside the repository). Set `MODEL_CACHE_DIR` in `.env` to override that location. Direct local-directory caching avoids Hugging Face snapshot symlinks on Windows. The models are Apache-2.0 for the MiniLM embedder and DeBERTa NLI checkpoint, and MIT for `dslim/bert-base-NER`; check each model card and institutional policy before use. `AI_MODELS_LOCAL_ONLY=true` remains enabled for API inference. If weights are unavailable, embedding search visibly uses the lexical fallback and NLI remains insufficient; model status reports the load state. NLI confidence is a raw, uncalibrated model score and is not proof of authenticity.

On CPU, first model initialization may take a while and use several GB of RAM across all three models. The configured machine was assessed at 16 GB RAM with 12 CPU threads; GPU acceleration is not available in this environment.

### Public news evidence ingestion

News feeds are disabled by default. Configure only exact HTTPS RSS/Atom endpoints after reviewing the source terms and access policy:

```dotenv
NEWS_FEED_ALLOWED_HOSTS=pib.gov.in
NEWS_FEED_SOURCES_JSON=[{"id":"pib-defence","name":"Reviewed official feed name","url":"https://pib.gov.in/path/to/verified-feed.xml","source_type":"official_statement","terms_url":"https://pib.gov.in/terms"}]
```

The example URL is a placeholder, not a confirmed PIB feed. A PIB RSS endpoint request returned HTTP 403 in this environment, so no official Indian article was fetched or included. The service rejects unknown hosts, private/reserved DNS results and redirects, enforces an 8-second timeout and a 2 MiB response cap, and fetches only the configured feed URL (never linked article pages). RSS/Atom excerpts are capped; publisher/API terms must permit the configured use. Licensed APIs are not wired to credentials or a provider adapter; use curator-approved manual summaries until an authorized adapter is configured.

Authorized curators can also manually add a public source URL with a permitted short excerpt/summary in **News evidence review**. URLs are stored, not fetched; never paste full copyrighted articles. Every RSS or manual article is pending until a reviewer checks provenance, public/legal access, classification, and correction status. Unknown, opinion, unverified, corrected, or retracted material is excluded from automatic claim evidence. Approved citations include source class, original URL, publication/retrieval timestamps, and a content hash.

To run the new reproducible news evaluation on an independently reviewed JSONL collection:

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_news evaluation\news-reviewed.jsonl --output evaluation\results\news-evaluation.json
Set-Location ..
```

No manually reviewed real-world defence-news collection is included. The available external feed request was denied (HTTP 403), and the workspace has no independent annotator; do not generate results or claim model performance until a consented, source-verified collection is curated and labeled. The evaluator rejects empty datasets rather than emitting placeholder metrics.

### Tests, frontend build, and labeled evaluation

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm run build
Set-Location ..
Set-Location backend
.venv\Scripts\python.exe -m scripts.evaluate_models evaluation\labeled-example.jsonl
Set-Location ..
```

### Train the optional offline URL classifier

Obtain the UCI PhiUSIIL CSV under its published license and pass its local path. The dataset is not bundled.

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.train_url_classifier "C:\path\to\PhiUSIIL_Phishing_URL_Dataset.csv" `
  --dataset-name "UCI PhiUSIIL Phishing URL" `
  --dataset-source "https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset" `
  --phishing-label 0
Set-Location ..
```

The model is stored under ignored `backend\var\`; measured evaluation JSON is under ignored `backend\evaluation\results\`. The classifier's raw score is uncalibrated; its output is not proof a site is phishing, safe, or official.

### Container deployment foundation

See [deployment and operations](docs/deployment.md). It requires a private `.env`, a sufficiently long curator key, and a database password; no credentials are checked in.

```powershell
Copy-Item .env.example .env
# Configure DATABASE_URL, POSTGRES_PASSWORD, and CURATOR_API_KEY in .env.
docker compose up --build -d
Invoke-RestMethod http://127.0.0.1:8080/api/health
```

`scripts.evaluate_models` evaluates caller-provided prediction labels; it does not run models. To run actual cached embedding, NLI, NER, extraction, retrieval, and end-to-end inference against the bundled labeled scenarios:

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.run_inference_evaluation evaluation\synthetic-inference.jsonl
Set-Location ..
```

The inference run writes JSON and Markdown under `backend\evaluation\results\`. Its three examples are synthetic only; their scores are not model-performance claims. Replace them with consented, independently labeled evaluation data before reporting real-world results. Heavy checkpoint tests are opt-in with `$env:VAJRA_RUN_MODEL_TESTS="1"` before running `pytest backend\tests\test_model_inference.py`.

## Curator workflow

1. Configure a private `CURATOR_API_KEY`, run both servers, and open **Reference review**.
2. Upload a public PDF and enter its notice metadata and source URL. The backend checks HTTPS/public-host syntax, validates/parses the PDF, computes SHA-256, and rejects duplicates.
3. Newly ingested versions have `pending` status. Pending documents are not searchable and never enter verification.
4. A curator independently checks the issuing authority/source and public accessibility, records notes, and approves. Approval creates page-aware chunks and embeddings.
5. To update a source, submit a new version under the same reference ID. It remains pending; the prior approved version remains active until the new version is approved, then the prior one becomes superseded.

Automated URL checks do not prove domain ownership or official status. The app never fetches a supplied URL; source authenticity and legal/public access review remain human responsibilities. The shared API key establishes one curator role, not individual identity or a production-grade multi-user authorization system.

`backend\reference_catalog.json` is retained as an empty Phase 1 schema artifact and is **not** the runtime catalog. Runtime approved references and their documents are stored in the configured database.

## Project structure

```text
backend/
  app/                 FastAPI APIs, SQLAlchemy entities, PDF, retrieval, NLP/NLI, and evaluation services
  scripts/             Reproducible URL, model, and news evaluation CLIs
  tests/               Synthetic unit/API workflow tests
  requirements-ai.txt  Optional PyTorch/Transformers/Sentence Transformers packages
frontend/
  src/                 React UI, report rendering, curator review, and API client
docs/                  API, architecture, schema, methodology, evaluation, and tests
requirements.txt       Base backend dependencies
```

## Documentation

- [API contract](docs/api.md) · Swagger/OpenAPI at `http://127.0.0.1:8000/docs`
- [Architecture and trust boundaries](docs/architecture.md)
- [Database schema and version policy](docs/database.md)
- [AI/ML methodology](docs/methodology.md)
- [Evaluation guide and dataset contract](docs/evaluation.md)
- News article provenance, curator review, and news-evaluation contract (see [docs/api.md](docs/api.md) and [docs/database.md](docs/database.md))
- [Automated and manual test cases](docs/test-cases.md)
- [URL classifier dataset and measured baseline](docs/dataset-url-risk.md)
- [Deployment and operations](docs/deployment.md)
- [Academic project report outline](docs/project-report.md)
- [Security review and dependency-audit notes](docs/security.md)

## Safety and limitations

- This independent educational project is not affiliated with or endorsed by the Indian Armed Forces or any defence authority. It is not an official determination or legal advice.
- Uploaded notice PDFs are analyzed in memory and not retained. Curator-ingested reference PDFs are stored in the configured database for review, source viewing, and version history.
- URLs are never fetched; private/local destinations are rejected during reference ingestion. Application links extracted from notices are displayed as untrusted text.
- Rule-based extraction and token-classification scores are uncalibrated. They may miss tables, unusual layouts, scanned text without OCR, and unlabeled claims.
- Sentence Transformers, NER, and NLI are not bundled with weights. Their absence is visible in model status. SQLite’s hashed lexical fallback is not contextual semantic retrieval.
- The URL model is a general UCI-data baseline, not a defence-specific classifier. Its test split is host-grouped but remains susceptible to dataset bias and drift; the raw score is not calibrated.
- The included API rate limiter is process-local; use shared gateway controls for multiple workers. Production deployment still needs managed TLS, per-user roles, secure database permissions, retention controls, centralized audit logs, threat modeling, and curator change control. Do not expose the development server directly to the public internet.
