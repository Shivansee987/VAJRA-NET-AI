from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import desc, inspect, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import VerificationReport
from app.observability import metrics
from app.services.pdf_parser import PDFExtractionError, extract_pdf_text
from app.services.audit import record_audit_event
from app.services.verification import verify_recruitment_document


router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@router.get("/ready")
def readiness(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    inspector = inspect(db.get_bind())
    tables = set(inspector.get_table_names())
    required = {"news_evidence_articles", "news_claim_reviews", "news_discovery_candidates", "audit_events"}
    missing = sorted(required - tables)
    if missing:
        raise HTTPException(status_code=503, detail=f"Database schema incomplete: {', '.join(missing)}")
    return {"status": "ready", "database": "connected", "tables": len(tables)}


@router.get("/metrics")
def service_metrics():
    return metrics.snapshot()


@router.post("/verify/recruitment")
def verify_recruitment(file: UploadFile = File(...), db: Session = Depends(get_db)):
    settings = get_settings()
    filename = Path((file.filename or "upload.pdf").replace("\\", "/")).name
    if not filename.lower().endswith(".pdf") or file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Upload a PDF file using the application/pdf content type.")
    contents = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(contents) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"PDF exceeds the {settings.max_upload_mb} MB limit.")
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file does not have a valid PDF signature.")

    try:
        extracted_pdf = extract_pdf_text(contents, settings.max_pdf_pages)
    except PDFExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    report = verify_recruitment_document(db, extracted_pdf, filename=filename)
    fields = report["extracted"]
    record = VerificationReport(
        filename=filename[:255],
        verdict=report["verdict"],
        organization=fields["organization"],
        recruitment_title=fields["recruitment_title"],
        notification_number=fields["notification_number"],
        report=report,
    )
    db.add(record)
    db.flush()
    record_audit_event(
        db,
        "report.recruitment.created",
        target_id=record.id,
        details={
            "verdict": record.verdict,
            "pages_analyzed": report["metadata"]["pages_analyzed"],
            "reference_count": len(report["references_consulted"]),
        },
    )
    db.commit()
    db.refresh(record)
    return {"id": record.id, "filename": record.filename, "created_at": record.created_at, **report}


@router.get("/reports")
def list_reports(limit: int = 20, db: Session = Depends(get_db)):
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100.")
    records = db.scalars(
        select(VerificationReport).order_by(desc(VerificationReport.created_at)).limit(limit)
    ).all()
    return [
        {
            "id": record.id,
            "filename": record.filename,
            "verdict": record.verdict,
            "organization": record.organization,
            "recruitment_title": record.recruitment_title,
            "notification_number": record.notification_number,
            "created_at": record.created_at,
        }
        for record in records
    ]


@router.get("/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db)):
    record = db.get(VerificationReport, report_id)
    if not record:
        raise HTTPException(status_code=404, detail="Verification report not found.")
    return {"id": record.id, "filename": record.filename, "created_at": record.created_at, **record.report}
