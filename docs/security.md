# Security review notes and dependency audit

## Implemented safeguards

- URL analysis is string-only: no DNS, HTTP, redirect following, or arbitrary URL access. Curator source URLs are syntax-validated and never fetched.
- PDF type/signature, byte count, page count, encryption state, and page dimensions are checked before bounded parsing. User uploads are not retained as files.
- URL reports redact user-info, path, query, and fragment content before persistence; they retain only the normalized domain and derived indicators/features.
- Curator tokens come from environment configuration and are compared in constant time. The UI keeps the shared token in memory. Report creation and reference mutations persist non-secret audit metadata; failed authentication is logged without the supplied credential.
- Expensive POST routes use a process-local rate window. The supplied reverse proxy overwrites `X-Forwarded-For`; proxy-header trust is opt-in. Production multi-worker deployments require a shared gateway/distributed limiter.
- CORS is restricted by configuration. The container profile serves the UI/API same-origin through Nginx, keeps PostgreSQL/API ports internal, limits upload request size, and adds browser security headers.
- JSON model artifacts are parsed as data; no pickle/joblib deserialization is used by URL inference.
- News evidence accepts only curator-protected manual submissions and explicitly configured RSS/Atom feeds. Manual URLs are not fetched. Feed URLs require an exact configured hostname allowlist, HTTPS, public DNS results, no redirects, an 8-second total timeout, a 2 MiB response cap, bounded item/excerpt counts, and XML DTD/entity rejection. Only feed metadata and short excerpts are ingested; article links are never visited.
- New news sources stay pending; approval requires an authenticated curator attestation, reviewer notes, source classification, and correction status. Unknown/corrected/retracted sources are excluded from automated retrieval. Claim-review decisions are separately stored and audited.

## Dependency audit in this workspace

Commands executed:

```powershell
frontend\npm audit --audit-level=high
backend\.venv\Scripts\pip-audit.exe -r backend\requirements.txt
backend\.venv\Scripts\pip-audit.exe -r backend\requirements-ai.txt
```

`npm audit` reported **0 vulnerabilities**. After upgrading the affected dependency ranges, `pip-audit` reported **one known unresolved advisory**: `CVE-2026-137940` in Pillow 13.0.0, with no fixed version listed at the time of the scan. The advisory describes an integer divide/modulo overflow in `PIL.ImageMath` for crafted signed 32-bit TIFF pixel data when the application performs division or modulo by `-1`.

The current application does not decode user TIFFs or call `PIL.ImageMath`; the OCR path renders a PDF page through PyMuPDF and constructs a Pillow RGB image from those pixel bytes. This makes the described `ImageMath` operation currently unreachable through the implemented path, but the dependency remains flagged and must be monitored for a vendor fix. Do not treat the audit as clean or ignore this advisory in release governance.

The initial scan also found old Pillow, pytest, and Transformers versions. Requirements were updated to Pillow 13, pytest 9, and Transformers 5.27.1; the real model-inference tests were rerun successfully after the Transformers upgrade. `pip check` reported no broken requirements.

## Residual risks

- The shared curator key does not provide per-user identity, MFA, individual audit attribution, or rotation workflows.
- Report access is not user-authenticated; protect the database and network boundary.
- News feeds are disabled by default. DNS validation is performed before the HTTP request, but the HTTP client resolves the configured hostname independently; deploy an outbound egress policy that permits only the reviewed feed hosts to eliminate DNS-rebinding and routing risk. Do not accept feed configuration from end users. Source terms/legal review and licensed API integration are operator responsibilities.
- A `none_known` correction state is a time-of-review attestation, not a guarantee that a publisher will not issue a later correction. Curators must re-review sources and retain correction history operationally.
- Rate limiting is process-local and client-IP-derived, not distributed or abuse-resistant at scale.
- Uploaded PDFs remain untrusted input; parser resource exhaustion and implementation vulnerabilities require continuous dependency updates and limits.
- No production TLS termination, centralized tamper-resistant logging, backup/restore drill, threat monitoring, or public deployment was performed in this workspace.
- URL features and classifiers cannot confirm site legitimacy; NLI/similarity scores are not calibrated proof. An empty evidence set remains insufficient.
