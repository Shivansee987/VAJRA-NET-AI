import hashlib
import math
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ReferenceChunk, ReferenceVersion
from app.schemas import ReferenceSubmission
from app.services.embeddings import embed_texts
from app.services.pdf_parser import ExtractedPDF
from app.services.recruitment import extract_recruitment_fields


class DuplicateReferenceError(ValueError):
    pass


def sha256_hex(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()


def validate_source_url(source_url: str) -> None:
    parsed = urlparse(source_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(status_code=422, detail="Official source links must use HTTPS and a public hostname.")
    hostname = parsed.hostname.casefold().rstrip(".")
    if (
        parsed.username
        or parsed.password
        or hostname == "localhost"
        or hostname.endswith((".localhost", ".local", ".internal"))
    ):
        raise HTTPException(status_code=422, detail="Private, local, and credential-bearing source URLs are not accepted.")
    try:
        from ipaddress import ip_address

        address = ip_address(hostname)
    except ValueError:
        address = None
    if address and (
        address.is_private or address.is_loopback or address.is_link_local
        or address.is_multicast or address.is_reserved
    ):
        raise HTTPException(status_code=422, detail="Private or reserved IP addresses are not accepted as sources.")


def _comparison_fields(metadata: ReferenceSubmission, pdf: ExtractedPDF) -> tuple[dict[str, list[str]], dict]:
    extracted = extract_recruitment_fields(pdf.text)
    fields = extracted["fields"]

    def selected(value: str | None, key: str) -> list[str]:
        if value:
            return [value]
        return list(fields.get(key, []))

    dates = list(fields.get("important_dates", []))
    for key, value in (
        ("application_start", metadata.application_start_date),
        ("application_deadline", metadata.application_deadline),
    ):
        if value:
            dates = [entry for entry in dates if not entry.startswith(f"{key}:")]
            dates.append(f"{key}: {value}")

    comparison = {
        "organization": [metadata.organization or extracted["organization"] or ""],
        "recruitment_title": [metadata.recruitment_title],
        "notification_number": [metadata.notification_number],
        "publication_date": [metadata.publication_date or ""] if metadata.publication_date else list(
            fields.get("publication_date", [])
        ),
        "important_dates": dates,
        "eligibility": selected(metadata.eligibility_requirements, "eligibility"),
        "age_requirements": selected(metadata.age_requirements, "age_requirements"),
        "educational_qualifications": selected(
            metadata.educational_qualifications, "educational_qualifications"
        ),
        "application_links": [
            str(link) for link in metadata.application_links
        ] or list(fields.get("application_links", [])),
    }
    comparison["organization"] = [value for value in comparison["organization"] if value]
    extracted_record = {
        "comparison_fields": comparison,
        "rule_extracted_fields": fields,
        "confidence": {
            key: {
                "status": "extracted" if values else "missing",
                "score": None,
                "method": "uncalibrated labeled-rule baseline",
            }
            for key, values in fields.items()
        },
        "missing_fields": [key for key, values in fields.items() if not values],
    }
    return comparison, extracted_record


def _find_duplicate(
    db: Session,
    document_hash: str,
    source_url: str,
    notification_number: str,
    *,
    exclude_reference_id: str | None = None,
) -> ReferenceVersion | None:
    duplicate_identity = (
        (ReferenceVersion.source_url == source_url)
        & (ReferenceVersion.notification_number == notification_number)
    )
    if exclude_reference_id:
        duplicate_identity &= ReferenceVersion.reference_id != exclude_reference_id
    return db.scalar(
        select(ReferenceVersion).where(
            (ReferenceVersion.document_sha256 == document_hash)
            | duplicate_identity
        )
    )


def create_reference_version(
    db: Session,
    metadata: ReferenceSubmission,
    pdf: ExtractedPDF,
    document_bytes: bytes,
    *,
    reference_id: str | None = None,
) -> ReferenceVersion:
    source_url = str(metadata.source_url)
    validate_source_url(source_url)
    document_hash = sha256_hex(document_bytes)
    duplicate = _find_duplicate(
        db,
        document_hash,
        source_url,
        metadata.notification_number,
        exclude_reference_id=reference_id,
    )
    if duplicate:
        raise DuplicateReferenceError(
            f"Reference duplicates {duplicate.reference_id} version {duplicate.version}."
        )

    if reference_id:
        current_version = db.scalar(
            select(func.max(ReferenceVersion.version)).where(ReferenceVersion.reference_id == reference_id)
        )
        if current_version is None:
            raise LookupError("Reference record was not found.")
        next_version = current_version + 1
    else:
        reference_id = str(uuid4())
        next_version = 1

    comparison, extracted_record = _comparison_fields(metadata, pdf)
    organization = metadata.organization or (
        extracted_record["comparison_fields"]["organization"][0]
        if extracted_record["comparison_fields"]["organization"]
        else None
    )
    if not organization:
        raise ValueError("Provide an organization name or include an organization label in the PDF.")
    if metadata.application_links:
        comparison["application_links"] = [str(link) for link in metadata.application_links]
    extracted_record["comparison_fields"] = comparison
    record = ReferenceVersion(
        reference_id=reference_id,
        version=next_version,
        authority=metadata.authority,
        organization=organization,
        recruitment_title=metadata.recruitment_title,
        notification_number=metadata.notification_number,
        publication_date=metadata.publication_date,
        application_start_date=metadata.application_start_date,
        application_deadline=metadata.application_deadline,
        eligibility_requirements=metadata.eligibility_requirements,
        age_requirements=metadata.age_requirements,
        educational_qualifications=metadata.educational_qualifications,
        application_links=comparison["application_links"],
        extracted_fields=extracted_record,
        source_url=source_url,
        document_sha256=document_hash,
        review_status="pending",
        document_text=pdf.text,
        document_pages=pdf.page_texts,
        document_bytes=document_bytes,
    )
    db.add(record)
    db.flush()
    return record


def chunk_pages(page_texts: list[str], *, chunk_size: int = 1000, overlap: int = 120) -> list[tuple[int, str]]:
    chunks: list[tuple[int, str]] = []
    for page_number, text in enumerate(page_texts, start=1):
        remaining = text.strip()
        offset = 0
        while offset < len(remaining):
            end = min(offset + chunk_size, len(remaining))
            if end < len(remaining):
                boundary = remaining.rfind(" ", offset + chunk_size // 2, end)
                if boundary > offset:
                    end = boundary
            content = remaining[offset:end].strip()
            if content:
                chunks.append((page_number, content))
            if end >= len(remaining):
                break
            offset = max(end - overlap, offset + 1)
    return chunks


def index_approved_reference(db: Session, record: ReferenceVersion, page_texts: list[str] | None = None) -> int:
    source_pages = page_texts or [record.document_text]
    chunks = chunk_pages(source_pages)
    if not chunks:
        raise ValueError("Reference document contains no text chunks to index.")
    if len(chunks) > get_settings().max_reference_chunks:
        raise ValueError("Reference document exceeds the configured indexing chunk limit.")
    vectors = embed_texts([content for _, content in chunks])
    db.query(ReferenceChunk).filter(ReferenceChunk.reference_version_id == record.id).delete()
    for index, ((page_number, content), vector) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(
            ReferenceChunk(
                reference_version_id=record.id,
                chunk_index=index,
                page_number=page_number,
                content=content,
                embedding=vector,
            )
        )
    db.flush()
    return len(chunks)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    denominator = math.sqrt(sum(value * value for value in left)) * math.sqrt(
        sum(value * value for value in right)
    )
    if not denominator:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / denominator


def load_approved_chunks(
    db: Session,
    *,
    reference_version_ids: list[str] | None = None,
) -> list[tuple[ReferenceChunk, ReferenceVersion]]:
    statement = (
        select(ReferenceChunk, ReferenceVersion)
        .join(ReferenceVersion, ReferenceChunk.reference_version_id == ReferenceVersion.id)
        .where(ReferenceVersion.review_status == "approved")
    )
    if reference_version_ids is not None:
        if not reference_version_ids:
            return []
        statement = statement.where(ReferenceVersion.id.in_(reference_version_ids))
    return list(db.execute(statement).all())


def search_approved_chunks(
    db: Session,
    query: str,
    *,
    top_k: int = 5,
    reference_version_ids: list[str] | None = None,
    query_vector: list[float] | None = None,
    preloaded_chunks: list[tuple[ReferenceChunk, ReferenceVersion]] | None = None,
) -> list[dict]:
    if reference_version_ids is not None and not reference_version_ids:
        return []

    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import Float

        statement = (
            select(ReferenceChunk, ReferenceVersion)
            .join(ReferenceVersion, ReferenceChunk.reference_version_id == ReferenceVersion.id)
            .where(ReferenceVersion.review_status == "approved")
        )
        if reference_version_ids is not None:
            statement = statement.where(ReferenceVersion.id.in_(reference_version_ids))
        active_vector = query_vector if query_vector is not None else embed_texts([query])[0]
        distance = ReferenceChunk.embedding.op("<=>", return_type=Float())(active_vector)
        rows = db.execute(statement.order_by(distance).limit(top_k)).all()
        scored = [(chunk, version, 1.0 - float(distance_value)) for chunk, version, distance_value in rows]
    else:
        rows = (
            preloaded_chunks
            if preloaded_chunks is not None
            else load_approved_chunks(db, reference_version_ids=reference_version_ids)
        )
        if not rows:
            return []
        active_vector = query_vector if query_vector is not None else embed_texts([query])[0]
        scored = [
            (chunk, version, cosine_similarity(active_vector, chunk.embedding))
            for chunk, version in rows
            if chunk.embedding is not None
        ]
        scored.sort(key=lambda result: result[2], reverse=True)
        scored = scored[:top_k]

    return [
        {
            "chunk_id": chunk.id,
            "reference_version_id": version.id,
            "reference_id": version.reference_id,
            "version": version.version,
            "authority": version.authority,
            "title": version.recruitment_title,
            "notification_number": version.notification_number,
            "source_url": version.source_url,
            "publication_date": version.publication_date,
            "reviewed_at": version.verification_timestamp,
            "document_sha256": version.document_sha256,
            "page_number": chunk.page_number,
            "content": chunk.content,
            "similarity": round(score, 6),
        }
        for chunk, version, score in scored
    ]


def approve_reference(
    db: Session,
    record: ReferenceVersion,
    reviewer: str,
    review_notes: str,
    page_texts: list[str] | None = None,
) -> int:
    if record.review_status != "pending":
        raise ValueError("Only pending references may be approved.")
    validate_source_url(record.source_url)
    indexed_chunks = index_approved_reference(db, record, page_texts)
    older_approved = db.scalars(
        select(ReferenceVersion).where(
            ReferenceVersion.reference_id == record.reference_id,
            ReferenceVersion.review_status == "approved",
        )
    ).all()
    for prior in older_approved:
        prior.review_status = "superseded"
    record.review_status = "approved"
    record.verification_timestamp = datetime.now(timezone.utc)
    record.reviewed_by = reviewer
    record.review_notes = review_notes
    return indexed_chunks


def reference_summary(record: ReferenceVersion) -> dict:
    return {
        "id": record.id,
        "reference_id": record.reference_id,
        "version": record.version,
        "authority": record.authority,
        "organization": record.organization,
        "recruitment_title": record.recruitment_title,
        "notification_number": record.notification_number,
        "publication_date": record.publication_date,
        "application_start_date": record.application_start_date,
        "application_deadline": record.application_deadline,
        "eligibility_requirements": record.eligibility_requirements,
        "age_requirements": record.age_requirements,
        "educational_qualifications": record.educational_qualifications,
        "application_links": record.application_links,
        "source_url": record.source_url,
        "document_sha256": record.document_sha256,
        "review_status": record.review_status,
        "verification_timestamp": record.verification_timestamp,
        "reviewed_by": record.reviewed_by,
        "review_notes": record.review_notes,
        "created_at": record.created_at,
    }
