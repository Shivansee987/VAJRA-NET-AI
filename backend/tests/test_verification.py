import json
import io

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.config import get_settings
from app.services.recruitment import (
    CatalogError,
    OfficialReference,
    create_verification_report,
    extract_recruitment_fields,
    load_catalog,
)


DOCUMENT = """Organization: Ministry of Example
Recruitment title: Junior Example Officer
Notification No: EX-2026-01
Application start date: 01 January 2026
Application deadline: 31 January 2026
Eligibility: Bachelor's degree in computer science
Apply: https://example.gov.in/recruitment/apply
"""

REFERENCE = OfficialReference(
    id="test-reference",
    authority="Synthetic test authority",
    title="Synthetic test reference (not a real notice)",
    source_url="https://example.gov.in/notice",
    reviewed_at="2026-01-01",
    fields={
        "organization": ["Ministry of Example"],
        "recruitment_title": ["Junior Example Officer"],
        "notification_number": ["EX-2026-01"],
        "important_dates": [
            "application_start: 01 January 2026",
            "application_deadline: 31 January 2026",
        ],
        "eligibility": ["Bachelor's degree in computer science"],
        "application_links": ["https://example.gov.in/recruitment/apply"],
    },
)


def test_extracts_labeled_recruitment_details():
    result = extract_recruitment_fields(DOCUMENT)
    assert result["organization"] == "Ministry of Example"
    assert result["notification_number"] == "EX-2026-01"
    assert result["fields"]["application_links"] == ["https://example.gov.in/recruitment/apply"]
    assert len(result["fields"]["important_dates"]) == 2


def test_missing_official_reference_is_always_insufficient():
    report = create_verification_report(DOCUMENT, [], page_count=1, ocr_used=False)
    assert report["verdict"] == "Insufficient Evidence"
    assert report["evidence"] == []


def test_matching_curated_reference_supports_each_extracted_field():
    report = create_verification_report(DOCUMENT, [REFERENCE], page_count=1, ocr_used=False)
    assert report["verdict"] == "Supported by Official Evidence"
    assert report["evidence"]
    assert all(item["status"] == "supported" and item["citation"] for item in report["evidence"])


def test_difference_from_matched_reference_is_a_cited_discrepancy():
    altered_document = DOCUMENT.replace("31 January 2026", "28 February 2026")
    report = create_verification_report(altered_document, [REFERENCE], page_count=1, ocr_used=False)
    assert report["verdict"] == "Discrepancy Detected"
    discrepancy = next(item for item in report["evidence"] if item["status"] == "discrepancy")
    assert discrepancy["field"] == "important_dates"
    assert discrepancy["citation"]["reference_id"] == REFERENCE.id


def test_catalog_rejects_non_https_source(tmp_path):
    reference = REFERENCE.model_dump(mode="json")
    reference["source_url"] = "http://example.gov.in/notice"
    catalog_path = tmp_path / "references.json"
    catalog_path.write_text(json.dumps([reference]), encoding="utf-8")
    with pytest.raises(CatalogError, match="HTTPS"):
        load_catalog(catalog_path)


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    test_engine = create_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False))
    catalog_path = tmp_path / "references.json"
    catalog_path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(get_settings(), "reference_catalog_path", catalog_path)
    with TestClient(main.app) as client:
        yield client
    test_engine.dispose()


def make_pdf(contents: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), contents)
    data = document.tobytes()
    document.close()
    return data


def test_upload_without_catalog_reference_returns_insufficient_and_saves_report(api_client):
    response = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("notice.pdf", make_pdf(DOCUMENT), "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == "Insufficient Evidence"
    assert api_client.get("/api/reports").json()[0]["filename"] == "notice.pdf"
    assert api_client.get(f"/api/reports/{response.json()['id']}").json()["evidence"] == []


def test_upload_rejects_non_pdf_and_oversized_payload(api_client, monkeypatch):
    invalid_file = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("notice.pdf", io.BytesIO(b"not a pdf"), "application/pdf")},
    )
    assert invalid_file.status_code == 415

    malformed_file = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("malformed.pdf", b"%PDF-1.4\nnot a valid PDF structure", "application/pdf")},
    )
    assert malformed_file.status_code == 422

    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    oversized_file = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("notice.pdf", b"%PDF-" + b"x" * (1024 * 1024), "application/pdf")},
    )
    assert oversized_file.status_code == 413
