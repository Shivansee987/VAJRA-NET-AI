# VAJRA-NET AI — project report outline

## Problem statement

Applicants and readers encounter recruitment notices and defence-related claims through documents and websites whose provenance may be unclear. Manual confirmation against official sources takes time, while a similarity score or fluent explanation can create unjustified confidence. This project provides a research platform that extracts observable claims, compares them with curator-approved public evidence, and explicitly reports unresolved cases.

The system does not authenticate a PDF or a website, determine official status from appearance, or replace an issuing authority.

## Objectives

1. Extract labeled recruitment details from bounded PDF uploads without retaining user-uploaded file bytes.
2. Maintain a versioned public-reference catalog with human review, hash provenance, and approved-only retrieval.
3. Compare claims against cited evidence and preserve an insufficient-evidence outcome.
4. Analyze submitted URL strings offline with explainable features and an optional public-dataset baseline classifier.
5. Assess defence-news claims using approved-source retrieval, optional NLI, named-entity suggestions, and source citations.
6. Persist report records for database-backed analytics, search, history, and PDF export.
7. Provide a reproducible testing, model-evaluation, deployment, and security foundation.

## Literature review outline

The final academic review should summarize and compare primary papers, benchmark documentation, and official guidance in these areas:

- Information extraction from semi-structured and scanned PDF documents: rule-based baselines, OCR limitations, layout-aware methods, and field-level evaluation.
- Dense passage retrieval and sentence embeddings: lexical baselines versus semantic ranking, domain shift, and retrieval recall metrics.
- Natural-language inference and automated fact checking: entailment/contradiction/neutral labels, evidence sufficiency, calibration, and human adjudication.
- Phishing URL detection: URL lexical features, host/domain leakage in random splits, temporal drift, dataset provenance, and false-positive costs.
- Human-in-the-loop source governance: provenance, versioning, approval workflow, citation traceability, and uncertainty communication.
- Privacy and security of document-analysis services: untrusted parser inputs, upload bounds, SSRF prevention, secrets, auditability, and safe deployment.

For each area, identify the research question, datasets and licensing, baseline/model assumptions, evaluation methodology, reported limitations, and applicability to this system. Use independently verified scholarly/official citations in the submitted thesis; do not treat this outline or the application output as a literature review.

## Architecture and data model

See [architecture and trust boundaries](architecture.md), [database schema and lifecycle](database.md), and [API contract](api.md). The runtime is React/TypeScript/Vite, FastAPI, SQLAlchemy, SQLite for local development, and PostgreSQL/pgvector for container deployment. References require manual review before indexing or claim verification.

## ML methodology and datasets

- Recruitment extraction: conservative labeled rules, normalized fields/dates, missing-field reporting, optional local NER suggestions.
- Evidence retrieval: Sentence Transformers embeddings when local weights are available; explicitly labeled lexical fallback otherwise.
- NLI: local DeBERTa checkpoint when available; the result is thresholded and uncalibrated, and exact structured-field conflicts remain deterministic.
- Website risk: 16 offline URL features; explainable rule score/category; optional class-balanced logistic regression kept as a separate output.
- News verification: sentence-level claims, approved-only passage retrieval, optional NLI; NER does not decide outcomes.
- Recruitment evaluation fixtures are synthetic and not a real-world benchmark. URL classifier provenance, preprocessing, host split, checksum, measured metrics, and limitations are in [URL dataset documentation](dataset-url-risk.md).

## Security analysis

Assets include curator reference PDFs, extracted text, citations, user reports, database credentials, and the curator token. Threats include malformed PDF parser inputs, untrusted URL fetch/SSRF, unapproved evidence use, credential exposure, report-data disclosure, forged proxy headers, and rate-limit evasion.

Implemented controls include byte/page/type/signature limits; in-memory parsing of user PDFs; no URL fetching or DNS; public/HTTPS checks for curator metadata; approved-only reference search; version/hash citations; a shared constant-time checked curator token; environment-based secrets; restrictive CORS; process-local POST limits; persistent audit events for reference changes; redacted URL storage; PDF `nosniff`/sandbox headers; and database-backed report filters. Residual risks include shared curator identity, process-local limits, lack of centralized/tamper-resistant logging, uncalibrated models, unreviewed deployment infrastructure, retention policy gaps, and unaudited model artifact distribution. The current dependency scan result and contextual Pillow advisory are recorded in [security review notes](security.md). See [deployment guidance](deployment.md).

## Test cases and observed results

See [test cases](test-cases.md). The backend tests use generated PDFs and clearly synthetic text fixtures. Record actual test commands and outcomes in the final submission; do not infer model quality from passing tests.

The UCI URL baseline's actual held-out metrics and confusion matrix are documented in [dataset evaluation](dataset-url-risk.md). They measure the described dataset split, not defence-sector deployment quality. No public-site crawl or live URL validation is performed.

## Limitations and future work

- Populate references only through a documented, curator-reviewed public-source process.
- Build permissioned, representative datasets for recruitment extraction and news verification; label independently and adjudicate disagreements.
- Add temporal and external-site evaluation, confidence calibration, subgroup/error analysis, and model artifact signing.
- Add individual accounts/roles, distributed rate limiting, robust audit retention, formal privacy/retention policies, monitoring, and restore drills.
- Improve PDF layout/OCR extraction with separately evaluated document models; preserve exact page citations.
- Extend semantic retrieval only with explicit provenance and test that unapproved/superseded sources remain excluded.
- Evaluate URL risk against current, independently labeled domain data without visiting submitted user targets in production.
