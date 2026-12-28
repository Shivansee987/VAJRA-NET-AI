from typing import Any
import re
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ReferenceVersion
from app.services.embeddings import embedding_status
from app.services.news_evidence import article_citation, search_approved_news_articles
from app.services.ner import extract_named_entities, ner_status
from app.services.nli import classify_pairs, nli_status
from app.services.pdf_parser import ExtractedPDF
from app.services.reference_service import search_approved_chunks
from app.services.recruitment import FIELD_LABELS, extract_recruitment_fields, normalize


def _identity_matches(extracted: dict, references: list[ReferenceVersion]) -> list[ReferenceVersion]:
    notification_number = extracted["notification_number"]
    if notification_number:
        by_number = [
            reference for reference in references
            if normalize(reference.notification_number) == normalize(notification_number)
        ]
        if by_number:
            return by_number
    organization = extracted["organization"]
    title = extracted["recruitment_title"]
    if organization and title:
        return [
            reference for reference in references
            if reference.organization
            and normalize(reference.organization) == normalize(organization)
            and normalize(reference.recruitment_title) == normalize(title)
        ]
    return []


def _reference_values(reference: ReferenceVersion, field: str) -> list[str]:
    values = reference.extracted_fields.get("comparison_fields", {}).get(field, [])
    return [str(value) for value in values if value]


def _citation(chunk: dict | None) -> dict | None:
    if not chunk:
        return None
    return {
        "reference_id": chunk["reference_id"],
        "reference_version_id": chunk["reference_version_id"],
        "chunk_id": chunk["chunk_id"],
        "version": chunk["version"],
        "title": chunk["title"],
        "authority": chunk["authority"],
        "source_url": chunk["source_url"],
        "source_type": "official_reference",
        "published_at": chunk.get("publication_date"),
        "retrieved_at": (
            chunk["reviewed_at"].isoformat()
            if chunk.get("reviewed_at") else None
        ),
        "document_url": f"/api/references/versions/{chunk['reference_version_id']}/document",
        "document_sha256": chunk["document_sha256"],
        "page_number": chunk["page_number"],
        "snippet": chunk["content"],
    }


def _field_status(
    submitted: list[str],
    reference_values: list[str],
    nli_result: dict,
    citation: dict | None,
    reference_conflict: bool,
) -> tuple[str, str]:
    if reference_values:
        reference_set = {normalize(value) for value in reference_values}
        if reference_conflict:
            return "insufficient", "Approved reference records disagree about this field."
        if all(normalize(value) in reference_set for value in submitted):
            return "supported", "Exact normalized value matches approved reference metadata."
        return "discrepancy", "Extracted value conflicts with approved reference metadata."
    if not citation:
        return "insufficient", "No approved reference evidence is available for this field."
    if nli_result["label"] == "supported":
        return "supported", "Pretrained NLI judged the cited passage to support this claim."
    if nli_result["label"] == "contradicted":
        return "discrepancy", "Pretrained NLI judged the cited passage to contradict this claim."
    return "insufficient", "Available passage does not establish support or contradiction."


def verify_recruitment_document(
    db: Session,
    document: ExtractedPDF,
    *,
    filename: str,
) -> dict[str, Any]:
    extracted = extract_recruitment_fields(document.text)
    named_entities = extract_named_entities(document.text)
    approved_references = db.scalars(
        select(ReferenceVersion)
        .where(ReferenceVersion.review_status == "approved")
        .order_by(ReferenceVersion.reference_id, ReferenceVersion.version.desc())
    ).all()
    candidates = _identity_matches(extracted, approved_references)
    candidate_ids = [record.id for record in candidates]

    field_pairs: list[tuple[str, list[str], list[dict], list[str], bool, int | None]] = []
    nli_pairs: list[tuple[str, str]] = []
    for field, submitted_values in extracted["fields"].items():
        if not submitted_values:
            continue
        query = f"{FIELD_LABELS[field]}: {'; '.join(submitted_values)}"
        results = search_approved_chunks(
            db, query, top_k=1, reference_version_ids=candidate_ids
        ) if candidate_ids else []
        per_reference_values = [_reference_values(record, field) for record in candidates]
        comparison_values = list(dict.fromkeys(
            value for values in per_reference_values for value in values
        ))
        normalized_sets = [
            {normalize(value) for value in values}
            for values in per_reference_values if values
        ]
        reference_conflict = len(normalized_sets) > 1 and any(
            values != normalized_sets[0] for values in normalized_sets[1:]
        )
        nli_index = None
        if results:
            nli_index = len(nli_pairs)
            nli_pairs.append((results[0]["content"], query))
        field_pairs.append(
            (field, submitted_values, results, comparison_values, reference_conflict, nli_index)
        )

    nli_results = classify_pairs(nli_pairs)
    evidence: list[dict[str, Any]] = []
    for field, submitted_values, results, reference_values, reference_conflict, nli_index in field_pairs:
        best_chunk = results[0] if results else None
        citation = _citation(best_chunk)
        nli_result = nli_results[nli_index] if nli_index is not None else {
            "label": "insufficient", "confidence": None, "model": nli_status()["model"], "method": "not_run"
        }
        status, explanation = _field_status(
            submitted_values, reference_values, nli_result, citation, reference_conflict
        )
        evidence.append({
            "field": field,
            "label": FIELD_LABELS[field],
            "status": status,
            "submitted_values": submitted_values,
            "reference_values": reference_values,
            "citation": citation,
            "retrieval_similarity": best_chunk["similarity"] if best_chunk else None,
            "nli_assessment": nli_result,
            "explanation": explanation,
        })

    discrepancy_found = any(item["status"] == "discrepancy" for item in evidence)
    if discrepancy_found:
        verdict = "Discrepancy Detected"
    elif candidates and evidence and all(item["status"] == "supported" for item in evidence):
        verdict = "Supported by Official Evidence"
    else:
        verdict = "Insufficient Evidence"

    return {
        "verdict": verdict,
        "filename": filename,
        "extracted": extracted,
        "extraction_confidence": {
            field: {
                "status": "extracted" if values else "missing",
                "score": None,
                "method": "uncalibrated labeled-rule baseline",
            }
            for field, values in extracted["fields"].items()
        },
        "missing_fields": [
            field for field, values in extracted["fields"].items() if not values
        ],
        "named_entities": named_entities,
        "evidence": evidence,
        "references_consulted": [
            {
                "reference_id": record.reference_id,
                "reference_version_id": record.id,
                "version": record.version,
                "authority": record.authority,
                "title": record.recruitment_title,
                "source_url": record.source_url,
                "document_sha256": record.document_sha256,
            }
            for record in candidates
        ],
        "metadata": {
            "pages_analyzed": document.page_count,
            "ocr_used": document.ocr_used,
            "approved_references_available": len(approved_references),
            "matched_reference_count": len(candidates),
            "retrieval_method": embedding_status()["status"],
            "nli_model_status": nli_status()["status"],
            "ner_model_status": ner_status()["status"],
            "explanation_method": "deterministic evidence-grounded templates",
        },
        "explanation": _explain(evidence, verdict),
        "disclaimer": (
            "This automated comparison is informational and is not an official endorsement or "
            "proof of document authenticity. Confirm details directly with the cited authority."
        ),
    }


def _explain(evidence: list[dict], verdict: str) -> str:
    if verdict == "Discrepancy Detected":
        fields = ", ".join(item["label"] for item in evidence if item["status"] == "discrepancy")
        return f"Approved reference evidence conflicts with extracted {fields}. Review the cited passages and verify with the issuing authority."
    if verdict == "Supported by Official Evidence":
        return "Every extracted field is covered by the matched approved reference version. This supports the extracted details only; it does not authenticate the entire uploaded document."
    if not evidence:
        return "No recruitment fields could be compared with an approved reference. The result is insufficient evidence, not a confirmation or rejection."
    return "One or more extracted fields lack comparable approved evidence. The result is insufficient evidence, not a confirmation or rejection."


def verify_claim(
    db: Session,
    claim: str,
    *,
    reference_id: str | None = None,
    top_k: int = 5,
    include_news_articles: bool = False,
) -> dict[str, Any]:
    candidate_version_ids = None
    if reference_id:
        records = db.scalars(
            select(ReferenceVersion).where(
                ReferenceVersion.reference_id == reference_id,
                ReferenceVersion.review_status == "approved",
            )
        ).all()
        candidate_version_ids = [record.id for record in records]
    retrieved = search_approved_chunks(
        db, claim, top_k=top_k, reference_version_ids=candidate_version_ids
    )
    assessments = classify_pairs([(item["content"], claim) for item in retrieved])
    results = []
    for item, assessment in zip(retrieved, assessments, strict=True):
        results.append({
            "status": assessment["label"],
            "assessment": assessment,
            "similarity": item["similarity"],
            "citation": _citation(item),
        })
    if include_news_articles:
        articles = search_approved_news_articles(db, claim, top_k=top_k)
        article_assessments = classify_pairs([(item["assessment_text"], claim) for item in articles])
        for item, assessment in zip(articles, article_assessments, strict=True):
            results.append({
                "status": assessment["label"],
                "assessment": assessment,
                "similarity": item["similarity"],
                "citation": article_citation(item),
            })
    verdict = "insufficient"
    labels = {item["status"] for item in results if item["status"] in {"supported", "contradicted"}}
    if labels == {"supported", "contradicted"}:
        verdict = "insufficient"
    elif labels == {"contradicted"}:
        verdict = "contradicted"
    elif labels == {"supported"}:
        verdict = "supported"
    if include_news_articles and verdict in {"supported", "contradicted"}:
        domains = {
            (urlparse(item["citation"]["source_url"]).hostname or "").casefold()
            for item in results
            if item["status"] == verdict and item.get("citation", {}).get("source_url")
        }
        explicit_year = bool(re.search(r"\b(?:19|20)\d{2}\b", claim))
        if len(domains) < 2 or explicit_year:
            verdict = "human_review_required"

    temporal_context = None
    if include_news_articles:
        temporal_context = {
            "explicit_year_mentions": re.findall(r"\b(?:19|20)\d{2}\b", claim),
            "evidence_publication_dates": [
                item["citation"].get("published_at")
                for item in results
                if item.get("citation", {}).get("published_at")
            ],
            "evidence_retrieval_dates": [
                item["citation"].get("retrieved_at")
                for item in results
                if item.get("citation", {}).get("retrieved_at")
            ],
            "note": "Publication and retrieval dates are surfaced for review; dates alone do not prove or disprove a claim.",
        }
    if include_news_articles and verdict == "human_review_required":
        explanation = (
            "Retrieved evidence requires human review because independent corroboration is limited "
            "or the claim contains an explicit year. Compare source provenance and publication dates."
        )
    elif results:
        explanation = (
            "This result is generated only from retrieved approved-reference excerpts; "
            "semantic similarity alone is not treated as proof."
        )
    else:
        explanation = "No approved reference excerpts were retrieved; the claim remains unverified."
    return {
        "claim": claim,
        "verdict": verdict,
        "evidence": results,
        "model_status": nli_status(),
        "retrieval_status": embedding_status(),
        "temporal_context": temporal_context,
        "explanation": explanation,
    }
