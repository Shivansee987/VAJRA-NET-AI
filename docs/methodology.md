# AI/ML methodology, evaluation, and future work

## Implemented Phase 1 method

Phase 1 uses deterministic document parsing and explicit evidence matching. It intentionally does not claim an AI model has verified a real-world notice.

1. **Input checks:** declared PDF MIME type and extension, PDF file signature, byte cap, page count cap, encryption rejection, and page-dimension bound.
2. **Text extraction:** PyMuPDF text layer extraction. OCR through Tesseract/Pillow is attempted only when the document text layer is effectively empty and the executable is installed.
3. **Information extraction:** conservative labeled-line patterns recognize organization, recruitment title, notification number, labeled dates, and eligibility; HTTPS URLs with application/recruitment-like paths or query strings are listed as possible application links.
4. **Record association:** exact normalized notice number is preferred. If no number record is found, the parser requires exact normalized organization and recruitment title to associate a candidate catalog record.
5. **Field comparison:** exact normalized string matching after case, punctuation, and whitespace normalization. No fuzzy score is presented as proof. Any matched-field conflict is a discrepancy; any missing catalog coverage prevents an overall supported outcome.
6. **Outcome:** a supported outcome requires a candidate reference and evidence for every extracted field. A discrepancy requires a compared value that differs. Otherwise, including an empty catalog/no candidate, the result is insufficient evidence.
7. **Trace:** the report stores extracted values, per-field submitted/reference values, source citation metadata, OCR/page metadata, and the final outcome.

The parser may miss unlabelled text, tables, alternative date wording, or fields embedded in images. A `Supported by Official Evidence` result only describes the extracted fields matched against the currently curated catalog. It is not a comprehensive document-authenticity guarantee.

## Catalog review protocol

The local catalog begins empty. A curator should retrieve public material through a separately approved workflow, confirm issuing authority and URL independently, transcribe relevant fields with source page/section notes when available, record the review date, and review changes before deployment. The runtime verifies JSON shape and HTTPS syntax only; it does not prove that the site is official, that the data is current, or that a transcribed value is accurate.

## Evaluation plan

No real-world performance figures are asserted. Build a consented, versioned test set with document-level source provenance and expert-reviewed field annotations. Keep a separate holdout set and report sample sizes with all metrics.

| Area | Suggested metric | Measurement |
|---|---|---|
| Text extraction | Character/word error rate | Compare extracted PDF/OCR text against human transcription |
| Field extraction | Precision, recall, F1 per field | Compare each detected value with expert-labeled spans |
| Record association | Top-1 accuracy and false association rate | Measure whether a notice maps to the correct curated reference |
| Claim comparison | Precision, recall, F1 per outcome | Expert adjudication of supported/discrepancy/insufficient on held-out documents |
| Evidence traceability | Citation completeness | Fraction of supported/discrepant fields with a valid source citation |
| Robustness | Invalid-input rejection rate | Test corrupted, encrypted, oversized, and adversarially malformed PDFs |
| Operations | Latency and memory by size/page count | Repeat measurements on disclosed hardware and representative documents |

Record OCR engine/version, parser/catalog version, annotation guidelines, disagreement handling, split methodology, and confidence intervals. Do not tune a threshold on the holdout set or treat a high aggregate score as proof that any individual public notice is genuine.

## Future scope (not implemented)

- Curated and versioned public source ingestion with human approval and revocation.
- PDF table/layout-aware parsing, OCR language packs, and extraction review/correction UI.
- Recruitment entity models trained and evaluated on authorized, annotated public documents.
- Semantic retrieval using Sentence Transformers and PostgreSQL `pgvector`, with chunk-level citations.
- Optional natural-language inference as a triage signal, calibrated and evaluated against human-reviewed examples; it must not replace explicit source evidence.
- Website-risk analysis with defensive URL feature extraction; any DNS/network enrichment must use an SSRF-safe egress design.
- Defence-news claim decomposition and cited public evidence retrieval.
- Authentication, role-based curator access, audit log, data retention/export controls, rate limiting, deployment telemetry, and accessibility testing.
- An explanation assistant restricted to retrieved citations and explicit uncertainty; no unsupported generation.
