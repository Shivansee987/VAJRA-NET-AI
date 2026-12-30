import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.config import get_settings
from app.models import AuditEvent
from app import security
from app.security import rate_limit_exceeded


@pytest.fixture
def analysis_client(tmp_path, monkeypatch):
    test_engine = create_engine(f"sqlite:///{(tmp_path / 'analysis.db').as_posix()}")
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(
        database,
        "SessionLocal",
        sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False),
    )
    monkeypatch.setattr(
        get_settings(),
        "url_risk_model_path",
        tmp_path / "model-not-trained.json",
    )
    with TestClient(main.app) as client:
        yield client
    test_engine.dispose()


def test_website_analysis_persists_redacted_url_and_pdf(analysis_client):
    result = analysis_client.post(
        "/api/website-risk/analyze",
        json={"url": "http://user:secret@192.0.2.1/login?token=private"},
    )
    assert result.status_code == 200
    report = result.json()
    assert report["risk_category"] == "High Risk"
    assert "secret" not in result.text
    assert "private" not in result.text
    assert report["classifier"]["score"] is None

    history = analysis_client.get("/api/website-risk/reports").json()
    assert history[0]["id"] == report["id"]
    assert "secret" not in json.dumps(history)
    pdf = analysis_client.get(f"/api/website-risk/reports/{report['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")


def test_invalid_url_has_consistent_not_run_classifier_shape(analysis_client):
    result = analysis_client.post("/api/website-risk/analyze", json={"url": "javascript:alert(1)"})
    assert result.status_code == 200
    report = result.json()
    assert report["risk_category"] == "Insufficient Information"
    assert report["classifier"]["status"] == "not_run"
    assert report["classifier"]["prediction"] is None
    assert report["classifier"]["score"] is None


def test_news_verification_without_approved_evidence_stays_insufficient(analysis_client):
    result = analysis_client.post(
        "/api/news/verify",
        json={"text": "Synthetic fixture claim: a fictional recruitment application opens tomorrow."},
    )
    assert result.status_code == 200
    report = result.json()
    assert report["verdict"] == "Insufficient Evidence"
    assert report["claims"][0]["verdict"] == "insufficient"
    assert report["claims"][0]["evidence"] == []
    assert "does not establish that the submitted claim is false" in report["explanation"]
    pdf = analysis_client.get(f"/api/news/reports/{report['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")


def test_analytics_counts_only_persisted_analysis_records(analysis_client):
    analysis_client.post("/api/website-risk/analyze", json={"url": "https://example.org/apply"})
    analysis_client.post(
        "/api/news/verify",
        json={"text": "Synthetic fixture claim with no matching source."},
    )
    summary = analysis_client.get("/api/analytics/summary").json()
    assert summary["generated_from_database"] is True
    assert summary["total_submissions"] == 2
    assert summary["website_risk"]["total"] == 1
    assert summary["news_verification"]["total"] == 1
    assert summary["recruitment"]["total"] == 0
    history = analysis_client.get("/api/analytics/history?kind=website").json()
    assert len(history) == 1
    assert history[0]["kind"] == "website"
    with database.SessionLocal() as db:
        audit_actions = {item.action for item in db.query(AuditEvent).all()}
    assert audit_actions == {"report.website_risk.created", "report.news_verification.created"}


def test_rate_limiter_rejects_excess_requests_and_expires_old_window():
    assert rate_limit_exceeded("synthetic-test-client", now=100.0, limit=2, window=60) is None
    assert rate_limit_exceeded("synthetic-test-client", now=101.0, limit=2, window=60) is None
    assert rate_limit_exceeded("synthetic-test-client", now=102.0, limit=2, window=60) == 58
    assert rate_limit_exceeded("synthetic-test-client", now=161.0, limit=2, window=60) is None


def test_api_rate_limit_returns_429_and_retry_after(analysis_client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_requests", 1)
    monkeypatch.setattr(get_settings(), "rate_limit_window_seconds", 60)
    with security._rate_lock:
        security._rate_windows.clear()

    first = analysis_client.post("/api/website-risk/analyze", json={"url": "https://example.org"})
    second = analysis_client.post("/api/website-risk/analyze", json={"url": "https://example.org"})
    assert first.status_code == 200
    assert second.status_code == 429
    assert int(second.headers["Retry-After"]) > 0


def test_security_headers_and_analytics_query_efficiency(analysis_client):
    from sqlalchemy import event

    query_count = 0

    def _count_queries(*_args, **_kwargs):
        nonlocal query_count
        query_count += 1

    event.listen(database.engine, "before_cursor_execute", _count_queries)
    try:
        response = analysis_client.get("/api/analytics/summary")
    finally:
        event.remove(database.engine, "before_cursor_execute", _count_queries)

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
    assert response.headers["X-Request-ID"]
    assert query_count <= 8


def test_readiness_metrics_secret_redaction_and_redis_fallback(analysis_client, monkeypatch):
    from app.observability import redact_secrets

    ready = analysis_client.get("/api/ready", headers={"X-Request-ID": "req-test-123"})
    assert ready.status_code == 200
    assert ready.headers["X-Request-ID"] == "req-test-123"
    assert ready.json()["status"] == "ready"

    metrics_resp = analysis_client.get("/api/metrics")
    assert metrics_resp.status_code == 200
    assert metrics_resp.json()["requests_total"] >= 2

    redacted = redact_secrets("Auth failed for Bearer supersecret-token-value CURATOR_API_KEY=abc123")
    assert "supersecret-token-value" not in redacted
    assert "abc123" not in redacted
    assert "[REDACTED]" in redacted

    # Mock Redis rate limiter path + fallback on Redis error
    class FakePipe:
        def __init__(self, store):
            self.store = store
            self.key = None
        def incr(self, key):
            self.key = key
            self.store[key] = self.store.get(key, 0) + 1
        def ttl(self, key):
            pass
        def execute(self):
            return [self.store[self.key], 59]

    class FakeRedis:
        def __init__(self):
            self.store = {}
        def pipeline(self):
            return FakePipe(self.store)
        def expire(self, *_a):
            pass

    fake_redis = FakeRedis()
    monkeypatch.setattr(security, "_get_redis_client", lambda: fake_redis)
    assert rate_limit_exceeded("redis-client", now=100.0, limit=1, window=60) is None
    assert rate_limit_exceeded("redis-client", now=101.0, limit=1, window=60) == 59

    # Failing Redis client safely falls back to process-local limiter
    class BrokenRedis:
        def pipeline(self):
            raise ConnectionError("redis down")

    monkeypatch.setattr(security, "_get_redis_client", lambda: BrokenRedis())
    assert rate_limit_exceeded("fallback-client", now=200.0, limit=1, window=60) is None
    assert rate_limit_exceeded("fallback-client", now=201.0, limit=1, window=60) == 59
