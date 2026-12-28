from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ReferenceVersion
from app.schemas import (
    ClaimVerificationRequest,
    ReferenceApproval,
    ReferenceSearchRequest,
    ReferenceSubmission,
)
from app.security import Curator
from app.services.embeddings import embedding_status, embed_texts
from app.services.audit import record_audit_event
from app.services.nli import nli_status
from app.services.ner import ner_status
from app.services.pdf_parser import PDFExtractionError, extract_pdf_text
from app.services.reference_service import (
    DuplicateReferenceError,
    approve_reference,
    create_reference_version,
    index_approved_reference,
    reference_summary,
    search_approved_chunks,
)
from app.services.verification import verify_claim


router = APIRouter()


async def _read_reference_pdf(file: UploadFile):
    settings = get_settings()
    filename = Path((file.filename or "reference.pdf").replace("\\", "/")).name
    if not filename.lower().endswith(".pdf") or file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Upload a PDF using the application/pdf content type.")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"PDF exceeds the {settings.max_upload_mb} MB limit.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The upload does not have a PDF signature.")
    try:
        document = extract_pdf_text(content, settings.max_pdf_pages)
    except PDFExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return content, document


def _submission(metadata: str) -> ReferenceSubmission:
    try:
        return ReferenceSubmission.model_validate_json(metadata)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors()[0]["msg"]) from error


def _record(db: Session, version_id: str) -> ReferenceVersion:
    record = db.get(ReferenceVersion, version_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Reference version was not found.")
    return record


def _persist_new_reference(db: Session, submission, document, contents, *, reference_id=None):
    try:
        record = create_reference_version(
            db, submission, document, contents, reference_id=reference_id
        )
        record_audit_event(
            db,
            "reference.ingested",
            target_id=record.id,
            details={"reference_id": record.reference_id, "version": record.version},
        )
        db.commit()
        db.refresh(record)
        return record
    except DuplicateReferenceError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except LookupError as error:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="A matching reference version already exists.") from error


@router.post("/references/ingest", status_code=201)
async def ingest_reference(
    metadata: str = Form(...),
    file: UploadFile = File(...),
    _: str = Curator,
    db: Session = Depends(get_db),
):
    submission = _submission(metadata)
    contents, document = await _read_reference_pdf(file)
    record = _persist_new_reference(db, submission, document, contents)
    return reference_summary(record)


@router.post("/references/{reference_id}/versions", status_code=201)
async def create_reference_revision(
    reference_id: str,
    metadata: str = Form(...),
    file: UploadFile = File(...),
    _: str = Curator,
    db: Session = Depends(get_db),
):
    submission = _submission(metadata)
    contents, document = await _read_reference_pdf(file)
    record = _persist_new_reference(
        db, submission, document, contents, reference_id=reference_id
    )
    return reference_summary(record)


@router.get("/references/review-queue")
def review_queue(_: str = Curator, db: Session = Depends(get_db)):
    records = db.scalars(
        select(ReferenceVersion)
        .where(ReferenceVersion.review_status == "pending")
        .order_by(ReferenceVersion.created_at)
    ).all()
    return [reference_summary(record) for record in records]


@router.post("/references/versions/{version_id}/approve")
def approve_reference_version(
    version_id: str,
    approval: ReferenceApproval,
    _: str = Curator,
    db: Session = Depends(get_db),
):
    record = _record(db, version_id)
    if not approval.source_reviewed or not approval.public_access_confirmed:
        raise HTTPException(
            status_code=422,
            detail="Approval requires confirmation that the source was reviewed and is publicly accessible.",
        )
    try:
        chunks_created = approve_reference(
            db,
            record,
            reviewer="curator",
            review_notes=approval.review_notes,
            page_texts=record.document_pages,
        )
        record_audit_event(
            db,
            "reference.approved",
            target_id=record.id,
            details={
                "reference_id": record.reference_id,
                "version": record.version,
                "document_sha256": record.document_sha256,
                "indexed_chunks": chunks_created,
            },
        )
        db.commit()
        db.refresh(record)
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {**reference_summary(record), "indexed_chunks": chunks_created}


@router.get("/references/{reference_id}/versions")
def reference_versions(reference_id: str, _: str = Curator, db: Session = Depends(get_db)):
    records = db.scalars(
        select(ReferenceVersion)
        .where(ReferenceVersion.reference_id == reference_id)
        .order_by(ReferenceVersion.version.desc())
    ).all()
    if not records:
        raise HTTPException(status_code=404, detail="Reference record was not found.")
    return [reference_summary(record) for record in records]


@router.get("/references")
def approved_references(db: Session = Depends(get_db)):
    records = db.scalars(
        select(ReferenceVersion)
        .where(ReferenceVersion.review_status == "approved")
        .order_by(desc(ReferenceVersion.verification_timestamp))
    ).all()
    return [reference_summary(record) for record in records]


@router.get("/references/versions/{version_id}/document")
def reference_document(version_id: str, db: Session = Depends(get_db)):
    record = _record(db, version_id)
    if record.review_status != "approved":
        raise HTTPException(status_code=404, detail="Approved source document was not found.")
    return Response(
        content=record.document_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="reference-{record.reference_id}-v{record.version}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


@router.get("/references/versions/{version_id}/review-document")
def pending_reference_document(
    version_id: str, _: str = Curator, db: Session = Depends(get_db)
):
    record = _record(db, version_id)
    if record.review_status != "pending":
        raise HTTPException(status_code=404, detail="Pending review document was not found.")
    return Response(
        content=record.document_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="reference-{record.reference_id}-v{record.version}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


@router.post("/references/search")
def semantic_reference_search(
    request: ReferenceSearchRequest, db: Session = Depends(get_db)
):
    results = search_approved_chunks(db, request.query, top_k=request.top_k)
    return {
        "query": request.query,
        "results": results,
        "retrieval_status": embedding_status(),
        "note": "Similarity ranks candidate passages; it is not evidence of authenticity.",
    }


@router.post("/claims/verify")
def verify_public_claim(
    request: ClaimVerificationRequest,
    db: Session = Depends(get_db),
):
    return verify_claim(
        db, request.claim, reference_id=request.reference_id, top_k=request.top_k
    )


@router.get("/models/status")
def model_status():
    return {
        "embedding": embedding_status(),
        "nli": nli_status(),
        "ner": ner_status(),
        "explanation": {
            "status": "ready",
            "method": "deterministic evidence-grounded templates",
            "llm_used": False,
        },
    }


@router.post("/references/versions/{version_id}/reindex")
def reindex_reference(version_id: str, _: str = Curator, db: Session = Depends(get_db)):
    record = _record(db, version_id)
    if record.review_status != "approved":
        raise HTTPException(status_code=409, detail="Only approved reference versions can be indexed.")
    try:
        count = index_approved_reference(db, record)
        record_audit_event(
            db,
            "reference.reindexed",
            target_id=record.id,
            details={"reference_id": record.reference_id, "version": record.version, "indexed_chunks": count},
        )
        db.commit()
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"reference_version_id": record.id, "indexed_chunks": count, "embedding": embedding_status()}
