import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditEvent,
    NewsClaimReview,
    NewsDiscoveryCandidate,
    NewsEvidenceArticle,
    NewsVerificationReport,
)
from app.schemas import (
    NewsArticleDecision,
    NewsArticleReReview,
    NewsArticleSubmission,
    NewsClaimReviewDecision,
    NewsClaimReviewRequest,
    NewsDiscoveryDismiss,
    NewsDiscoveryEnrichment,
)
from app.security import Curator
from app.services.audit import record_audit_event
from app.services.news_feeds import (
    FeedConfigurationError,
    FeedFetchError,
    configured_feed_sources,
    fetch_configured_feed_entries,
)

router = APIRouter()


def _article_summary(record: NewsEvidenceArticle) -> dict:
    return {
        "id": record.id,
        "source_name": record.source_name,
        "source_url": record.source_url,
        "publication_timestamp": record.publication_timestamp,
        "retrieval_timestamp": record.retrieval_timestamp,
        "title": record.title,
        "source_type": record.source_type,
        "ingestion_method": record.ingestion_method,
        "content_hash": record.content_hash,
        "content": record.content,
        "review_status": record.review_status,
        "correction_status": record.correction_status,
        "reviewed_by": record.reviewed_by,
        "review_notes": record.review_notes,
        "reviewed_at": record.reviewed_at,
    }


def _persist_articles(db: Session, articles: list[dict]) -> dict:
    inserted = 0
    duplicates = 0
    seen_hashes: set[str] = set()
    try:
        for article in articles:
            content_hash = article["content_hash"]
            if content_hash in seen_hashes or db.scalar(
                select(NewsEvidenceArticle.id).where(NewsEvidenceArticle.content_hash == content_hash)
            ):
                duplicates += 1
                seen_hashes.add(content_hash)
                continue
            seen_hashes.add(content_hash)
            record = NewsEvidenceArticle(
                **article,
                review_status="pending",
                correction_status="unknown",
            )
            db.add(record)
            db.flush()
            record_audit_event(
                db,
                "news.article.ingested",
                target_id=record.id,
                details={
                    "source_type": record.source_type,
                    "ingestion_method": record.ingestion_method,
                    "content_hash": record.content_hash,
                },
            )
            inserted += 1
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A matching article was ingested concurrently.") from error
    return {"inserted": inserted, "duplicates": duplicates, "pending_review": inserted}


@router.post("/news/articles", status_code=201)
def ingest_manual_news_article(
    request: NewsArticleSubmission,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    content = request.content.strip()
    publication_timestamp = request.publication_timestamp
    if publication_timestamp:
        publication_timestamp = (
            publication_timestamp.replace(tzinfo=timezone.utc)
            if publication_timestamp.tzinfo is None
            else publication_timestamp.astimezone(timezone.utc)
        )
    item = {
        "source_name": request.source_name,
        "source_url": str(request.source_url),
        "publication_timestamp": publication_timestamp,
        "retrieval_timestamp": datetime.now(timezone.utc),
        "title": request.title,
        "source_type": request.source_type,
        "ingestion_method": "manual",
        "content_hash": hashlib.sha256(f"{request.title}\n{content}".encode("utf-8")).hexdigest(),
        "content": content,
    }
    result = _persist_articles(db, [item])
    if result["duplicates"]:
        raise HTTPException(status_code=409, detail="This article content is already in the evidence catalog.")
    record = db.scalar(
        select(NewsEvidenceArticle).where(NewsEvidenceArticle.content_hash == item["content_hash"])
    )
    if record is None:
        raise HTTPException(status_code=500, detail="Ingested article was not available after commit.")
    return _article_summary(record)


def _discovery_summary(record: NewsDiscoveryCandidate) -> dict:
    return {
        "id": record.id,
        "feed_id": record.feed_id,
        "source_name": record.source_name,
        "source_type": record.source_type,
        "source_url": record.source_url,
        "title": record.title,
        "discovery_hash": record.discovery_hash,
        "publication_timestamp": record.publication_timestamp,
        "discovered_at": record.discovered_at,
        "review_status": record.review_status,
        "evidence_article_id": record.evidence_article_id,
        "reviewed_by": record.reviewed_by,
        "review_notes": record.review_notes,
        "reviewed_at": record.reviewed_at,
    }


def _persist_discovery_candidates(db: Session, candidates: list[dict]) -> dict:
    if not candidates:
        return {"discovery_inserted": 0, "discovery_duplicates": 0}
    inserted = 0
    duplicates = 0
    candidate_hashes = [candidate["discovery_hash"] for candidate in candidates]
    existing_hashes: set[str] = set(
        db.scalars(
            select(NewsDiscoveryCandidate.discovery_hash).where(
                NewsDiscoveryCandidate.discovery_hash.in_(candidate_hashes)
            )
        ).all()
    )
    now = datetime.now(timezone.utc)
    try:
        for candidate in candidates:
            discovery_hash = candidate["discovery_hash"]
            if discovery_hash in existing_hashes:
                duplicates += 1
                continue
            existing_hashes.add(discovery_hash)
            record = NewsDiscoveryCandidate(
                **candidate,
                discovered_at=now,
                review_status="pending",
            )
            db.add(record)
            db.flush()
            record_audit_event(
                db,
                "news.discovery.ingested",
                target_id=record.id,
                details={
                    "feed_id": record.feed_id,
                    "source_type": record.source_type,
                    "discovery_hash": record.discovery_hash,
                },
            )
            inserted += 1
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A matching discovery candidate was ingested concurrently.",
        ) from error
    return {"discovery_inserted": inserted, "discovery_duplicates": duplicates}


@router.post("/news/feeds/{feed_id}/ingest")
def ingest_configured_news_feed(
    feed_id: str,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    try:
        sources = configured_feed_sources()
    except FeedConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    source = next((item for item in sources if item.id == feed_id), None)
    if source is None:
        raise HTTPException(status_code=404, detail="No configured news feed matches this ID.")
    try:
        articles, discovery_candidates, stats = fetch_configured_feed_entries(source)
    except FeedConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except FeedFetchError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    result = _persist_articles(
        db,
        [
            {**item, "retrieval_timestamp": datetime.now(timezone.utc)}
            for item in articles
        ],
    )
    discovery_result = _persist_discovery_candidates(db, discovery_candidates)
    skipped_missing_excerpt = stats.get("skipped_missing_excerpt", 0)
    warning = None
    if skipped_missing_excerpt:
        warning = (
            f"Queued {discovery_result['discovery_inserted']} headline-only discovery candidate(s) "
            f"({discovery_result['discovery_duplicates']} duplicate(s)) without excerpt text. "
            "Discovery candidates are never used as evidence and linked article pages are never "
            "fetched automatically; open the original URL manually and add a permitted excerpt in "
            "the News Discovery Queue before human approval."
        )
    return {
        "source_id": source.id,
        "source_name": source.name,
        "retrieved_items": len(articles),
        "discovery_items": len(discovery_candidates),
        "skipped_missing_excerpt": skipped_missing_excerpt,
        "skipped_invalid_url": stats.get("skipped_invalid_url", 0),
        "skipped_incomplete": stats.get("skipped_incomplete", 0),
        "warning": warning,
        **result,
        **discovery_result,
    }


@router.get("/news/discovery-queue")
def news_discovery_queue(_: str = Curator, db: Session = Depends(get_db)):
    records = db.scalars(
        select(NewsDiscoveryCandidate)
        .where(NewsDiscoveryCandidate.review_status == "pending")
        .order_by(NewsDiscoveryCandidate.discovered_at.desc())
        .limit(200)
    ).all()
    return [_discovery_summary(record) for record in records]


@router.post("/news/discovery/{candidate_id}/enrich", status_code=201)
def enrich_news_discovery_candidate(
    candidate_id: str,
    payload: NewsDiscoveryEnrichment,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    candidate = db.get(NewsDiscoveryCandidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Discovery candidate was not found.")
    if candidate.review_status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Only pending discovery candidates can be enriched with evidence excerpts.",
        )

    title = (payload.title or candidate.title).strip()
    content = payload.content.strip()
    source_type = payload.source_type or candidate.source_type
    publication_timestamp = payload.publication_timestamp or candidate.publication_timestamp
    if publication_timestamp:
        publication_timestamp = (
            publication_timestamp.replace(tzinfo=timezone.utc)
            if publication_timestamp.tzinfo is None
            else publication_timestamp.astimezone(timezone.utc)
        )
    content_hash = hashlib.sha256(f"{title}\n{content}".encode("utf-8")).hexdigest()
    existing_article = db.scalar(
        select(NewsEvidenceArticle.id).where(NewsEvidenceArticle.content_hash == content_hash)
    )
    if existing_article is not None:
        raise HTTPException(
            status_code=409,
            detail="This article content is already in the evidence catalog.",
        )

    now = datetime.now(timezone.utc)
    article = NewsEvidenceArticle(
        source_name=candidate.source_name,
        source_url=candidate.source_url,
        publication_timestamp=publication_timestamp,
        retrieval_timestamp=now,
        title=title[:1000],
        source_type=source_type,
        ingestion_method="rss_discovery",
        content_hash=content_hash,
        content=content,
        review_status="pending",
        correction_status="unknown",
    )
    try:
        db.add(article)
        db.flush()
        candidate.review_status = "enriched"
        candidate.evidence_article_id = article.id
        candidate.reviewed_by = "curator"
        candidate.review_notes = payload.review_notes
        candidate.reviewed_at = now
        record_audit_event(
            db,
            "news.article.ingested",
            target_id=article.id,
            details={
                "source_type": article.source_type,
                "ingestion_method": article.ingestion_method,
                "content_hash": article.content_hash,
                "discovery_candidate_id": candidate.id,
            },
        )
        record_audit_event(
            db,
            "news.discovery.enriched",
            target_id=candidate.id,
            details={
                "evidence_article_id": article.id,
                "content_hash": article.content_hash,
                "feed_id": candidate.feed_id,
            },
        )
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This article content is already in the evidence catalog.",
        ) from error

    db.refresh(article)
    db.refresh(candidate)
    return {
        "candidate": _discovery_summary(candidate),
        "article": _article_summary(article),
    }


@router.post("/news/discovery/{candidate_id}/dismiss")
def dismiss_news_discovery_candidate(
    candidate_id: str,
    payload: NewsDiscoveryDismiss,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    candidate = db.get(NewsDiscoveryCandidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Discovery candidate was not found.")
    if candidate.review_status != "pending":
        raise HTTPException(
            status_code=409,
            detail="Only pending discovery candidates can be dismissed.",
        )
    candidate.review_status = "dismissed"
    candidate.reviewed_by = "curator"
    candidate.review_notes = payload.review_notes
    candidate.reviewed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        "news.discovery.dismissed",
        target_id=candidate.id,
        details={
            "feed_id": candidate.feed_id,
            "discovery_hash": candidate.discovery_hash,
        },
    )
    db.commit()
    db.refresh(candidate)
    return _discovery_summary(candidate)


@router.get("/news/feeds")
def list_configured_news_feeds(_: str = Curator):
    try:
        sources = configured_feed_sources()
    except FeedConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return [
        {
            "id": source.id,
            "name": source.name,
            "url": str(source.url),
            "source_type": source.source_type,
            "terms_url": str(source.terms_url) if source.terms_url else None,
        }
        for source in sources
    ]


@router.get("/news/articles/review-queue")
def news_article_review_queue(_: str = Curator, db: Session = Depends(get_db)):
    records = db.scalars(
        select(NewsEvidenceArticle)
        .where(NewsEvidenceArticle.review_status == "pending")
        .order_by(NewsEvidenceArticle.retrieval_timestamp)
    ).all()
    return [_article_summary(record) for record in records]


@router.post("/news/articles/{article_id}/decision")
def decide_news_article(
    article_id: str,
    decision: NewsArticleDecision,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    record = db.get(NewsEvidenceArticle, article_id)
    if record is None:
        raise HTTPException(status_code=404, detail="News article was not found.")
    if record.review_status != "pending":
        raise HTTPException(status_code=409, detail="Only pending articles can receive a review decision.")
    if decision.decision == "approve" and not (
        decision.source_reviewed and decision.public_access_confirmed
    ):
        raise HTTPException(
            status_code=422,
            detail="Approval requires independent source review and public-access confirmation.",
        )
    record.source_type = decision.source_type
    record.correction_status = decision.correction_status
    record.review_status = "approved" if decision.decision == "approve" else "rejected"
    record.reviewed_by = "curator"
    record.review_notes = decision.review_notes
    record.reviewed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        f"news.article.{record.review_status}",
        target_id=record.id,
        details={
            "source_type": record.source_type,
            "correction_status": record.correction_status,
            "content_hash": record.content_hash,
        },
    )
    db.commit()
    db.refresh(record)
    return _article_summary(record)


@router.get("/news/articles")
def approved_news_articles(db: Session = Depends(get_db)):
    records = db.scalars(
        select(NewsEvidenceArticle)
        .where(NewsEvidenceArticle.review_status == "approved")
        .order_by(NewsEvidenceArticle.publication_timestamp.desc())
        .limit(100)
    ).all()
    return [_article_summary(record) for record in records]


@router.get("/news/articles/{article_id}/history")
def news_article_review_history(
    article_id: str,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    if db.get(NewsEvidenceArticle, article_id) is None:
        raise HTTPException(status_code=404, detail="News article was not found.")
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.target_id == article_id)
        .order_by(AuditEvent.created_at)
    ).all()
    return [
        {"action": event.action, "details": event.details, "created_at": event.created_at}
        for event in events
    ]


@router.post("/news/articles/{article_id}/re-review")
def re_review_news_article(
    article_id: str,
    review: NewsArticleReReview,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    record = db.get(NewsEvidenceArticle, article_id)
    if record is None:
        raise HTTPException(status_code=404, detail="News article was not found.")
    if record.review_status != "approved":
        raise HTTPException(status_code=409, detail="Only approved articles can be re-reviewed.")
    if not review.source_reviewed or not review.public_access_confirmed:
        raise HTTPException(
            status_code=422,
            detail="Re-review requires source and public-access confirmation.",
        )
    record.source_type = review.source_type
    record.correction_status = review.correction_status
    record.reviewed_by = "curator"
    record.review_notes = review.review_notes
    record.reviewed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        "news.article.re_reviewed",
        target_id=record.id,
        details={
            "source_type": record.source_type,
            "correction_status": record.correction_status,
            "content_hash": record.content_hash,
        },
    )
    db.commit()
    db.refresh(record)
    return _article_summary(record)


@router.post("/news/reports/{report_id}/review-request", status_code=201)
def request_claim_review(
    report_id: str,
    request: NewsClaimReviewRequest,
    db: Session = Depends(get_db),
):
    report = db.get(NewsVerificationReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="News verification report was not found.")
    claims = report.report.get("claims", [])
    if request.claim_index >= len(claims):
        raise HTTPException(status_code=422, detail="Claim index is outside this report.")
    existing = db.scalar(
        select(NewsClaimReview).where(
            NewsClaimReview.news_report_id == report_id,
            NewsClaimReview.claim_index == request.claim_index,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This claim already has a human review request.")
    review = NewsClaimReview(
        news_report_id=report.id,
        claim_index=request.claim_index,
        claim_text=claims[request.claim_index]["claim"],
    )
    db.add(review)
    db.flush()
    record_audit_event(
        db,
        "news.claim_review.requested",
        target_id=review.id,
        details={"news_report_id": report.id, "claim_index": request.claim_index},
    )
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "news_report_id": review.news_report_id,
        "claim_index": review.claim_index,
        "review_status": review.review_status,
        "created_at": review.created_at,
    }


def _claim_review_payload(
    review: NewsClaimReview,
    report: NewsVerificationReport | None,
    audit_events: list[AuditEvent] | None = None,
) -> dict:
    claims = report.report.get("claims", []) if report else []
    claim_assessment = (
        claims[review.claim_index] if review.claim_index < len(claims) else {}
    )
    payload = {
        "id": review.id,
        "news_report_id": review.news_report_id,
        "claim_index": review.claim_index,
        "claim_text": review.claim_text,
        "submitted_text": report.submitted_text if report else None,
        "original_report_verdict": report.verdict if report else None,
        "automated_assessment": claim_assessment,
        "review_status": review.review_status,
        "reviewer_decision": review.reviewer_decision,
        "reviewer_notes": review.reviewer_notes,
        "reviewed_by": review.reviewed_by,
        "created_at": review.created_at,
        "reviewed_at": review.reviewed_at,
    }
    if audit_events is not None:
        payload["audit_history"] = [
            {
                "action": event.action,
                "details": event.details,
                "created_at": event.created_at,
            }
            for event in audit_events
        ]
    return payload


@router.get("/news/review-queue")
def news_claim_review_queue(_: str = Curator, db: Session = Depends(get_db)):
    reviews = db.scalars(
        select(NewsClaimReview)
        .where(NewsClaimReview.review_status == "pending")
        .order_by(NewsClaimReview.created_at)
    ).all()
    if not reviews:
        return []
    report_ids = {review.news_report_id for review in reviews}
    reports = {
        report.id: report
        for report in db.scalars(
            select(NewsVerificationReport).where(NewsVerificationReport.id.in_(report_ids))
        ).all()
    }
    return [
        _claim_review_payload(review, reports.get(review.news_report_id))
        for review in reviews
    ]


@router.get("/news/reviews/completed")
def completed_news_claim_reviews(_: str = Curator, db: Session = Depends(get_db)):
    reviews = db.scalars(
        select(NewsClaimReview)
        .where(NewsClaimReview.review_status == "completed")
        .order_by(NewsClaimReview.reviewed_at.desc(), NewsClaimReview.created_at.desc())
        .limit(100)
    ).all()
    if not reviews:
        return []
    report_ids = {review.news_report_id for review in reviews}
    reports = {
        report.id: report
        for report in db.scalars(
            select(NewsVerificationReport).where(NewsVerificationReport.id.in_(report_ids))
        ).all()
    }
    review_ids = [review.id for review in reviews]
    events_by_review: dict[str, list[AuditEvent]] = {review_id: [] for review_id in review_ids}
    for event in db.scalars(
        select(AuditEvent)
        .where(AuditEvent.target_id.in_(review_ids))
        .order_by(AuditEvent.created_at)
    ).all():
        if event.target_id in events_by_review:
            events_by_review[event.target_id].append(event)
    return [
        _claim_review_payload(
            review,
            reports.get(review.news_report_id),
            audit_events=events_by_review.get(review.id, []),
        )
        for review in reviews
    ]


@router.get("/news/reports/{report_id}/reviews")
def list_report_claim_reviews(report_id: str, db: Session = Depends(get_db)):
    if db.get(NewsVerificationReport, report_id) is None:
        raise HTTPException(status_code=404, detail="News verification report was not found.")
    reviews = db.scalars(
        select(NewsClaimReview)
        .where(NewsClaimReview.news_report_id == report_id)
        .order_by(NewsClaimReview.claim_index)
    ).all()
    return [
        {
            "id": review.id,
            "claim_index": review.claim_index,
            "review_status": review.review_status,
            "reviewer_decision": review.reviewer_decision,
            "created_at": review.created_at,
            "reviewed_at": review.reviewed_at,
        }
        for review in reviews
    ]


@router.post("/news/reviews/{review_id}/decision")
def decide_news_claim_review(
    review_id: str,
    decision: NewsClaimReviewDecision,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    review = db.get(NewsClaimReview, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Claim review request was not found.")
    if review.review_status != "pending":
        raise HTTPException(status_code=409, detail="This claim review has already been completed.")
    review.review_status = "completed"
    review.reviewer_decision = decision.decision
    review.reviewer_notes = decision.review_notes
    review.reviewed_by = "curator"
    review.reviewed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        "news.claim_review.completed",
        target_id=review.id,
        details={
            "news_report_id": review.news_report_id,
            "claim_index": review.claim_index,
            "decision": decision.decision,
        },
    )
    db.commit()
    db.refresh(review)
    return {
        "id": review.id,
        "review_status": review.review_status,
        "reviewer_decision": review.reviewer_decision,
        "reviewer_notes": review.reviewer_notes,
        "reviewed_by": review.reviewed_by,
        "reviewed_at": review.reviewed_at,
    }


@router.get("/news/reviews/{review_id}/history")
def news_review_history(review_id: str, _: str = Curator, db: Session = Depends(get_db)):
    if db.get(NewsClaimReview, review_id) is None:
        raise HTTPException(status_code=404, detail="Claim review request was not found.")
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.target_id == review_id)
        .order_by(AuditEvent.created_at)
    ).all()
    return [
        {"action": event.action, "details": event.details, "created_at": event.created_at}
        for event in events
    ]
