import json
import io

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.config import get_settings
from app.models import AuditEvent
from app.services.nli import _classify_scores, nli_status
from app.services.evaluation import evaluate_records
from app.services.model_paths import cached_model_revision, resolve_model_path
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

CURATOR_KEY = "local-test-curator-key-with-32-bytes"
REFERENCE_PDF_TEXT = DOCUMENT + """Age limit: 18 to 25 years
Educational qualification: Bachelor's degree in computer science
"""
REFERENCE_METADATA = {
    "authority": "Synthetic test authority",
    "organization": "Ministry of Example",
    "recruitment_title": "Junior Example Officer",
    "notification_number": "EX-2026-01",
    "publication_date": "2025-12-01",
    "application_start_date": "01 January 2026",
    "application_deadline": "31 January 2026",
    "eligibility_requirements": "Bachelor's degree in computer science",
    "age_requirements": "18 to 25 years",
    "educational_qualifications": "Bachelor's degree in computer science",
    "application_links": ["https://example.gov.in/recruitment/apply"],
    "source_url": "https://example.gov.in/notices/ex-2026-01",
}


def test_extracts_labeled_recruitment_details():
    result = extract_recruitment_fields(DOCUMENT)
    assert result["organization"] == "Ministry of Example"
    assert result["notification_number"] == "EX-2026-01"
    assert result["fields"]["application_links"] == ["https://example.gov.in/recruitment/apply"]
    assert len(result["fields"]["important_dates"]) == 2


def test_extraction_normalizes_dates_and_reads_multiline_fields():
    text = """Organization: Synthetic Defence Academy
Recruitment title: Junior Systems Analyst
Eligibility criteria:
Applicants must hold a bachelor's degree in computer science.
Applicants must also meet the stated age criteria.
Age limit: 18 to 25 years
Publication date: February 1, 2026
Application opening date: 15/02/2026
Last date to apply: 15-Mar-2026
Apply online:
https://synthetic.example/apply
"""
    result = extract_recruitment_fields(text)
    assert result["notification_number"] is None
    assert result["fields"]["eligibility"] == [
        "Applicants must hold a bachelor's degree in computer science. Applicants must also meet the stated age criteria."
    ]
    assert result["fields"]["publication_date"] == ["2026-02-01"]
    assert result["fields"]["important_dates"] == [
        "application_start: 2026-02-15",
        "application_deadline: 2026-03-15",
    ]
    assert result["fields"]["application_links"] == ["https://synthetic.example/apply"]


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


def test_nli_label_mapping_distinguishes_entailment_contradiction_and_neutral():
    labels = {0: "contradiction", 1: "neutral", 2: "entailment"}
    assert _classify_scores([0.05, 0.05, 0.90], labels, 0.55)["label"] == "supported"
    assert _classify_scores([0.90, 0.05, 0.05], labels, 0.55)["label"] == "contradicted"
    assert _classify_scores([0.05, 0.90, 0.05], labels, 0.55)["label"] == "insufficient"
    assert _classify_scores([0.30, 0.30, 0.40], labels, 0.55)["label"] == "insufficient"


def test_model_resolver_uses_pinned_cache_directory(tmp_path, monkeypatch):
    model_id = "example/model"
    revision = "a" * 40
    model_dir = tmp_path / f"example--model-{revision[:12]}"
    model_dir.mkdir()
    (model_dir / "vajra-model.json").write_text(
        json.dumps({"model_id": model_id, "revision": revision}),
        encoding="utf-8",
    )
    monkeypatch.setattr(get_settings(), "model_cache_dir", tmp_path)
    assert resolve_model_path(model_id) == str(model_dir)
    assert cached_model_revision(model_id) == revision


def test_evaluation_metrics_use_only_supplied_synthetic_labels():
    result = evaluate_records([
        {
            "expected_fields": {"organization": ["alpha", "beta"]},
            "predicted_fields": {"organization": ["alpha"]},
            "expected_nli_label": "supported",
            "predicted_nli_label": "supported",
            "expected_verdict": "Supported by Official Evidence",
            "predicted_verdict": "Supported by Official Evidence",
            "relevant_reference_ids": ["ref-a", "ref-b"],
            "retrieved_reference_ids": ["ref-a", "ref-x"],
            "latency_ms": 40,
        },
        {
            "expected_nli_label": "contradicted",
            "predicted_nli_label": "contradicted",
            "expected_verdict": "Discrepancy Detected",
            "predicted_verdict": "Supported by Official Evidence",
            "relevant_reference_ids": ["ref-c"],
            "retrieved_reference_ids": ["ref-x", "ref-c"],
            "latency_ms": 80,
        },
    ])
    assert result["dataset_rows"] == 2
    assert result["extraction"]["per_field"]["organization"]["recall"] == 0.5
    assert result["nli"]["accuracy"] == 1.0
    assert result["nli"]["macro_f1"] < 1.0
    assert result["nli"]["confusion_matrix"]["contradicted"]["contradicted"] == 1
    assert result["end_to_end"]["correct_verdict_rate"] == 0.5
    assert result["end_to_end"]["false_positive_rate"] == 1.0
    assert result["retrieval"]["recall_at_k"]["1"] == 0.25
    assert result["retrieval"]["mean_reciprocal_rank"] == 0.75
    assert result["response_time_ms"]["mean"] == 60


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
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False))
    monkeypatch.setattr(get_settings(), "curator_api_key", CURATOR_KEY)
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


def ingest_reference(
    client, *, contents: str = REFERENCE_PDF_TEXT, reference_id: str | None = None
):
    endpoint = (
        f"/api/references/{reference_id}/versions"
        if reference_id else
        "/api/references/ingest"
    )
    return client.post(
        endpoint,
        headers={"Authorization": f"Bearer {CURATOR_KEY}"},
        data={"metadata": json.dumps(REFERENCE_METADATA)},
        files={"file": ("reference.pdf", make_pdf(contents), "application/pdf")},
    )


def approve_reference(client, version_id: str):
    return client.post(
        f"/api/references/versions/{version_id}/approve",
        headers={"Authorization": f"Bearer {CURATOR_KEY}"},
        json={
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Synthetic fixture reviewed for automated tests.",
        },
    )


def test_upload_without_catalog_reference_returns_insufficient_and_saves_report(api_client):
    response = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("notice.pdf", make_pdf(DOCUMENT), "application/pdf")},
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == "Insufficient Evidence"
    assert api_client.get("/api/reports").json()[0]["filename"] == "notice.pdf"
    saved_report = api_client.get(f"/api/reports/{response.json()['id']}").json()
    assert saved_report["evidence"]
    assert all(item["status"] == "insufficient" for item in saved_report["evidence"])
    assert all(item["citation"] is None for item in saved_report["evidence"])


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


def test_approved_reference_supports_matching_notice_with_exact_citations(api_client):
    ingested = ingest_reference(api_client)
    assert ingested.status_code == 201
    reference = ingested.json()
    assert reference["review_status"] == "pending"

    approved = approve_reference(api_client, reference["id"])
    assert approved.status_code == 200
    assert approved.json()["review_status"] == "approved"
    assert approved.json()["indexed_chunks"] > 0

    response = api_client.post(
        "/api/verify/recruitment",
        files={"file": ("notice.pdf", make_pdf(DOCUMENT), "application/pdf")},
    )
    report = response.json()
    assert response.status_code == 200
    assert report["verdict"] == "Supported by Official Evidence"
    assert report["metadata"]["nli_model_status"] == nli_status()["status"]
    assert all(
        item["citation"]["source_url"] == REFERENCE_METADATA["source_url"]
        and item["citation"]["document_sha256"] == reference["document_sha256"]
        for item in report["evidence"]
    )


def test_reference_ingestion_and_approval_are_audited(api_client):
    ingested = ingest_reference(api_client)
    assert ingested.status_code == 201
    version_id = ingested.json()["id"]
    approved = approve_reference(api_client, version_id)
    assert approved.status_code == 200

    with database.SessionLocal() as db:
        events = db.query(AuditEvent).order_by(AuditEvent.action).all()
    assert [event.action for event in events] == ["reference.approved", "reference.ingested"]
    assert events[0].details["document_sha256"] == ingested.json()["document_sha256"]
    assert events[1].target_id == version_id


def test_news_verification_cites_approved_sources_only(api_client):
    pending = ingest_reference(api_client).json()
    claim = "The application deadline is 31 January 2026."

    before_approval = api_client.post("/api/news/verify", json={"text": claim})
    assert before_approval.status_code == 200
    assert before_approval.json()["verdict"] == "Insufficient Evidence"
    assert before_approval.json()["claims"][0]["evidence"] == []

    assert approve_reference(api_client, pending["id"]).status_code == 200
    after_approval = api_client.post("/api/news/verify", json={"text": claim})
    assert after_approval.status_code == 200
    evidence = after_approval.json()["claims"][0]["evidence"]
    assert evidence
    assert evidence[0]["citation"]["source_url"] == REFERENCE_METADATA["source_url"]
    assert evidence[0]["citation"]["document_sha256"] == pending["document_sha256"]


def test_deadline_and_eligibility_conflicts_are_discrepancies(api_client):
    reference = ingest_reference(api_client).json()
    assert approve_reference(api_client, reference["id"]).status_code == 200

    for changed, expected_field in (
        (DOCUMENT.replace("31 January 2026", "28 February 2026"), "important_dates"),
        (DOCUMENT.replace("Bachelor's degree in computer science", "Secondary school certificate"), "eligibility"),
    ):
        response = api_client.post(
            "/api/verify/recruitment",
            files={"file": ("notice.pdf", make_pdf(changed), "application/pdf")},
        )
        report = response.json()
        assert report["verdict"] == "Discrepancy Detected"
        assert any(
            item["field"] == expected_field
            and item["status"] == "discrepancy"
            and item["citation"]["reference_id"] == reference["reference_id"]
            for item in report["evidence"]
        )


def test_duplicate_reference_is_rejected_and_pending_reference_is_not_searchable(api_client):
    first = ingest_reference(api_client)
    assert first.status_code == 201
    duplicate = ingest_reference(api_client)
    assert duplicate.status_code == 409

    search = api_client.post(
        "/api/references/search",
        json={"query": "application deadline for Junior Example Officer"},
    )
    assert search.status_code == 200
    assert search.json()["results"] == []


def test_reference_approval_requires_curator_authorization(api_client):
    pending = ingest_reference(api_client).json()
    response = api_client.post(
        f"/api/references/versions/{pending['id']}/approve",
        json={
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Attempt approval without a curator token.",
        },
    )
    assert response.status_code == 401
    assert api_client.get(
        "/api/references/review-queue",
        headers={"Authorization": f"Bearer {CURATOR_KEY}"},
    ).json()[0]["review_status"] == "pending"


def test_approved_semantic_retrieval_returns_only_cited_source_chunks(api_client):
    pending = ingest_reference(api_client).json()
    before_approval = api_client.post(
        "/api/references/search",
        json={"query": "application deadline for Junior Example Officer"},
    ).json()
    assert before_approval["results"] == []

    assert approve_reference(api_client, pending["id"]).status_code == 200
    result = api_client.post(
        "/api/references/search",
        json={"query": "application deadline for Junior Example Officer"},
    ).json()
    assert result["results"]
    assert result["results"][0]["reference_id"] == pending["reference_id"]
    assert result["results"][0]["source_url"] == REFERENCE_METADATA["source_url"]


def test_reference_versions_are_reviewed_and_supersede_only_after_new_approval(api_client):
    first = ingest_reference(api_client).json()
    assert approve_reference(api_client, first["id"]).status_code == 200
    history_url = f"/api/references/{first['reference_id']}/versions"
    initial_history = api_client.get(
        history_url, headers={"Authorization": f"Bearer {CURATOR_KEY}"}
    ).json()
    assert initial_history[0]["review_status"] == "approved"

    updated = ingest_reference(
        api_client,
        contents=REFERENCE_PDF_TEXT + "\nRevision: 2",
        reference_id=first["reference_id"],
    ).json()
    assert updated["version"] == 2
    after_ingest = api_client.get(
        history_url, headers={"Authorization": f"Bearer {CURATOR_KEY}"}
    ).json()
    assert [item["review_status"] for item in after_ingest] == ["pending", "approved"]

    assert approve_reference(api_client, updated["id"]).status_code == 200
    final_history = api_client.get(
        history_url, headers={"Authorization": f"Bearer {CURATOR_KEY}"}
    ).json()
    assert [item["review_status"] for item in final_history] == ["approved", "superseded"]


def test_approved_source_document_viewer_serves_only_approved_pdf(api_client):
    pending = ingest_reference(api_client).json()
    blocked = api_client.get(f"/api/references/versions/{pending['id']}/document")
    assert blocked.status_code == 404
    reviewer_blocked = api_client.get(
        f"/api/references/versions/{pending['id']}/review-document"
    )
    assert reviewer_blocked.status_code == 401
    reviewer_access = api_client.get(
        f"/api/references/versions/{pending['id']}/review-document",
        headers={"Authorization": f"Bearer {CURATOR_KEY}"},
    )
    assert reviewer_access.status_code == 200
    assert reviewer_access.content.startswith(b"%PDF-")

    assert approve_reference(api_client, pending["id"]).status_code == 200
    no_longer_pending = api_client.get(
        f"/api/references/versions/{pending['id']}/review-document",
        headers={"Authorization": f"Bearer {CURATOR_KEY}"},
    )
    assert no_longer_pending.status_code == 404
    response = api_client.get(f"/api/references/versions/{pending['id']}/document")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
