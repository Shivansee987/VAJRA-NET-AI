# AI/ML and verification methodology

## Evidence constraints

The project is an independent educational tool and does not claim affiliation with or endorsement by the Indian Armed Forces or a defence authority. It uses public documents only. No official notices are included in the repository. Curators must check source provenance and public accessibility before approval; automated checks do not establish that a domain is official.

## Extraction

1. Validate PDF type/signature, byte/page limits, encryption, and page dimensions.
2. Extract text/page spans through PyMuPDF. If there is no useful text layer, optionally invoke local Tesseract OCR.
3. Use explicit-label rule patterns for organization, title, notification number, publication date, application dates, eligibility, age, education, and HTTPS apply/recruitment links.
4. Optionally run token-classification NER (`dslim/bert-base-NER`) as a suggestion source. NER token scores are uncalibrated and are not independently used for verification decisions.
5. Return missing fields explicitly. Rule extraction exposes `score: null` and an uncalibrated method; it does not invent confidence probabilities.

This baseline can miss tables, alternate phrasing, multi-column layouts, and unlabelled statements. OCR availability requires an OS-level Tesseract installation.

## Reference governance

New source PDFs are hashed and stored as `pending`. Curators supply/confirm metadata, independently review the issuing authority and public source, and attest through an authenticated approval request. Only approved versions receive chunks/vectors and enter search. A revision is pending until approved; approval supersedes the older approved version. Duplicate hashes and duplicate source URL/notification-number pairs are rejected.

The source URL validator enforces HTTPS and rejects obvious local/private destinations. It intentionally performs no DNS lookup or HTTP request. This prevents SSRF through URL retrieval but means official-domain validation is a manual task.

## Semantic retrieval

- Split each approved document into overlapping page-aware text chunks with source-page provenance.
- If cached Sentence Transformers (`sentence-transformers/all-MiniLM-L6-v2`) is available, generate normalized 384-dimensional embeddings.
- PostgreSQL stores embeddings in `pgvector` and orders by cosine distance using `<=>` and an HNSW index.
- SQLite stores vectors as JSON and computes cosine similarity locally.
- If pretrained embedding dependencies or weights are missing, use a stable hashed word/phrase n-gram vector as a **lexical fallback**. It is not contextual semantics; the API/dashboard labels it explicitly.
- Return passage content, source URL, reference version, document SHA-256, page and similarity rank. Similarity is candidate ranking only, never authenticity evidence.

Search queries join only approved reference versions. User-uploaded notices and pending reference documents are not indexed for official search.

## NLI and outcome policy

When local Transformers weights for `cross-encoder/nli-deberta-v3-small` are available, pair a retrieved source passage (premise) with a rule-extracted claim (hypothesis), map model label metadata to supported/contradicted/neutral, and apply a configurable provisional score cutoff. Scores are raw model outputs, **not calibrated probabilities**. The report states whether pretrained NLI ran.

If weights are unavailable, unresolved claims stay insufficient. Direct exact normalized comparisons against curator-reviewed structured fields can still identify matches or conflicts. NLI cannot override an exact metadata conflict. Disagreement across approved records remains insufficient. A positive overall outcome requires an identity match and coverage for every extracted field; extracted-only coverage is not comprehensive document authentication.

## Explanation generation (RAG)

The app does not call an LLM. It retrieves passages from approved references, compares structured fields/NLI outputs, and composes deterministic explanation templates. Every comparison citation includes its exact approved version, source URL, PDF hash, page and excerpt. If no approved passage exists, no citation or fact is generated and the result communicates uncertainty.

## Offline URL risk baseline

The website-risk endpoint parses submitted URL text without HTTP requests or DNS. Sixteen normalized URL/domain features feed transparent rule indicators and a points-based category. A separately displayed optional Logistic Regression model is trained from the UCI PhiUSIIL URL CSV after exact-normalized duplicate removal and hostname-grouped train/test splitting. Its raw score is not calibrated; the model cannot determine ownership, page behavior, official affiliation, or safety. See the [dataset provenance, reproduction steps, and measured split metrics](dataset-url-risk.md).

## News claim workflow

Input is bounded and split into sentence-level claims. Each claim searches only approved reference chunks, retaining the exact cited source/version/page/hash. Local NLI maps entailment to supported, contradiction to contradicted, and neutral/unavailable to insufficient; mixed evidence is insufficient. NER entities are suggestions and do not determine the verdict. Missing source coverage never implies falsity.

## Model loading and privacy

AI libraries are optional in `backend/requirements-ai.txt` because PyTorch/model weights are large. `AI_MODELS_LOCAL_ONLY=true` prevents automatic checkpoint downloads during API use; `scripts.cache_models` downloads pinned snapshots into `MODEL_CACHE_DIR` (default `~/.cache/vajra-net-ai/models`) outside the repository and records each resolved revision. The CPU requirements cap Torch below 2.16 because the installed 2.16 wheel removed a JIT API required by the selected DeBERTa implementation. Review model cards/licenses and institutional policy before use. Uploaded recruitment PDFs are not persisted; curator-supplied reference PDFs are persisted in the configured database. No API key is required for model calls and no LLM key is stored.

## Current validation status

- **Tested:** The cached MiniLM embedder returns normalized 384-dimensional vectors; DeBERTa NLI ran real supported/contradicted/neutral examples; BERT NER returned an organization suggestion. All checkpoint revisions are recorded by the cache helper. Backend and frontend validation results are reported with the run; synthetic inference metrics are stored separately and must not be presented as real-world accuracy.
- **Not established:** scanned-PDF OCR with a local Tesseract binary, PostgreSQL runtime/HNSW behavior, official-source ownership, calibration, or real-world accuracy.
- **URL baseline:** the UCI host-grouped test split was measured, but it is general-domain data and does not establish defence-recruitment performance or temporal robustness.
- **No model accuracy or real-world performance is asserted.** Synthetic fixture scores establish only measured behavior on those fixtures.

See the [evaluation guide](evaluation.md) for a labeled-dataset contract and metric definitions.
