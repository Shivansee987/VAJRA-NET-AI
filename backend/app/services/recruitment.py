import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, HttpUrl, ValidationError, field_validator


FIELD_LABELS = {
    "organization": "Organization",
    "recruitment_title": "Recruitment title",
    "notification_number": "Notification number",
    "important_dates": "Important dates",
    "eligibility": "Eligibility",
    "application_links": "Application links",
}

DATE_LABELS = {
    "application_start": r"(?:application|registration)\s+(?:start|begin|opening)\s+date",
    "application_deadline": r"(?:last|closing|application)\s+(?:date|deadline)|deadline(?:\s+for\s+application)?",
    "exam_date": r"(?:written\s+)?(?:examination|exam)\s+date",
}


class OfficialReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    authority: str
    title: str
    source_url: HttpUrl
    reviewed_at: str
    fields: dict[str, list[str]]

    @field_validator("source_url")
    @classmethod
    def require_https_source(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https":
            raise ValueError("Reference source URLs must use HTTPS.")
        return value


class CatalogError(ValueError):
    pass


def normalize(value: str) -> str:
    return re.sub(r"[\W_]+", " ", value.casefold(), flags=re.UNICODE).strip()


def _first_group(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
    return re.sub(r"\s+", " ", match.group(1)).strip(" \t:;,.") if match else None


def _label_value(text: str, label: str) -> str | None:
    return _first_group(text, rf"^\s*(?:{label})\s*[:\-]\s*([^\r\n]+)")


def extract_recruitment_fields(text: str) -> dict[str, Any]:
    fields: dict[str, list[str]] = {}
    for key in FIELD_LABELS:
        fields[key] = []

    for key, labels in {
        "organization": r"(?:organization|organisation|recruiting authority|department)",
        "recruitment_title": r"(?:recruitment title|post title|title of (?:the )?notification|advertisement for)",
        "notification_number": r"(?:notification|advertisement|advt|notice)\s*(?:no\.?|number|#)",
        "eligibility": r"(?:eligibility|educational qualification|essential qualification)",
    }.items():
        value = _label_value(text, labels)
        if value:
            fields[key] = [value]

    dates: list[str] = []
    for label, pattern in DATE_LABELS.items():
        value = _label_value(text, pattern)
        if value:
            dates.append(f"{label}: {value}")
    fields["important_dates"] = dates

    urls = re.findall(r"https?://[^\s<>\]\[()\"']+", text, flags=re.IGNORECASE)
    application_urls = []
    for raw_url in urls:
        url = raw_url.rstrip(".,;:")
        parsed = urlparse(url)
        if parsed.scheme == "https" and parsed.netloc and re.search(
            r"apply|application|recruit|career", parsed.path + " " + parsed.query, re.IGNORECASE
        ):
            application_urls.append(url)
    fields["application_links"] = list(dict.fromkeys(application_urls))

    organization = fields["organization"][0] if fields["organization"] else None
    recruitment_title = fields["recruitment_title"][0] if fields["recruitment_title"] else None
    notification_number = fields["notification_number"][0] if fields["notification_number"] else None
    return {
        "organization": organization,
        "recruitment_title": recruitment_title,
        "notification_number": notification_number,
        "fields": fields,
    }


def load_catalog(path: Path) -> list[OfficialReference]:
    try:
        raw_catalog = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CatalogError(f"Reference catalog not found: {path}") from None
    except json.JSONDecodeError as error:
        raise CatalogError(f"Reference catalog contains invalid JSON: {error.msg}") from error
    if not isinstance(raw_catalog, list):
        raise CatalogError("Reference catalog must contain a JSON array.")
    try:
        return [OfficialReference.model_validate(item) for item in raw_catalog]
    except ValidationError as error:
        raise CatalogError(f"Reference catalog entry is invalid: {error.errors()[0]['msg']}") from error


def _matching_references(
    extracted: dict[str, Any], catalog: list[OfficialReference]
) -> list[OfficialReference]:
    notification_number = extracted["notification_number"]
    organization = extracted["organization"]
    title = extracted["recruitment_title"]
    if notification_number:
        by_number = [
            reference for reference in catalog
            if reference.fields.get("notification_number")
            and normalize(reference.fields["notification_number"][0]) == normalize(notification_number)
        ]
        if by_number:
            return by_number
    if organization and title:
        return [
            reference for reference in catalog
            if reference.fields.get("organization")
            and reference.fields.get("recruitment_title")
            and normalize(reference.fields["organization"][0]) == normalize(organization)
            and normalize(reference.fields["recruitment_title"][0]) == normalize(title)
        ]
    return []


def create_verification_report(
    text: str, catalog: list[OfficialReference], *, page_count: int, ocr_used: bool
) -> dict[str, Any]:
    extracted = extract_recruitment_fields(text)
    references = _matching_references(extracted, catalog)
    evidence: list[dict[str, Any]] = []
    discrepancy_found = False
    uncovered_field = False

    if references:
        for field, submitted_values in extracted["fields"].items():
            if not submitted_values:
                continue
            matching_reference_values: list[str] = []
            citation = None
            has_comparator = False
            has_mismatch = False
            for reference in references:
                reference_values = reference.fields.get(field, [])
                if not reference_values:
                    continue
                has_comparator = True
                citation = {
                    "reference_id": reference.id,
                    "title": reference.title,
                    "authority": reference.authority,
                    "source_url": str(reference.source_url),
                    "reviewed_at": reference.reviewed_at,
                }
                normalized_reference = {normalize(value) for value in reference_values}
                if all(normalize(value) in normalized_reference for value in submitted_values):
                    matching_reference_values.extend(reference_values)
                else:
                    has_mismatch = True

            if has_comparator and not has_mismatch:
                evidence.append({
                    "field": field,
                    "label": FIELD_LABELS[field],
                    "status": "supported",
                    "submitted_values": submitted_values,
                    "reference_values": list(dict.fromkeys(matching_reference_values)),
                    "citation": citation,
                    "explanation": "The extracted value matches a curated reference entry.",
                })
            elif has_mismatch:
                discrepancy_found = True
                evidence.append({
                    "field": field,
                    "label": FIELD_LABELS[field],
                    "status": "discrepancy",
                    "submitted_values": submitted_values,
                    "reference_values": list(dict.fromkeys(matching_reference_values)),
                    "citation": citation,
                    "explanation": "The extracted value differs from a curated reference entry.",
                })
            else:
                uncovered_field = True
                evidence.append({
                    "field": field,
                    "label": FIELD_LABELS[field],
                    "status": "insufficient",
                    "submitted_values": submitted_values,
                    "reference_values": [],
                    "citation": None,
                    "explanation": "The reference entry does not cover this field.",
                })

    if discrepancy_found:
        verdict = "Discrepancy Detected"
    elif references and evidence and not uncovered_field and all(item["status"] == "supported" for item in evidence):
        verdict = "Supported by Official Evidence"
    else:
        verdict = "Insufficient Evidence"

    return {
        "verdict": verdict,
        "extracted": extracted,
        "evidence": evidence,
        "references_consulted": [
            {
                "reference_id": reference.id,
                "title": reference.title,
                "authority": reference.authority,
                "source_url": str(reference.source_url),
                "reviewed_at": reference.reviewed_at,
            }
            for reference in references
        ],
        "metadata": {
            "pages_analyzed": page_count,
            "ocr_used": ocr_used,
            "catalog_entries_available": len(catalog),
            "matched_reference_count": len(references),
        },
        "disclaimer": (
            "Automated text extraction and catalog comparison are informational, not an official "
            "endorsement. Confirm recruitment details directly with the cited authority."
        ),
    }
