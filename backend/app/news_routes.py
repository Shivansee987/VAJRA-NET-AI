import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditEvent, NewsClaimReview, NewsEvidenceArticle, NewsVerificationReport
from app.schemas import (
    NewsArticleDecision,
    NewsArticleReReview,
    NewsArticleSubmission,
    NewsClaimReviewDecision,
    NewsClaimReviewRequest,
)
from app.security import Curator
from app.services.audit import record_audit_event
from app.services.news_feeds import (
    FeedConfigurationError,
    FeedFetchError,
    configured_feed_sources,
    fetch_configured_feed,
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
        articles = fetch_configured_feed(source)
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
    return {
        "source_id": source.id,
        "source_name": source.name,
        "retrieved_items": len(articles),
        **result,
    }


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


@router.get("/news/review-queue")
def news_claim_review_queue(_: str = Curator, db: Session = Depends(get_db)):
    reviews = db.scalars(
        select(NewsClaimReview)
        .where(NewsClaimReview.review_status == "pending")
        .order_by(NewsClaimReview.created_at)
    ).all()
    result = []
    for review in reviews:
        report = db.get(NewsVerificationReport, review.news_report_id)
        claim_assessment = report.report.get("claims", [])[review.claim_index] if report else {}
        result.append({
            "id": review.id,
            "news_report_id": review.news_report_id,
            "claim_index": review.claim_index,
            "claim_text": review.claim_text,
            "submitted_text": report.submitted_text if report else None,
            "automated_assessment": claim_assessment,
            "review_status": review.review_status,
            "created_at": review.created_at,
        })
    return result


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
