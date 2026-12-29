# VAJRA-NET AI — Final B.Tech CSE Project Report

**Tagline:** Verify Intelligence. Detect Deception. Build Trust.
**Repository:** `C:\VAJRA-NET AI` · **Branch:** `main` · **Report Date:** 2026-12-29

> **Scope & honesty notice:** Every metric, test count, source hash, and validation status in this report reflects actual verified workspace outputs. Real-world defence-news classification accuracy is explicitly **`NOT TESTED`** due to zero independently adjudicated human labels. This independent educational project is not affiliated with the Indian Armed Forces or any government body.

---

## 1. Abstract

VAJRA-NET AI is an evidence-first verification and threat-assessment prototype built to assist applicants, researchers, and reviewers in examining Indian defence recruitment PDF notices, suspicious website URLs, and public defence-related news claims. Unlike generative chatbots that risk hallucinating citations, the platform starts with an empty reference catalog, enforces human curator approval before any source becomes searchable, grounds every assessment in retrieved verbatim passages with SHA-256 provenance and source URLs, and explicitly returns **Insufficient Evidence** when verified evidence is absent, incomplete, or conflicting.

## 2. Problem Statement

Citizens and defence aspirants frequently encounter unverified recruitment PDFs, lookalike phishing links, and forwarded defence news claims. Manual verification against official portals is slow, while naive similarity scores or fluent LLM outputs create unjustified confidence. The core engineering challenge is combining automated NLP/ML triage with strict provenance governance, SSRF-safe ingestion, and explicit abstention so uncertain cases escalate to human review rather than generating false assurances.

## 3. Objectives

1. Extract structured fields from untrusted recruitment PDFs in memory without storing uploaded user files.
2. Maintain a versioned, curator-approved official reference catalog with SHA-256 deduplication and page-level citations.
3. Detect suspicious URL patterns offline (no DNS/HTTP visits) with explainable indicators and an optional non-pickle ML classifier.
4. Support defence-news claim verification using curator-approved official statements and independent reporting, combining hybrid retrieval, pretrained NLI, sentence-level citation, temporal awareness, and multi-domain corroboration rules.
5. Handle headline-only official RSS feeds (specifically India's PIB RSS feed) safely through a **News Discovery Queue** without scraping linked pages or fabricating article text.
6. Provide audited Human Review workflows separating immutable AI assessments from human decisions.
7. Deliver reproducible evaluation tooling, automated regression tests, security hardening, and database-backed analytics.

## 4. Existing System Limitations (Addressed & Open)

- **LLM-only fact checkers:** risk fabricating sources/citations — avoided via deterministic evidence-grounded templates with zero LLM calls.
- **Unrestricted RSS scrapers:** vulnerable to SSRF, DNS rebinding, redirects, XML entity attacks, and copyright violations — mitigated via strict allowlists and manual curator enrichment for headline-only feeds.
- **Silent evidence omission:** naive missing-match systems imply claims are "fake" — replaced with explicit **Insufficient Evidence** and **Human Review Required** verdicts.
- **Open limitations:** shared single `CURATOR_API_KEY` (no per-user IAM/MFA), process-local rate limiting, uncalibrated raw model scores, SQLite default runtime, open `pillow 13.0.0` advisory (`CVE-2026-137940`), and no adjudicated real-world news benchmark corpus yet.

## 5. Proposed Architecture

See [architecture.md](architecture.md) and [api.md](api.md).

- **Frontend (Presentation Layer):** React 19, TypeScript 5.7, Vite 6, Tailwind CSS, Recharts. Communicates with FastAPI over CORS-restricted JSON/FormData APIs with `AbortController` timeouts (`15s` default, `90s` for AI routes). Curator keys stay in component memory only.
- **Backend (API & Orchestration):** FastAPI with modular routers (`routes.py`, `reference_routes.py`, `analysis_routes.py`, `news_routes.py`), Pydantic v2 strict schemas (`extra="forbid"`), process-local sliding-window rate limiting, and structured audit logging.
- **Verification & AI Engine:** PyMuPDF + optional Tesseract OCR, conservative rule extraction, shared abbreviation/line-wrap-aware sentence segmentation (`text_segmentation.py`), Sentence Transformers (`all-MiniLM-L6-v2`) with lexical fallback, DeBERTa NLI (`cross-encoder/nli-deberta-v3-small`) with batched inference and hashed caching, BERT NER (`dslim/bert-base-NER`, UI suggestions only), and a JSON Logistic Regression URL classifier.
- **Persistence Layer:** SQLAlchemy 2.0 ORM, Alembic migrations (`091a8a3f036d` → `3c6d9b21a7f4` → `4e7f8a92b1c3`), local SQLite (project-root-anchored via `resolve_database_url()`), and documented PostgreSQL/`pgvector` deployment foundation.

## 6. Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python `3.13.7`, FastAPI, SQLAlchemy, Alembic, Pydantic v2, httpx, PyMuPDF, Pillow `13.0.0` |
| AI/ML (local-only) | PyTorch (CPU), Hugging Face Transformers, `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/nli-deberta-v3-small`, `dslim/bert-base-NER`, scikit-learn Logistic Regression (JSON artifact) |
| Frontend | Node.js `v22.19.0`, npm `10.9.3`, React `19`, TypeScript `5.7.2`, Vite `6.4.6`, Tailwind CSS `3.4.17`, Recharts, Lucide React |
| Storage & Ops | SQLite (verified runtime), PostgreSQL + `pgvector` (foundation, untested live), Docker Compose + Nginx config |

## 7. AI/ML Methodology

- **Sentence Segmentation:** `backend/app/services/text_segmentation.py` joins soft line wraps inside prose while respecting blank lines, terminal punctuation, lists, military ranks, initials, months, and government abbreviations (`Lt. Gen.`, `Dr.`, `Advt. No.`, `Rs.`, `Dec.`).
- **Retrieval & Relevance Gating:** combines lexical overlap (with English stopword filtering) and cosine similarity (`0.55 * lexical + 0.45 * max(0, semantic)`). Queries with ≥4 significant tokens require ≥2 matched tokens and ≥30% overlap to prevent loosely related unrelated claims from triggering high-confidence false NLI contradictions.
- **Sentence-Level NLI Premise Selection:** selects the best-matching sentence inside each approved article before passing `(premise, hypothesis)` to DeBERTa NLI — fixing a real-world failure observed on `PRID=2356119` where full-article premises collapsed factual and contradicted claims to `neutral` (`0.994` / `0.993`).
- **Performance Caching:** thread-safe singleton model loaders, bounded `OrderedDict` cache for public approved-document embeddings (`max 2,048`, keyed by `news:{content_hash}`), single-pass DB preloading, batched NLI across multi-claim requests, and a SHA-256-keyed bounded NLI result cache (`max 1,024`, zero raw claim text retained).
- **URL Risk Model:** 16 lexical URL features, explainable rule score, and an optional class-balanced Logistic Regression trained on UCI PhiUSIIL (`dataset 967`, CC BY 4.0, host-grouped split). See [dataset-url-risk.md](dataset-url-risk.md).

## 8. Database Architecture

10 application tables ([database.md](database.md)): `verification_reports`, `reference_versions`, `reference_chunks`, `website_risk_reports`, `news_verification_reports`, `news_evidence_articles`, `news_discovery_candidates`, `news_claim_reviews`, `audit_events`, and `alembic_version`. Key invariants: SHA-256 uniqueness on references and news articles, URL-hash uniqueness on discovery candidates, cascading FKs on chunks/claim reviews, and immutable separation of AI reports vs human decisions.

## 9. News Verification Workflow

1. **Discovery / Intake:** Curator fetches allowlisted official RSS feeds (`pib-english-releases` → `https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3`). Excerpt-bearing items become `pending` articles; headline-only items become `pending` rows in `news_discovery_candidates` (**never** evidence). Manual excerpts are accepted via `POST /api/news/articles` (`<=4,000` chars).
2. **Manual Enrichment:** Curator opens the official URL manually and adds a permitted excerpt (`POST /api/news/discovery/{id}/enrich` → `pending` `NewsEvidenceArticle` with `ingestion_method="rss_discovery"`).
3. **Human Approval & Correction Tracking:** Only curator-approved articles with `source_type ∈ {official_statement, independent_reporting}` and `correction_status = none_known` enter retrieval. Re-review immediately excludes corrected/retracted/unknown records.
4. **Claim Assessment:** `POST /api/news/verify` segments text, retrieves approved passages, runs batched NLI, surfaces temporal context, and promotes `supported`/`contradicted` automatically only with ≥2 distinct source domains and no explicit year mention — otherwise escalates to **`Human Review Required`**. Missing/mixed evidence yields **`Insufficient Evidence`**.

## 10. Human Review Workflow

- Pending claim reviews are requested from `/news` (`POST /api/news/reports/{id}/review-request`) and decided on `/news-review` (`POST /api/news/reviews/{id}/decision`).
- Original AI reports in `news_verification_reports` are **never mutated**.
- `GET /api/news/reviews/completed` (curator-only) returns completed decisions alongside original AI verdict, reviewer notes, timestamps, linked evidence, and `audit_events`.
- `GET /api/news/reports/{id}/reviews` syncs review status back to `/news` across page refreshes (without exposing private curator notes).

## 11. Phishing Detection (Offline URL Risk)

- String-only offline URL parsing (`backend/app/services/url_risk.py`) — zero HTTP, redirect, or DNS calls.
- Sensitive userinfo, path, query, and fragment are redacted before storage.
- Outputs rule-based risk category separately from the optional UCI-trained Logistic Regression label (`phishing`/`legitimate`) and raw uncalibrated score. Low observed risk is never presented as "safe" or "official".

## 12. Recruitment Verification

- Validates PDF extension, MIME, `%PDF-` signature, size (`<=10 MB`), page count (`<=100`), encryption, and dimensions; parses in memory without persisting user PDF bytes.
- Extracts labeled fields with explicit missing-field markers and optional NER suggestions (never verdict inputs).
- Compares strictly against curator-approved `reference_versions` with exact normalized metadata precedence over NLI and page-level PDF/SHA-256 citations.

## 13. Testing Methodology

- Automated unit & API integration tests (`pytest backend\tests`): synthetic PDFs, mocked RSS/DNS/HTTP, SQLite isolation per fixture, authorization negative tests, rate-limit tests, and Alembic migration tests.
- Opt-in real pretrained inference tests (`VAJRA_RUN_MODEL_TESTS=1`).
- Offline security & HTML parser suite for `fetch_phase14_pib.py` (`36` tests, mocked DNS/HTTP).
- TypeScript static checking (`npx tsc --noEmit`), Vite production build (`npm run build`), static XSS/secret scans, `npm audit`, `pip check`, and `pip-audit`.
- Consistent SQLite backup/restore drill and isolated Alembic baseline dry run (`stamp 4e7f8a92b1c3` on temp copy only).

## 14. Verified Results

| Area | Verified Result |
|---|---|
| Backend pytest (`backend\tests -q`) | **59 passed, 0 failed, 4 skipped** (`75.59s`, Phase 12 run) |
| Opt-in real AI tests (`test_model_inference.py`) | **4 passed, 0 failed** (`57.20s`) |
| `fetch_phase14_pib.py` offline security suite | **36 passed, 0 failed** (`0.36s`) |
| Frontend `tsc --noEmit && npm run build` | **PASS** (`28.42s`; chunk warning: `index-BsvMhBQj.js`, `519.59 kB`) |
| URL classifier (UCI PhiUSIIL, 47,409 host-grouped test rows) | Accuracy **`0.97427`**, Macro F1 **`0.97362`**, Phishing P/R/F1 **`0.98888 / 0.95085 / 0.96949`** *(general UCI split, not defence-domain metric)* |
| 5-claim news verify latency (solo, 10 approved articles) | Uncached: `1,821.05 ms` → **`1,165.64 ms`** (-36.0%); Repeat cached: `1,897.68 ms` → **`296.40 ms`** (-84.4%, 6.4× faster); SQL `13` → `5` |
| Discovery ingest / dedup (20 headline-only items) | Ingest **`42.34 ms`** (60 SQL); Dedup **`12.40 ms`** (20 SQL) |
| Live official PIB sources verified (read-only) | **6 genuine releases** (3 MoD: `PRID=2356119`, `2356769`, `2356753`; 3 policy controls: `2356689`, `2356735`, `2356717`) |
| Real-world news verification accuracy | **`NOT TESTED`** (`0` adjudicated ground-truth labels) |
| Backup & restore drill | **`PASS`** (`backups/vajra_net_backup_20261229T153904Z.db`, SHA-256 verified, `integrity_check = ok`, `foreign_key_check = []`) |
| Isolated Alembic baseline dry run | **`PASS`** (temp copy stamped `4e7f8a92b1c3`; active DB byte-identical) |

## 15. Evaluation Limitations

See [final-evaluation-report.md](final-evaluation-report.md). Only `1` real official source (`PRID=2356119`) is approved in the active database, `0` independent dual-annotated ground-truth labels exist, and `3` claim reviews remain `pending` for human decisions.

## 16. Security Considerations

See [final-security-assessment.md](final-security-assessment.md). Highlights: `npm audit` = `0` vulnerabilities, `pip check` = clean, `pip-audit` = **1 unresolved advisory** (`pillow 13.0.0`, `CVE-2026-137940`, no fix version listed). Shared `CURATOR_API_KEY`, process-local rate limiting, and pre-request DNS TOCTOU require deployment-grade hardening before public exposure.

## 17. Future Scope

1. Complete dual blind human annotation and run `backend/scripts/evaluate_news.py` on an expanded multi-domain defence corpus (including procurement, recruitment, and independent reporting).
2. Add per-user IAM/MFA/RBAC, distributed rate limiting, outbound egress allowlisting, TLS termination, and centralized tamper-resistant logging.
3. Baseline active DB via Alembic (guarding `ix_reference_chunks_embedding_hnsw` for PostgreSQL), migrate to live PostgreSQL/`pgvector`, and validate Docker deployment & restore drills.
4. Calibrate NLI/URL confidence scores, handle multi-line PIB headline layouts more robustly, optimize Vite bundle chunking, and upgrade Pillow when a fix for `CVE-2026-137940` is released.

## 18. Conclusion

VAJRA-NET AI delivers a coherent, security-conscious, evidence-first local prototype integrating recruitment PDF checking, offline phishing-URL assessment, SSRF-hardened official PIB headline discovery, batched/cached NLP claim verification, and audited Human Review governance. All core engineering controls and automated tests pass, while real-world news accuracy and production deployment controls remain honestly documented as pending before public release.

## 19. References

1. Press Information Bureau (PIB), Government of India — Official RSS Feed & Copyright Policy (`https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3`, `https://www.pib.gov.in/content/102_2_Copyright-Policy.aspx?reg=3&lang=1`).
2. UCI Machine Learning Repository — *PhiUSIIL Phishing URL (Website)*, Dataset 967 (CC BY 4.0): `https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset`.
3. Reimers, N. & Gurevych, I. — *Sentence-BERT* (`sentence-transformers/all-MiniLM-L6-v2`, Apache-2.0).
4. He, P. et al. — *DeBERTaV3* (`cross-encoder/nli-deberta-v3-small`, Apache-2.0).
5. `dslim/bert-base-NER` — Token Classification NER checkpoint (MIT).
6. Repository technical docs: [architecture.md](architecture.md), [api.md](api.md), [database.md](database.md), [dataset-url-risk.md](dataset-url-risk.md), [real-world-evaluation-protocol.md](real-world-evaluation-protocol.md), [phase12-validation-report.md](phase12-validation-report.md), [phase13-evaluation-report.md](phase13-evaluation-report.md).
