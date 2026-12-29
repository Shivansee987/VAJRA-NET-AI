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
    parse_feed_with_stats,
)

CURATOR_KEY = "news-test-curator-key-with-at-least-32-characters"


@pytest.fixture
def news_client(tmp_path, monkeypatch):
    from app import security

    security._rate_windows.clear()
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
    monkeypatch.setattr(verification, "embedding_status", lambda: {"status": "loaded"})
    monkeypatch.setattr(verification, "embed_texts", lambda texts: [[0.0] * 384 for _ in texts])
    with TestClient(main.app) as client:
        yield client
    security._rate_windows.clear()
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
        status_code = 301
        headers = {"location": "https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"}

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
    with pytest.raises(FeedFetchError, match=r"301.*www\.pib\.gov\.in"):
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

    monkeypatch.setattr(news_routes, "fetch_configured_feed_entries", fail_fetch)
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


def test_bom_rss_and_headline_only_pib_style_items_report_skip_counts():
    source = FeedSource(
        id="pib-en",
        name="Press Information Bureau",
        url="https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3",
        source_type="official_statement",
    )
    bom_feed = (
        b'\xef\xbb\xbf<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        b"<item><title>Headline only release</title>"
        b"<link>https://pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119</link></item>"
        b"<item><title>Release with summary</title>"
        b"<link>https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356120&amp;reg=3&amp;lang=1</link>"
        b"<description>Official short excerpt text.</description></item>"
        b"</channel></rss>"
    )
    articles, stats = parse_feed_with_stats(bom_feed, source)
    assert len(articles) == 1
    assert articles[0]["title"] == "Release with summary"
    assert stats["total_entries"] == 2
    assert stats["skipped_missing_excerpt"] == 1
    assert stats["skipped_invalid_url"] == 0


def test_feed_ingest_route_warns_when_items_lack_excerpts(news_client, monkeypatch):
    from app import news_routes

    source = FeedSource(
        id="pib-en",
        name="Press Information Bureau",
        url="https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3",
        source_type="official_statement",
    )
    monkeypatch.setattr(news_routes, "configured_feed_sources", lambda: [source])
    monkeypatch.setattr(
        news_routes,
        "fetch_configured_feed_entries",
        lambda _source: (
            [],
            [
                {
                    "feed_id": "pib-en",
                    "source_name": "Press Information Bureau",
                    "source_type": "official_statement",
                    "source_url": "https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1",
                    "title": "Headline only release",
                    "discovery_hash": "a" * 64,
                    "publication_timestamp": None,
                }
            ],
            {"total_entries": 1, "discovery_candidates": 1, "skipped_missing_excerpt": 1, "skipped_invalid_url": 0},
        ),
    )
    response = news_client.post(
        "/api/news/feeds/pib-en/ingest", headers=_curator_headers()
    )
    assert response.status_code == 200
    body = response.json()
    assert body["retrieved_items"] == 0
    assert body["inserted"] == 0
    assert body["discovery_inserted"] == 1
    assert body["discovery_duplicates"] == 0
    assert body["skipped_missing_excerpt"] == 1
    assert "never fetched automatically" in body["warning"]
    assert "never used as evidence" in body["warning"]


def test_unsupported_claim_with_stopword_overlap_only_returns_insufficient_evidence(news_client):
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
    report = news_client.post(
        "/api/news/verify",
        json={"text": "The moon is on a orbit around the sun."},
    ).json()
    assert report["verdict"] == "Insufficient Evidence"
    assert report["claims"][0]["evidence"] == []


def test_sentence_selection_and_relevance_gate_for_multi_sentence_article(news_client):
    article = news_client.post(
        "/api/news/articles",
        headers=_curator_headers(),
        json=_article_payload(
            source_name="Press Information Bureau",
            source_url="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1",
            title="VICE ADMIRAL RAHUL VILAS GOKHALE ASSUMES CHARGE AS CONTROLLER PERSONNEL SERVICES",
            content=(
                "Vice Admiral Rahul Vilas Gokhale, YSM, NM, assumed charge as the Controller "
                "Personnel Services (CPS) on 28 Dec 2026. "
                "He is an alumnus of the National Defence Academy, Khadakwasla. "
                "Prior to this assignment, he served as Chief of Staff, Western Naval Command."
            ),
        ),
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
            "review_notes": "Verified official source metadata and public access.",
        },
    )
    assert approved.status_code == 200

    # Relevant factual claim retrieves the exact matching sentence (not the whole article)
    factual = news_client.post(
        "/api/news/verify",
        json={"text": "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 Dec 2026."},
    ).json()
    assert factual["verdict"] == "Human Review Required"
    citation = factual["claims"][0]["evidence"][0]["citation"]
    assert citation["snippet"].startswith("Vice Admiral Rahul Vilas Gokhale")
    assert "National Defence Academy" not in citation["snippet"]
    assert citation["content_sha256"] == article["content_hash"]

    # Loosely overlapping unrelated claim (matching only one token like "National") must abstain
    unrelated = news_client.post(
        "/api/news/verify",
        json={"text": "The National Highway Authority expanded toll plazas across Gujarat."},
    ).json()
    assert unrelated["verdict"] == "Insufficient Evidence"
    assert unrelated["claims"][0]["evidence"] == []


def test_multi_claim_verification_batches_nli_and_reuses_cached_embeddings(news_client, monkeypatch):
    from app.services import embeddings

    article = news_client.post(
        "/api/news/articles",
        headers=_curator_headers(),
        json=_article_payload(
            source_name="Press Information Bureau",
            source_url="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1",
            title="VICE ADMIRAL RAHUL VILAS GOKHALE ASSUMES CHARGE AS CONTROLLER PERSONNEL SERVICES",
            content=(
                "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 Dec 2026. "
                "He is an alumnus of the National Defence Academy, Khadakwasla."
            ),
        ),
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
            "review_notes": "Verified official source metadata and public access.",
        },
    )
    assert approved.status_code == 200

    nli_calls = []
    def spy_nli(pairs):
        nli_calls.append(len(pairs))
        return [
            {"label": "supported", "confidence": 0.9, "model": "test fixture", "method": "test fixture"}
            for _ in pairs
        ]

    monkeypatch.setattr(verification, "classify_pairs", spy_nli)
    report = news_client.post(
        "/api/news/verify",
        json={
            "text": (
                "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services. "
                "He is an alumnus of the National Defence Academy, Khadakwasla. "
                "India signed a submarine pact with Argentina at the Arctic summit."
            )
        },
    )
    assert report.status_code == 200
    body = report.json()
    assert isinstance(body["processing_ms"], (int, float))
    assert body["processing_ms"] >= 0
    # One batched NLI call across all 3 claims instead of 2 per claim (6 calls)
    assert len(nli_calls) == 1
    assert nli_calls[0] == 2
    assert body["claims"][2]["verdict"] == "insufficient"

    # Cached approved-document embedding skips recomputing identical hash keys
    embeddings.reset_embedding_model_for_tests()
    embed_calls = []
    monkeypatch.setattr(embeddings, "_load_sentence_model", lambda: None)
    orig_embed = embeddings.embed_texts
    def spy_embed(texts):
        embed_calls.append(len(texts))
        return orig_embed(texts)
    monkeypatch.setattr(embeddings, "embed_texts", spy_embed)
    first = embeddings.embed_cached_documents([("hash-1", "official defence statement")])
    second = embeddings.embed_cached_documents([("hash-1", "official defence statement")])
    assert first == second
    assert embed_calls == [1]
    embeddings.reset_embedding_model_for_tests()


def test_nli_deduplicates_identical_pairs_inside_batch(monkeypatch):
    from app.services import nli

    class FakeTensor:
        def __init__(self, data):
            self._data = data
        def cpu(self):
            return self
        def tolist(self):
            return self._data

    class FakeTorch:
        @staticmethod
        def inference_mode():
            class _Ctx:
                def __enter__(self): return None
                def __exit__(self, *_a): return False
            return _Ctx()
        @staticmethod
        def softmax(logits, dim=-1):
            return FakeTensor(logits)

    seen_batch_sizes = []
    class FakeOutput:
        def __init__(self, n):
            self.logits = [[0.05, 0.9, 0.05] for _ in range(n)]

    class FakeTokenizer:
        def __call__(self, premises, hypotheses, **_kwargs):
            seen_batch_sizes.append(len(premises))
            return {"count": len(premises)}

    class FakeModel:
        def __call__(self, count):
            return FakeOutput(count)

    monkeypatch.setattr(nli, "_load_nli_model", lambda: True)
    monkeypatch.setattr(nli, "_nli_tokenizer", FakeTokenizer())
    monkeypatch.setattr(nli, "_nli_model", FakeModel())
    monkeypatch.setattr(nli, "_nli_labels", {0: "contradiction", 1: "entailment", 2: "neutral"})
    monkeypatch.setitem(__import__("sys").modules, "torch", FakeTorch)
    nli._nli_result_cache.clear()

    results = nli.classify_pairs([
        ("Premise A", "Claim 1"),
        ("Premise A", "Claim 1"),
        ("Premise B", "Claim 2"),
    ])
    assert len(results) == 3
    assert seen_batch_sizes == [2]
    assert all(item["label"] == "supported" for item in results)

    # Repeating identical evidence/claim pairs hits the hashed cache with 0 new model calls
    cached_results = nli.classify_pairs([
        ("Premise A", "Claim 1"),
        ("Premise B", "Claim 2"),
    ])
    assert len(cached_results) == 2
    assert seen_batch_sizes == [2]
    assert all(item["label"] == "supported" for item in cached_results)
    nli._nli_result_cache.clear()


def test_claim_segmentation_preserves_wrapped_and_abbreviated_factual_sentences(news_client):
    from app.services.text_segmentation import split_sentences

    # Exact wrapped-line regression observed in saved report
    wrapped = (
        "Vice Admiral Rahul Vilas Gokhale assumed charge\n"
        "as Controller Personnel Services on 28 December 2026."
    )
    assert split_sentences(wrapped) == [
        "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 December 2026."
    ]

    # Wrapped before date (common when copying from PIB/PDFs)
    pib_wrap = (
        "Vice Admiral Rahul Vilas Gokhale, YSM, NM, assumed charge as the "
        "Controller Personnel Services (CPS) on\n28 Dec 2026."
    )
    assert len(split_sentences(pib_wrap)) == 1

    # Ranks, honorifics, initials, months, and currency/notice abbreviations
    assert split_sentences(
        "Lt. Gen. Upendra Dwivedi met Dr. Samir V. Kamat on 28 Dec. 2026."
    ) == ["Lt. Gen. Upendra Dwivedi met Dr. Samir V. Kamat on 28 Dec. 2026."]

    assert split_sentences(
        "Advt. No. 12/2026 was released by MoD. Applications close on 15 Jan. 2027."
    ) == [
        "Advt. No. 12/2026 was released by MoD.",
        "Applications close on 15 Jan. 2027.",
    ]

    assert split_sentences(
        "Ministry signed a Rs. 440 crore contract with BEL. It covers two Shakti systems."
    ) == [
        "Ministry signed a Rs. 440 crore contract with BEL.",
        "It covers two Shakti systems.",
    ]

    # Separate sentences across single newline, blank line, and bullet lists
    assert split_sentences(
        "First claim about INS Kolkata.\nSecond claim about INS Vikrant."
    ) == [
        "First claim about INS Kolkata.",
        "Second claim about INS Vikrant.",
    ]
    assert split_sentences(
        "First claim without period\n\nSecond claim without period"
    ) == [
        "First claim without period",
        "Second claim without period",
    ]
    assert split_sentences(
        "- Bullet claim one\n  wrapped line one.\n- Bullet claim two."
    ) == [
        "Bullet claim one wrapped line one.",
        "Bullet claim two.",
    ]

    # End-to-end API regression: wrapped factual statement stays a single claim with citation
    article = news_client.post(
        "/api/news/articles",
        headers=_curator_headers(),
        json=_article_payload(
            source_name="Press Information Bureau",
            source_url="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1",
            title="VICE ADMIRAL RAHUL VILAS GOKHALE ASSUMES CHARGE AS CONTROLLER PERSONNEL SERVICES",
            content=(
                "Vice Admiral Rahul Vilas Gokhale, YSM, NM, assumed charge as the Controller "
                "Personnel Services (CPS) on 28 Dec 2026."
            ),
        ),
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
            "review_notes": "Verified official source metadata and public access.",
        },
    )
    assert approved.status_code == 200

    response = news_client.post("/api/news/verify", json={"text": wrapped})
    assert response.status_code == 200
    body = response.json()
    assert len(body["claims"]) == 1
    assert body["claims"][0]["claim"] == (
        "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 December 2026."
    )
    assert body["verdict"] == "Human Review Required"
    assert body["claims"][0]["evidence"][0]["citation"]["content_sha256"] == article["content_hash"]


def test_completed_reviews_endpoint_auth_refresh_and_verdict_preservation(news_client):
    # Unauthorized access rejected
    assert news_client.get("/api/news/reviews/completed").status_code == 401
    assert (
        news_client.get(
            "/api/news/reviews/completed",
            headers={"Authorization": "Bearer wrong-key"},
        ).status_code
        == 401
    )

    article = news_client.post(
        "/api/news/articles",
        headers=_curator_headers(),
        json=_article_payload(
            source_name="Press Information Bureau",
            source_url="https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2356119&reg=3&lang=1",
            title="Official naval appointment notice",
            content="Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 Dec 2026.",
        ),
    ).json()
    assert (
        news_client.post(
            f"/api/news/articles/{article['id']}/decision",
            headers=_curator_headers(),
            json={
                "decision": "approve",
                "source_type": "official_statement",
                "correction_status": "none_known",
                "source_reviewed": True,
                "public_access_confirmed": True,
                "review_notes": "Verified official PIB source URL and content hash.",
            },
        ).status_code
        == 200
    )

    report = news_client.post(
        "/api/news/verify",
        json={"text": "Vice Admiral Rahul Vilas Gokhale assumed charge as Controller Personnel Services on 28 Dec 2026."},
    ).json()
    original_report_verdict = report["verdict"]
    original_claim_verdict = report["claims"][0]["verdict"]
    assert original_report_verdict == "Human Review Required"
    assert original_claim_verdict == "human_review_required"

    # Request human review and check report review-status endpoint (simulates /news refresh)
    req = news_client.post(
        f"/api/news/reports/{report['id']}/review-request",
        json={"claim_index": 0},
    )
    assert req.status_code == 201
    review_id = req.json()["id"]

    pending_status = news_client.get(f"/api/news/reports/{report['id']}/reviews")
    assert pending_status.status_code == 200
    assert pending_status.json()[0]["review_status"] == "pending"
    assert pending_status.json()[0]["reviewer_decision"] is None
    assert news_client.get("/api/news/reviews/completed", headers=_curator_headers()).json() == []

    # Record a human decision that differs from the AI verdict
    decision = news_client.post(
        f"/api/news/reviews/{review_id}/decision",
        headers=_curator_headers(),
        json={
            "decision": "supported",
            "review_notes": "Confirmed independently against the official PIB publication.",
        },
    )
    assert decision.status_code == 200
    assert decision.json()["review_status"] == "completed"

    # Refresh simulation: pending queue is empty, completed endpoint persists full record + audit
    assert news_client.get("/api/news/review-queue", headers=_curator_headers()).json() == []
    completed = news_client.get("/api/news/reviews/completed", headers=_curator_headers())
    assert completed.status_code == 200
    items = completed.json()
    assert len(items) == 1
    entry = items[0]
    assert entry["id"] == review_id
    assert entry["review_status"] == "completed"
    assert entry["reviewer_decision"] == "supported"
    assert entry["reviewer_notes"] == "Confirmed independently against the official PIB publication."
    assert entry["reviewed_by"] == "curator"
    assert entry["reviewed_at"] is not None
    assert entry["original_report_verdict"] == original_report_verdict
    assert entry["automated_assessment"]["verdict"] == original_claim_verdict
    assert entry["automated_assessment"]["evidence"][0]["citation"]["content_sha256"] == article["content_hash"]
    assert [event["action"] for event in entry["audit_history"]] == [
        "news.claim_review.requested",
        "news.claim_review.completed",
    ]

    # /news refresh status endpoint reflects completed human decision without leaking curator notes
    after_status = news_client.get(f"/api/news/reports/{report['id']}/reviews").json()
    assert after_status[0]["review_status"] == "completed"
    assert after_status[0]["reviewer_decision"] == "supported"
    assert "reviewer_notes" not in after_status[0]

    # Original AI report remains completely untouched
    stored_report = news_client.get(f"/api/news/reports/{report['id']}").json()
    assert stored_report["verdict"] == original_report_verdict
    assert stored_report["claims"][0]["verdict"] == original_claim_verdict


def test_relative_database_url_resolves_to_project_root_regardless_of_cwd(monkeypatch):
    from pathlib import Path
    from app.config import PROJECT_ROOT, resolve_database_url

    expected_path = (PROJECT_ROOT / "backend" / "var" / "vajra_net.db").resolve().as_posix()
    expected_url = f"sqlite:///{expected_path}"

    # Simulate launching from backend/ subdirectory
    monkeypatch.chdir(PROJECT_ROOT / "backend")
    assert resolve_database_url("sqlite:///./backend/var/vajra_net.db") == expected_url
    assert resolve_database_url("sqlite:///backend/var/vajra_net.db") == expected_url

    # Simulate launching from repository root
    monkeypatch.chdir(PROJECT_ROOT)
    assert resolve_database_url("sqlite:///./backend/var/vajra_net.db") == expected_url

    # In-memory and absolute URLs stay untouched
    assert resolve_database_url("sqlite:///:memory:") == "sqlite:///:memory:"
    absolute_url = f"sqlite:///{(Path(expected_path)).as_posix()}"
    assert resolve_database_url(absolute_url) == absolute_url


def test_headline_only_discovery_workflow_dedup_enrichment_auth_and_approved_only(news_client, monkeypatch):
    from app import news_routes
    from app.services.news_feeds import parse_feed_entries

    source = FeedSource(
        id="pib-en",
        name="Press Information Bureau (English Press Releases)",
        url="https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3",
        source_type="official_statement",
    )
    rss_xml = (
        b'\xef\xbb\xbf<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        b"<item><title>Indigenous radar trial completed by DRDO</title>"
        b"<link>https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=9990001&amp;reg=3&amp;lang=1</link></item>"
        b"<item><title>Duplicate URL entry in same feed</title>"
        b"<link>https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=9990001&amp;reg=3&amp;lang=1</link></item>"
        b"<item><title>Release with unsafe link</title>"
        b"<link>http://127.0.0.1/internal</link></item>"
        b"<item><title>Release with publication date only</title>"
        b"<link>https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=9990002&amp;reg=3&amp;lang=1</link>"
        b"<pubDate>Tue, 29 Dec 2026 10:00:00 GMT</pubDate></item>"
        b"</channel></rss>"
    )
    articles, discoveries, stats = parse_feed_entries(rss_xml, source)
    assert articles == []
    assert len(discoveries) == 2
    assert stats["skipped_invalid_url"] == 1
    assert discoveries[0]["publication_timestamp"] is None
    assert discoveries[1]["publication_timestamp"] == datetime(2026, 12, 29, 10, tzinfo=timezone.utc)
    assert all("content" not in item for item in discoveries)

    # Authorization required for discovery queue and mutations
    assert news_client.get("/api/news/discovery-queue").status_code == 401
    assert (
        news_client.post(
            "/api/news/discovery/nonexistent/enrich",
            json={"content": "Permitted excerpt."},
        ).status_code
        == 401
    )
    assert (
        news_client.post(
            "/api/news/discovery/nonexistent/dismiss",
            json={"review_notes": "Not relevant."},
        ).status_code
        == 401
    )

    monkeypatch.setattr(news_routes, "configured_feed_sources", lambda: [source])
    monkeypatch.setattr(
        news_routes,
        "fetch_configured_feed_entries",
        lambda _source: (articles, discoveries, stats),
    )

    # First ingest stores 2 pending discovery candidates, 0 articles
    first_ingest = news_client.post("/api/news/feeds/pib-en/ingest", headers=_curator_headers())
    assert first_ingest.status_code == 200
    assert first_ingest.json()["discovery_inserted"] == 2
    assert first_ingest.json()["discovery_duplicates"] == 0
    assert first_ingest.json()["inserted"] == 0

    # Re-ingest deduplicates both discovery candidates in a single batched SELECT
    from sqlalchemy import event

    dedup_queries = 0

    def _count_dedup(*_args, **_kwargs):
        nonlocal dedup_queries
        dedup_queries += 1

    event.listen(database.engine, "before_cursor_execute", _count_dedup)
    try:
        second_ingest = news_client.post("/api/news/feeds/pib-en/ingest", headers=_curator_headers())
    finally:
        event.remove(database.engine, "before_cursor_execute", _count_dedup)
    assert second_ingest.status_code == 200
    assert second_ingest.json()["discovery_inserted"] == 0
    assert second_ingest.json()["discovery_duplicates"] == 2
    assert dedup_queries <= 2

    queue = news_client.get("/api/news/discovery-queue", headers=_curator_headers()).json()
    assert len(queue) == 2
    assert all(item["review_status"] == "pending" for item in queue)
    radar_candidate = next(item for item in queue if "9990001" in item["source_url"])
    other_candidate = next(item for item in queue if "9990002" in item["source_url"])

    # Headline-only discovery candidates must NEVER appear in public approved articles or verification
    assert news_client.get("/api/news/articles").json() == []
    before_enrich = news_client.post(
        "/api/news/verify",
        json={"text": "Indigenous radar trial completed by DRDO."},
    ).json()
    assert before_enrich["verdict"] == "Insufficient Evidence"
    assert before_enrich["claims"][0]["evidence"] == []

    # Enrich one discovery candidate with a permitted excerpt -> creates PENDING evidence article
    enrich_resp = news_client.post(
        f"/api/news/discovery/{radar_candidate['id']}/enrich",
        headers=_curator_headers(),
        json={
            "content": "DRDO successfully completed the indigenous radar trial at Chandipur.",
            "publication_timestamp": "2026-12-29T08:00:00Z",
            "review_notes": "Manually reviewed original PIB URL and added permitted short excerpt.",
        },
    )
    assert enrich_resp.status_code == 201
    enriched = enrich_resp.json()
    article = enriched["article"]
    assert enriched["candidate"]["review_status"] == "enriched"
    assert enriched["candidate"]["evidence_article_id"] == article["id"]
    assert article["review_status"] == "pending"
    assert article["correction_status"] == "unknown"
    assert article["ingestion_method"] == "rss_discovery"
    assert article["source_url"] == radar_candidate["source_url"]
    assert article["publication_timestamp"].startswith("2026-12-29")

    # Duplicate enrichment of already-enriched candidate is rejected (409)
    dup_enrich = news_client.post(
        f"/api/news/discovery/{radar_candidate['id']}/enrich",
        headers=_curator_headers(),
        json={"content": "Another excerpt for the same candidate."},
    )
    assert dup_enrich.status_code == 409

    # Pending enriched article is STILL excluded from claim verification (approved-only retrieval)
    assert news_client.get("/api/news/articles").json() == []
    while_pending = news_client.post(
        "/api/news/verify",
        json={"text": "DRDO successfully completed the indigenous radar trial at Chandipur."},
    ).json()
    assert while_pending["verdict"] == "Insufficient Evidence"
    assert while_pending["claims"][0]["evidence"] == []

    # Approval requires valid curator token and attestations
    assert (
        news_client.post(
            f"/api/news/articles/{article['id']}/decision",
            json={
                "decision": "approve",
                "source_type": "official_statement",
                "correction_status": "none_known",
                "source_reviewed": True,
                "public_access_confirmed": True,
                "review_notes": "Unauthorized attempt should fail.",
            },
        ).status_code
        == 401
    )
    assert (
        news_client.post(
            f"/api/news/articles/{article['id']}/decision",
            headers=_curator_headers(),
            json={
                "decision": "approve",
                "source_type": "official_statement",
                "correction_status": "none_known",
                "source_reviewed": False,
                "public_access_confirmed": True,
                "review_notes": "Missing attestation should fail.",
            },
        ).status_code
        == 422
    )

    # After human curator approval with correction_status=none_known, article becomes retrievable
    approved = news_client.post(
        f"/api/news/articles/{article['id']}/decision",
        headers=_curator_headers(),
        json={
            "decision": "approve",
            "source_type": "official_statement",
            "correction_status": "none_known",
            "source_reviewed": True,
            "public_access_confirmed": True,
            "review_notes": "Independently verified PIB source URL, date, and correction status.",
        },
    )
    assert approved.status_code == 200
    after_approval = news_client.post(
        "/api/news/verify",
        json={"text": "DRDO successfully completed the indigenous radar trial at Chandipur."},
    ).json()
    assert after_approval["verdict"] == "Human Review Required"
    citation = after_approval["claims"][0]["evidence"][0]["citation"]
    assert citation["source_url"] == radar_candidate["source_url"]
    assert citation["content_sha256"] == article["content_hash"]
    assert citation["correction_status"] == "none_known"

    # Dismissing the remaining candidate removes it from the pending discovery queue
    dismissed = news_client.post(
        f"/api/news/discovery/{other_candidate['id']}/dismiss",
        headers=_curator_headers(),
        json={"review_notes": "Outside defence verification scope."},
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["review_status"] == "dismissed"
    assert news_client.get("/api/news/discovery-queue", headers=_curator_headers()).json() == []

    # Verify audit trail captured discovery lifecycle events
    with database.SessionLocal() as db:
        actions = {event.action for event in db.query(AuditEvent).all()}
    assert {
        "news.discovery.ingested",
        "news.discovery.enriched",
        "news.discovery.dismissed",
        "news.article.ingested",
        "news.article.approved",
    } <= actions

