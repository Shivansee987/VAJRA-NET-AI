import re
from datetime import datetime, timezone
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    NewsClaimReview,
    NewsDiscoveryCandidate,
    NewsEvidenceArticle,
    NewsVerificationReport,
    ReferenceVersion,
    VerificationReport,
    WebsiteRiskReport,
)
from app.schemas import NewsVerificationRequest, URLRiskRequest
from app.services.audit import record_audit_event
from app.services.ner import extract_named_entities, ner_status
from app.services.nli import nli_status
from app.services.report_pdf import create_pdf_report
from app.services.text_segmentation import split_sentences
from app.services.url_risk import analyze_url, url_classifier_status
from app.services.verification import verify_claims_batch


router = APIRouter()


def _pdf_response(contents: bytes, filename: str) -> Response:
    return Response(
        contents,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def _news_claims(text: str) -> list[str]:
    claims = split_sentences(text)
    if not claims:
        raise HTTPException(status_code=422, detail="No claim text could be extracted.")
    if len(claims) > 10:
        raise HTTPException(status_code=422, detail="Submit no more than 10 separate sentences per analysis.")
    return claims


@router.post("/website-risk/analyze")
def analyze_website_risk(request: URLRiskRequest, db: Session = Depends(get_db)):
    report = analyze_url(request.url)
    record = WebsiteRiskReport(
        url_display=report["url_display"][:512],
        domain=report["domain"],
        risk_category=report["risk_category"],
        risk_score=report["risk_score"],
        report=report,
    )
    db.add(record)
    db.flush()
    record_audit_event(
        db,
        "report.website_risk.created",
        target_id=record.id,
        details={"risk_category": record.risk_category, "rule_score": record.risk_score},
    )
    db.commit()
    db.refresh(record)
    return {"id": record.id, "created_at": record.created_at, **report}


@router.get("/website-risk/reports")
def list_website_risk_reports(limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db)):
    records = db.scalars(
        select(WebsiteRiskReport).order_by(WebsiteRiskReport.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": item.id,
            "created_at": item.created_at,
            "url_display": item.url_display,
            "domain": item.domain,
            "risk_category": item.risk_category,
            "risk_score": item.risk_score,
        }
        for item in records
    ]


@router.get("/website-risk/reports/{report_id}")
def get_website_risk_report(report_id: str, db: Session = Depends(get_db)):
    record = db.get(WebsiteRiskReport, report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Website risk report was not found.")
    return {"id": record.id, "created_at": record.created_at, **record.report}


@router.get("/website-risk/reports/{report_id}/pdf")
def download_website_risk_pdf(report_id: str, db: Session = Depends(get_db)):
    record = db.get(WebsiteRiskReport, report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Website risk report was not found.")
    report = record.report
    lines = [
        f"Analyzed: {record.created_at.isoformat()}",
        f"URL (sensitive path/query portions redacted): {record.url_display}",
        f"Risk category: {record.risk_category}",
        f"Rule score: {record.risk_score if record.risk_score is not None else 'unavailable'}",
        f"Classifier status: {report.get('classifier', {}).get('status', 'unavailable')}",
        f"Classifier prediction: {report.get('classifier', {}).get('prediction') or 'not available'}",
        f"Raw uncalibrated model score: {report.get('classifier', {}).get('score')}",
    ]
    lines.extend(
        f"{item['label']}: {item['detail']} (rule points: {item['risk_points']})"
        for item in report.get("indicators", [])
    )
    lines.extend(report.get("recommendations", []))
    lines.append(report.get("disclaimer", ""))
    return _pdf_response(
        create_pdf_report("Website URL risk assessment", [("Assessment", lines)]),
        f"vajra-website-risk-{record.id}.pdf",
    )


@router.post("/news/verify")
def verify_news_claim(request: NewsVerificationRequest, db: Session = Depends(get_db)):
    started = perf_counter()
    claims = _news_claims(request.text)
    assessments = verify_claims_batch(
        db, claims, top_k=request.top_k, include_news_articles=True
    )
    verdicts = [result["verdict"] for result in assessments]
    if verdicts and all(verdict == "supported" for verdict in verdicts):
        verdict = "Supported by Evidence"
        explanation = "Every extracted sentence received corroborated supporting assessments from approved sources."
    elif "human_review_required" in verdicts:
        verdict = "Human Review Required"
        explanation = "Some evidence needs a human to compare source provenance, corroboration, or publication dates."
    elif "contradicted" in verdicts and "supported" not in verdicts:
        verdict = "Contradicted by Evidence"
        explanation = "At least one sentence conflicts with corroborated approved evidence and none received a conflicting support assessment."
    else:
        verdict = "Insufficient Evidence"
        explanation = "Evidence was missing, inconclusive, or mixed. This outcome does not establish that the submitted claim is false."

    report = {
        "submitted_text": request.text,
        "claims": assessments,
        "named_entities": extract_named_entities(request.text),
        "entity_model_status": ner_status(),
        "nli_model_status": nli_status(),
        "explanation": explanation,
        "evidence_policy": (
            "Only curator-approved official statements and independent reporting with no known correction "
            "are eligible. Opinion and unverified claims are excluded. Similarity is a ranking signal, not proof; "
            "multiple independent source domains and human review are required where noted."
        ),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "processing_ms": round((perf_counter() - started) * 1000.0, 2),
        "disclaimer": "This informational result is limited to the approved sources available at analysis time and is not an official determination.",
    }
    record = NewsVerificationReport(
        submitted_text=request.text,
        verdict=verdict,
        report=report,
    )
    db.add(record)
    db.flush()
    record_audit_event(
        db,
        "report.news_verification.created",
        target_id=record.id,
        details={"verdict": verdict, "claim_count": len(assessments)},
    )
    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "created_at": record.created_at,
        "verdict": verdict,
        **report,
    }


@router.get("/news/reports")
def list_news_reports(limit: int = Query(default=50, ge=1, le=100), db: Session = Depends(get_db)):
    records = db.scalars(
        select(NewsVerificationReport)
        .order_by(NewsVerificationReport.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": item.id,
            "created_at": item.created_at,
            "verdict": item.verdict,
            "preview": item.submitted_text[:180],
        }
        for item in records
    ]


@router.get("/news/reports/{report_id}")
def get_news_report(report_id: str, db: Session = Depends(get_db)):
    record = db.get(NewsVerificationReport, report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="News verification report was not found.")
    return {"id": record.id, "created_at": record.created_at, "verdict": record.verdict, **record.report}


@router.get("/news/reports/{report_id}/pdf")
def download_news_pdf(report_id: str, db: Session = Depends(get_db)):
    record = db.get(NewsVerificationReport, report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="News verification report was not found.")
    lines = [
        f"Analyzed: {record.created_at.isoformat()}",
        f"Outcome: {record.verdict}",
        f"Submitted text: {record.submitted_text}",
        record.report.get("explanation", ""),
        record.report.get("evidence_policy", ""),
        record.report.get("disclaimer", ""),
    ]
    for index, claim in enumerate(record.report.get("claims", []), start=1):
        lines.append(f"Claim {index}: {claim.get('claim', '')}")
        lines.append(f"Claim assessment: {claim.get('verdict', 'insufficient')}")
        for item in claim.get("evidence", []):
            citation = item.get("citation") or {}
            lines.append(
                f"Evidence: {citation.get('authority', 'Approved source')} | "
                f"{citation.get('source_url', '')} | page {citation.get('page_number', 'unknown')}"
            )
            lines.append(
                f"Source class: {citation.get('source_type', 'unknown')} | "
                f"published: {citation.get('published_at') or 'unknown'} | "
                f"retrieved/reviewed: {citation.get('retrieved_at') or 'unknown'} | "
                f"correction status: {citation.get('correction_status', 'not applicable')}"
            )
            lines.append(f"Content SHA-256: {citation.get('content_sha256') or citation.get('document_sha256', 'not available')}")
            lines.append(f"Excerpt: {citation.get('snippet', '')}")
    return _pdf_response(
        create_pdf_report("Defence news claim assessment", [("Evidence report", lines)]),
        f"vajra-news-report-{record.id}.pdf",
    )


def _count(db: Session, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def _group_counts(db: Session, model, column) -> dict[str, int]:
    return {
        str(key): int(count)
        for key, count in db.execute(
            select(column, func.count()).select_from(model).group_by(column)
        ).all()
        if key is not None
    }


@router.get("/analytics/summary")
def analytics_summary(db: Session = Depends(get_db)):
    recruitment = _group_counts(db, VerificationReport, VerificationReport.verdict)
    website = _group_counts(db, WebsiteRiskReport, WebsiteRiskReport.risk_category)
    news = _group_counts(db, NewsVerificationReport, NewsVerificationReport.verdict)
    approved_source_rows = db.scalars(
        select(ReferenceVersion).where(ReferenceVersion.review_status == "approved")
    ).all()
    approved_sources = {}
    for item in approved_source_rows:
        approved_sources[item.authority] = approved_sources.get(item.authority, 0) + 1
    article_source_types = {
        str(key): int(count)
        for key, count in db.execute(
            select(NewsEvidenceArticle.source_type, func.count())
            .where(NewsEvidenceArticle.review_status == "approved")
            .group_by(NewsEvidenceArticle.source_type)
        ).all()
    }
    return {
        "total_submissions": (
            _count(db, VerificationReport)
            + _count(db, WebsiteRiskReport)
            + _count(db, NewsVerificationReport)
        ),
        "recruitment": {"total": _count(db, VerificationReport), "by_verdict": recruitment},
        "website_risk": {"total": _count(db, WebsiteRiskReport), "by_category": website},
        "news_verification": {"total": _count(db, NewsVerificationReport), "by_verdict": news},
        "news_sources": {
            "total": _count(db, NewsEvidenceArticle),
            "approved": int(db.scalar(
                select(func.count()).select_from(NewsEvidenceArticle)
                .where(NewsEvidenceArticle.review_status == "approved")
            ) or 0),
            "pending_review": int(db.scalar(
                select(func.count()).select_from(NewsEvidenceArticle)
                .where(NewsEvidenceArticle.review_status == "pending")
            ) or 0),
            "by_source_type": article_source_types,
            "pending_claim_reviews": int(db.scalar(
                select(func.count()).select_from(NewsClaimReview)
                .where(NewsClaimReview.review_status == "pending")
            ) or 0),
            "pending_discovery_candidates": int(db.scalar(
                select(func.count()).select_from(NewsDiscoveryCandidate)
                .where(NewsDiscoveryCandidate.review_status == "pending")
            ) or 0),
        },
        "approved_evidence_sources": {
            "total": sum(approved_sources.values()),
            "by_authority": approved_sources,
        },
        "models": {"url_classifier": url_classifier_status(), "nli": nli_status(), "ner": ner_status()},
        "generated_from_database": True,
    }


def _search_pattern(value: str) -> str:
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/analytics/history")
def analytics_history(
    kind: str = Query(default="all", pattern="^(all|recruitment|website|news)$"),
    status: str | None = Query(default=None, max_length=64),
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results = []
    pattern = _search_pattern(search) if search else None
    if kind in {"all", "recruitment"}:
        query = select(VerificationReport)
        if status:
            query = query.where(VerificationReport.verdict == status)
        if pattern:
            query = query.where(
                VerificationReport.filename.ilike(pattern, escape="\\")
                | VerificationReport.recruitment_title.ilike(pattern, escape="\\")
                | VerificationReport.organization.ilike(pattern, escape="\\")
                | VerificationReport.notification_number.ilike(pattern, escape="\\")
            )
        for item in db.scalars(query.order_by(VerificationReport.created_at.desc()).limit(limit)).all():
            results.append({
                "id": item.id, "kind": "recruitment", "created_at": item.created_at,
                "title": item.recruitment_title or item.filename,
                "detail": item.organization or item.notification_number or "Recruitment document",
                "status": item.verdict, "pdf_url": f"/api/reports/{item.id}/pdf",
            })
    if kind in {"all", "website"}:
        query = select(WebsiteRiskReport)
        if status:
            query = query.where(WebsiteRiskReport.risk_category == status)
        if pattern:
            query = query.where(
                WebsiteRiskReport.domain.ilike(pattern, escape="\\")
                | WebsiteRiskReport.url_display.ilike(pattern, escape="\\")
            )
        for item in db.scalars(query.order_by(WebsiteRiskReport.created_at.desc()).limit(limit)).all():
            results.append({
                "id": item.id, "kind": "website", "created_at": item.created_at,
                "title": item.domain or item.url_display, "detail": "Website URL risk analysis",
                "status": item.risk_category, "pdf_url": f"/api/website-risk/reports/{item.id}/pdf",
            })
    if kind in {"all", "news"}:
        query = select(NewsVerificationReport)
        if status:
            query = query.where(NewsVerificationReport.verdict == status)
        if pattern:
            query = query.where(NewsVerificationReport.submitted_text.ilike(pattern, escape="\\"))
        for item in db.scalars(query.order_by(NewsVerificationReport.created_at.desc()).limit(limit)).all():
            results.append({
                "id": item.id, "kind": "news", "created_at": item.created_at,
                "title": item.submitted_text[:120], "detail": "Defence news claim analysis",
                "status": item.verdict, "pdf_url": f"/api/news/reports/{item.id}/pdf",
            })

    def timestamp(item: dict) -> float:
        created_at = item["created_at"]
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return created_at.timestamp()

    results.sort(key=timestamp, reverse=True)
    return results[:limit]


def _pdf_lines_from_recruitment(report: dict) -> list[str]:
    lines = [
        f"Outcome: {report.get('verdict', 'Insufficient Evidence')}",
        f"Explanation: {report.get('explanation', '')}",
        f"Disclaimer: {report.get('disclaimer', '')}",
    ]
    extracted = report.get("extracted", {})
    lines.extend([
        f"Organization: {extracted.get('organization') or 'Not extracted'}",
        f"Recruitment title: {extracted.get('recruitment_title') or 'Not extracted'}",
        f"Notification number: {extracted.get('notification_number') or 'Not extracted'}",
    ])
    for item in report.get("evidence", []):
        lines.append(
            f"{item.get('label', item.get('field'))}: {item.get('status')} | "
            f"submitted {', '.join(item.get('submitted_values', []))} | "
            f"reference {', '.join(item.get('reference_values', []))}"
        )
        citation = item.get("citation")
        if citation:
            lines.append(
                f"Source: {citation.get('authority')} | {citation.get('source_url')} | "
                f"page {citation.get('page_number', 'unknown')} | "
                f"SHA-256 {citation.get('document_sha256', '')}"
            )
            lines.append(f"Cited passage: {citation.get('snippet', '')}")
    return lines


@router.get("/reports/{report_id}/pdf")
def download_recruitment_pdf(report_id: str, db: Session = Depends(get_db)):
    record = db.get(VerificationReport, report_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Verification report was not found.")
    contents = create_pdf_report(
        "Recruitment evidence verification",
        [("Verification report", _pdf_lines_from_recruitment(record.report))],
    )
    return _pdf_response(contents, f"vajra-recruitment-report-{record.id}.pdf")
