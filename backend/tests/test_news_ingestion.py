from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from pydantic import HttpUrl
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import analysis_routes, database, main
from app.config import get_settings
from app.models import AuditEvent
from app.services import news_evidence, verification
from app.services.news_feeds import (
    FeedConfigurationError,
    FeedFetchError,
    FeedSource,
    _validate_feed_url,
    parse_feed,
)

CURATOR_KEY = "news-test-curator-key-with-at-least-32-characters"


@pytest.fixture
def news_client(tmp_path, monkeypatch):
    test_engine = create_engine(f"sqlite:///{(tmp_path / 'news.db').as_posix()}")
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(
        database,
        "SessionLocal",
        sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False),
    )
    settings = get_settings()
    monkeypatch.setattr(settings, "curator_api_key", CURATOR_KEY)
    monkeypatch.setattr(settings, "news_feed_sources_json", "[]")
    monkeypatch.setattr(
        verification,
        "classify_pairs",
        lambda pairs: [
            {"label": "supported", "confidence": 0.9, "model": "test fixture", "method": "test fixture"}
            for _ in pairs
        ],
    )
    monkeypatch.setattr(analysis_routes, "extract_named_entities", lambda _text: [])
    monkeypatch.setattr(news_evidence, "embedding_status", lambda: {"status": "loaded"})
    monkeypatch.setattr(news_evidence, "embed_texts", lambda texts: [[0.0] * 384 for _ in texts])
    with TestClient(main.app) as client:
        yield client
    test_engine.dispose()


def _article_payload(**changes):
    payload = {
        "source_name": "Public Defence Desk",
        "source_url": "https://example.org/news/item-1",
        "publication_timestamp": "2026-04-04T10:00:00Z",
        "title": "Public statement on a defence programme",
        "source_type": "official_statement",
        "content": "The public statement describes a programme update.",
    }
    return {**payload, **changes}


def _curator_headers():
    return {"Authorization": f"Bearer {CURATOR_KEY}"}


def test_rss_parser_extracts_provenance_and_rejects_xml_entities():
    source = FeedSource(
        id="pib-test",
        name="Public Information Bureau test",
        url="https://pib.gov.in/rss.xml",
        source_type="official_statement",
    )
    feed = b"""<?xml version="1.0"?><rss version="2.0"><channel>
      <item><title>Public announcement</title><link>https://pib.gov.in/release/1</link>
      <description><![CDATA[<p>Short public excerpt.</p>]]></description>
      <pubDate>Sat, 04 Apr 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>"""
    items = parse_feed(feed, source)
    assert len(items) == 1
    assert items[0]["source_name"] == source.name
    assert items[0]["source_type"] == "official_statement"
    assert items[0]["ingestion_method"] == "rss"
    assert items[0]["content"] == "Short public excerpt."
    assert items[0]["publication_timestamp"] == datetime(2026, 4, 4, 10, tzinfo=timezone.utc)
    assert len(items[0]["content_hash"]) == 64

    with pytest.raises(FeedFetchError):
        parse_feed(b"<!DOCTYPE rss [<!ENTITY x 'expanded'>]><rss/>", source)


def test_feed_allowlist_rejects_private_or_unapproved_hosts(monkeypatch):
    with pytest.raises(FeedConfigurationError):
        _validate_feed_url(HttpUrl("https://127.0.0.1/feed.xml"), {"127.0.0.1"})
    with pytest.raises(FeedConfigurationError):
        _validate_feed_url(HttpUrl("https://news.example.org/feed.xml"), {"other.example.org"})


def test_feed_fetch_blocks_redirects_and_ambient_proxies(monkeypatch):
    from app.services import news_feeds

    settings = get_settings()
    monkeypatch.setattr(settings, "news_feed_allowed_hosts", "example.org")
    monkeypatch.setattr(
        news_feeds.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [(None, None, None, None, ("93.184.216.34", 443))],
    )

    class RedirectResponse:
        is_redirect = True

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class FakeClient:
        options = {}

        def __init__(self, **options):
            self.options = options
            FakeClient.options = options

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def stream(self, _method, _url):
            return RedirectResponse()

    monkeypatch.setattr(news_feeds.httpx, "Client", FakeClient)
    source = FeedSource(
        id="public-test",
        name="Public test source",
        url="https://example.org/feed.xml",
        source_type="official_statement",
    )
    with pytest.raises(FeedFetchError, match="redirects are blocked"):
        news_feeds.fetch_configured_feed(source)
    assert FakeClient.options["follow_redirects"] is False
    assert FakeClient.options["trust_env"] is False


def test_manual_news_ingestion_stays_pending_and_requires_curator(news_client):
    unauthorized = news_client.post("/api/news/articles", json=_article_payload())
    assert unauthorized.status_code == 401

    response = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    )
    assert response.status_code == 201
    article = response.json()
    assert article["review_status"] == "pending"
    assert article["correction_status"] == "unknown"
    assert article["ingestion_method"] == "manual"
    assert news_client.get("/api/news/articles").json() == []
    assert news_client.get("/api/news/articles/review-queue", headers=_curator_headers()).json()[0]["id"] == article["id"]

    duplicate = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    )
    assert duplicate.status_code == 409


def test_news_article_approval_is_attested_and_claim_review_is_audited(news_client):
    created = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    ).json()
    denied = news_client.post(
        f"/api/news/articles/{created['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "official_statement",
            "correction_status": "none_known",
            "source_reviewed": False,
            "public_access_confirmed": True,
            "review_notes": "Review was attempted.",
        },
    )
    assert denied.status_code == 422
    assert news_client.get("/api/news/articles").json() == []

    approved = news_client.post(
        f"/api/news/articles/{created['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "official_statement",
            "correction_status": "none_known",
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Reviewed source ownership and public accessibility.",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["review_status"] == "approved"
    assert len(news_client.get("/api/news/articles").json()) == 1
    source_history = news_client.get(
        f"/api/news/articles/{created['id']}/history", headers=_curator_headers()
    )
    assert [entry["action"] for entry in source_history.json()] == [
        "news.article.ingested",
        "news.article.approved",
    ]

    report = news_client.post(
        "/api/news/verify",
        json={"text": "A public statement describes a programme update."},
    ).json()
    assert report["verdict"] == "Human Review Required"
    evidence = report["claims"][0]["evidence"][0]
    assert evidence["citation"]["source_type"] == "official_statement"
    assert evidence["citation"]["published_at"].startswith("2026-04-04")
    assert evidence["citation"]["content_sha256"] == created["content_hash"]

    second_source = news_client.post(
        "/api/news/articles",
        headers=_curator_headers(),
        json=_article_payload(
            source_name="Independent Public Desk",
            source_url="https://independent.example.net/coverage/item-2",
            title="Independent coverage of the programme update",
            source_type="independent_reporting",
        ),
    ).json()
    second_approved = news_client.post(
        f"/api/news/articles/{second_source['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "independent_reporting",
            "correction_status": "none_known",
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Reviewed source ownership and public accessibility.",
        },
    )
    assert second_approved.status_code == 200
    corroborated = news_client.post(
        "/api/news/verify",
        json={"text": "A public statement describes a programme update."},
    ).json()
    assert corroborated["verdict"] == "Supported by Evidence"
    request = news_client.post(
        f"/api/news/reports/{report['id']}/review-request",
        json={"claim_index": 0},
    )
    assert request.status_code == 201
    review_id = request.json()["id"]
    queue = news_client.get("/api/news/review-queue", headers=_curator_headers())
    assert queue.status_code == 200
    assert queue.json()[0]["automated_assessment"]["claim"]

    decision = news_client.post(
        f"/api/news/reviews/{review_id}/decision",
        headers=_curator_headers(),
        json={
            "decision": "needs_more_evidence",
            "review_notes": "A second independent source is needed for corroboration.",
        },
    )
    assert decision.status_code == 200
    assert decision.json()["review_status"] == "completed"
    history = news_client.get(
        f"/api/news/reviews/{review_id}/history", headers=_curator_headers()
    )
    assert [entry["action"] for entry in history.json()] == [
        "news.claim_review.requested",
        "news.claim_review.completed",
    ]

    with database.SessionLocal() as db:
        actions = {event.action for event in db.query(AuditEvent).all()}
    assert {
        "news.article.ingested",
        "news.article.approved",
        "news.claim_review.requested",
        "news.claim_review.completed",
    } <= actions


def test_configured_feed_failure_is_explicit_and_does_not_create_evidence(news_client, monkeypatch):
    from app import news_routes

    source = FeedSource(
        id="official-test",
        name="Official test source",
        url="https://example.org/feed.xml",
        source_type="official_statement",
    )
    monkeypatch.setattr(news_routes, "configured_feed_sources", lambda: [source])

    def fail_fetch(_source):
        raise FeedFetchError("The configured feed returned 403; no articles were ingested.")

    monkeypatch.setattr(news_routes, "fetch_configured_feed", fail_fetch)
    response = news_client.post(
        "/api/news/feeds/official-test/ingest", headers=_curator_headers()
    )
    assert response.status_code == 502
    assert "403" in response.json()["detail"]
    assert news_client.get("/api/news/articles").json() == []


def test_pending_or_unreviewed_news_never_enters_verification(news_client):
    article = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    ).json()
    report = news_client.post(
        "/api/news/verify",
        json={"text": "A public statement describes a programme update."},
    )
    assert report.status_code == 200
    result = report.json()
    assert result["verdict"] == "Insufficient Evidence"
    assert result["claims"][0]["evidence"] == []
    assert article["review_status"] == "pending"


@pytest.mark.parametrize("correction_status", ["unknown", "corrected", "retracted"])
def test_unresolved_or_corrected_articles_are_not_claim_evidence(news_client, correction_status):
    article = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    ).json()
    approved = news_client.post(
        f"/api/news/articles/{article['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "official_statement",
            "correction_status": correction_status,
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Reviewed source ownership and publication corrections.",
        },
    )
    assert approved.status_code == 200
    report = news_client.post(
        "/api/news/verify",
        json={"text": "A public statement describes a programme update."},
    ).json()
    assert report["verdict"] == "Insufficient Evidence"
    assert report["claims"][0]["evidence"] == []


def test_curator_can_re_review_an_approved_source_after_a_correction(news_client):
    article = news_client.post(
        "/api/news/articles", headers=_curator_headers(), json=_article_payload()
    ).json()
    approved = news_client.post(
        f"/api/news/articles/{article['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "official_statement",
            "correction_status": "none_known",
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Reviewed source ownership and public accessibility.",
        },
    )
    assert approved.status_code == 200
    correction = news_client.post(
        f"/api/news/articles/{article['id']}/re-review",
        headers=_curator_headers(),
        json={
            "source_type": "official_statement",
            "correction_status": "corrected",
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Publisher issued a correction; exclude the earlier text.",
        },
    )
    assert correction.status_code == 200
    assert correction.json()["correction_status"] == "corrected"
    report = news_client.post(
        "/api/news/verify",
        json={"text": "A public statement describes a programme update."},
    ).json()
    assert report["verdict"] == "Insufficient Evidence"
    assert report["claims"][0]["evidence"] == []
    history = news_client.get(
        f"/api/news/articles/{article['id']}/history", headers=_curator_headers()
    )
    assert [event["action"] for event in history.json()] == [
        "news.article.ingested",
        "news.article.approved",
        "news.article.re_reviewed",
    ]

