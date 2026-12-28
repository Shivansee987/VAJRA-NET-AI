# Test cases and validation plan

## Automated backend tests

Run from the repository root:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

The current suite checks:

| Case | Expected result |
|---|---|
| Extract explicitly labeled organization, notification number, date lines and HTTPS application link | Parsed values/fields contain the supplied test text |
| Compare a document with an empty catalog | `Insufficient Evidence`; no citations |
| Compare all detected fields to a clearly synthetic fixture reference | Supported outcome with a citation on each evidence item |
| Change a date for the exact matched synthetic notice | `Discrepancy Detected` with a cited `important_dates` conflict |
| Upload a valid generated PDF with an empty catalog | `200`, insufficient outcome, and a retrievable persisted report |
| Upload non-PDF bytes using a PDF MIME declaration | `415` |
| Exceed configured upload size | `413` |

The synthetic reference is defined in a test and is never placed in the runtime catalog.

## Manual browser checks

1. Start backend and frontend using the README commands. Confirm the dashboard API indicator is connected and empty-state analytics show zero actual reports.
2. Open **Recruitment verification**, choose a valid public or synthetic test PDF, and confirm the filename/size are visible before submit.
3. With the default empty catalog, confirm the report says **Insufficient Evidence** and does not present a source citation.
4. Check the report appears on the dashboard/history, open its detail, and verify refresh retains the result.
5. Test a non-PDF, an encrypted PDF, an oversized file, and a scanned PDF with/without Tesseract; confirm explicit validation/errors.
6. Add a reviewed test catalog entry only in a local test copy, then test matching and conflicting fields. Remove it afterward; never represent test content as genuine evidence.
7. Check keyboard navigation, focus visibility, narrow viewport layout, and browser console/API errors.

## Boundaries

The automated tests use synthetic text and a synthetic citation URL. They establish code behavior, not real-world source validity, OCR accuracy, official-source coverage, production security, or predictive AI/ML performance.
