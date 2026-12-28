import io
import json
import os

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.config import get_settings
from app.services.embeddings import embed_texts, embedding_status
from app.services.model_paths import cached_model_directory
from app.services.ner import extract_named_entities, ner_status
from app.services.nli import classify_pairs, nli_status


pytestmark = pytest.mark.skipif(
    os.getenv("VAJRA_RUN_MODEL_TESTS") != "1",
    reason="Set VAJRA_RUN_MODEL_TESTS=1 to run heavyweight local checkpoint tests.",
)


def _require_cached_model(model_id: str) -> None:
    if cached_model_directory(model_id) is None:
        pytest.skip(f"Pretrained checkpoint is not cached: {model_id}")


def test_real_sentence_transformer_produces_normalized_semantic_embeddings():
    model_id = get_settings().embedding_model_name
    _require_cached_model(model_id)
    related, paraphrase, unrelated = embed_texts([
        "The application deadline is 15 March 2026.",
        "Applications close on 15 March 2026.",
        "The naval vessel has a displacement of 5,000 tonnes.",
    ])
    assert embedding_status()["status"] == "loaded"
    assert len(related) == 384
    assert sum(value * value for value in related) == pytest.approx(1.0, abs=1e-4)
    related_similarity = sum(left * right for left, right in zip(related, paraphrase, strict=True))
    unrelated_similarity = sum(left * right for left, right in zip(related, unrelated, strict=True))
    assert related_similarity > unrelated_similarity


def test_real_deberta_nli_inference_distinguishes_supported_conflicting_and_neutral():
    model_id = get_settings().nli_model_name
    _require_cached_model(model_id)
    results = classify_pairs([
        ("The deadline is 15 March 2026.", "The deadline is 15 March 2026."),
        ("The deadline is 15 March 2026.", "The deadline is 30 March 2026."),
        ("A degree is required.", "The maximum age is 25."),
    ])
    assert nli_status()["status"] == "loaded"
    assert [result["label"] for result in results] == [
        "supported",
        "contradicted",
        "insufficient",
    ]
    assert all(result["method"] == "pretrained_nli" for result in results)
    assert all(0 <= result["confidence"] <= 1 for result in results)


def test_real_ner_inference_extracts_organization_suggestion():
    model_id = get_settings().ner_model_name
    _require_cached_model(model_id)
    entities = extract_named_entities(
        "The Indian Navy announced a recruitment notice for Officer Entry."
    )
    assert ner_status()["status"] == "loaded"
    assert any(entity["entity"] == "ORG" and "Navy" in entity["text"] for entity in entities)
    assert all(entity["used_for_verdict"] is False for entity in entities)


def _pdf(contents: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), contents)
    data = document.tobytes()
    document.close()
    return data


def test_real_model_pdf_verification_returns_cited_conflict(tmp_path, monkeypatch):
    settings = get_settings()
    for model_id in (
        settings.embedding_model_name,
        settings.nli_model_name,
        settings.ner_model_name,
    ):
        _require_cached_model(model_id)

    test_engine = create_engine(f"sqlite:///{(tmp_path / 'model-inference.db').as_posix()}")
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(
        database,
        "SessionLocal",
        sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False),
    )
    monkeypatch.setattr(settings, "curator_api_key", "synthetic-model-test-curator-key-32-chars")

    reference_text = """Organization: Synthetic Defence Academy
Recruitment title: Junior Systems Analyst
Notification No: SYN-2026-01
Application start date: 15 February 2026
Application deadline: 15 March 2026
Eligibility: Bachelor's degree in computer science
"""
    submitted_text = reference_text.replace(
        "15 March 2026", "30 March 2026"
    )
    metadata = {
        "authority": "Synthetic evaluation fixture; not an issuing authority",
        "organization": "Synthetic Defence Academy",
        "recruitment_title": "Junior Systems Analyst",
        "notification_number": "SYN-2026-01",
        "publication_date": "2026-02-01",
        "application_start_date": "2026-02-15",
        "application_deadline": "2026-03-15",
        "eligibility_requirements": "Bachelor's degree in computer science",
        "age_requirements": "18 to 25 years",
        "educational_qualifications": "Bachelor's degree in computer science",
        "application_links": ["https://synthetic.example/apply"],
        "source_url": "https://synthetic.example/notice-001",
    }

    try:
        with TestClient(main.app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json() == {"status": "ok", "database": "connected"}
            ingested = client.post(
                "/api/references/ingest",
                headers={"Authorization": f"Bearer {settings.curator_api_key}"},
                data={"metadata": json.dumps(metadata)},
                files={"file": ("synthetic-reference.pdf", _pdf(reference_text), "application/pdf")},
            )
            assert ingested.status_code == 201, ingested.text
            reference = ingested.json()
            approved = client.post(
                f"/api/references/versions/{reference['id']}/approve",
                headers={"Authorization": f"Bearer {settings.curator_api_key}"},
                json={
                    "source_reviewed": True,
                    "public_access_confirmed": True,
                    "review_notes": "Synthetic fixture only; no real source is asserted.",
                },
            )
            assert approved.status_code == 200, approved.text

            response = client.post(
                "/api/verify/recruitment",
                files={"file": ("synthetic-notice.pdf", io.BytesIO(_pdf(submitted_text)), "application/pdf")},
            )
            assert response.status_code == 200, response.text
            report = response.json()
            assert report["verdict"] == "Discrepancy Detected"
            deadline = next(
                item for item in report["evidence"]
                if item["field"] == "important_dates"
                and "application_deadline: 2026-03-30" in item["submitted_values"]
            )
            assert deadline["status"] == "discrepancy"
            assert deadline["citation"]["reference_version_id"] == reference["id"]
            assert deadline["citation"]["page_number"] == 1
            assert deadline["nli_assessment"]["method"] == "pretrained_nli"
            assert report["metadata"]["retrieval_method"] == "loaded"
            assert report["metadata"]["nli_model_status"] == "loaded"
    finally:
        test_engine.dispose()
