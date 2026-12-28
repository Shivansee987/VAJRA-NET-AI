import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, HttpUrl, ValidationError, field_validator


FIELD_LABELS = {
    "organization": "Organization",
    "recruitment_title": "Recruitment title",
    "notification_number": "Notification number",
    "publication_date": "Publication date",
    "important_dates": "Important dates",
    "eligibility": "Eligibility",
    "age_requirements": "Age requirements",
    "educational_qualifications": "Educational qualifications",
    "application_links": "Application links",
}

DATE_LABELS = {
    "application_start": r"(?:application|registration)\s+(?:start|begin(?:ning)?|opening|commencement)\s+date",
    "application_deadline": r"last\s+date(?:\s+(?:to|for)\s+(?:apply|applications?|submission))?|(?:closing|application)\s+(?:date|deadline)|deadline(?:\s+for\s+application)?",
    "application_period": r"(?:application|registration)\s+(?:period|window|dates)",
    "exam_date": r"(?:written\s+)?(?:examination|exam)\s+date",
    "publication_date": r"(?:publication|published|issue|notification)\s+date",
}

_MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_DATE_TOKEN = re.compile(
    rf"\b(?:\d{{4}}[-/.]\d{{1,2}}[-/.]\d{{1,2}}|\d{{1,2}}[-/.]\d{{1,2}}[-/.]\d{{2,4}}|\d{{1,2}}(?:st|nd|rd|th)?(?:[-/.]|\s+){_MONTH}\.?(?:[-/.]|\s+)\d{{2,4}}|{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{2,4}})\b",
    re.IGNORECASE,
)
_DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d",
    "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%d/%m/%y", "%d-%m-%y", "%d.%m.%y",
    "%d-%B-%Y", "%d-%b-%Y", "%d/%B/%Y", "%d/%b/%Y",
    "%d.%B.%Y", "%d.%b.%Y",
    "%d-%B-%y", "%d-%b-%y", "%d/%B/%y", "%d/%b/%y",
    "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y",
    "%d %B %y", "%d %b %y", "%B %d %y", "%b %d %y",
)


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
    value = re.sub(r"\s+", " ", value).strip()
    prefix, separator, date_value = value.partition(":")
    candidate = date_value.strip() if separator else value
    normalized_date = normalize_date(candidate)
    if normalized_date:
        normalized_prefix = re.sub(r"[\W_]+", " ", prefix.casefold()).strip()
        return f"{normalized_prefix}:{normalized_date}" if separator else normalized_date
    return re.sub(r"[\W_]+", " ", value.casefold(), flags=re.UNICODE).strip()


def normalize_date(value: str) -> str | None:
    cleaned = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[,]", "", cleaned)
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, date_format).date().isoformat()
        except ValueError:
            continue
    return None


def _date_values(value: str) -> list[str]:
    dates: list[str] = []
    for match in _DATE_TOKEN.finditer(value):
        raw_date = match.group(0)
        dates.append(normalize_date(raw_date) or raw_date.strip())
    return list(dict.fromkeys(dates))


def _first_group(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
    return re.sub(r"\s+", " ", match.group(1)).strip(" \t:;,.") if match else None


def _label_value(text: str, label: str) -> str | None:
    return _first_group(text, rf"^\s*(?:{label})\s*[:\-]\s*([^\r\n]+)")


def _is_section_heading(line: str) -> bool:
    value = line.strip()
    if not value or value.startswith(("-", "*", "\u2022")):
        return False
    return bool(re.match(r"^[A-Za-z][A-Za-z /&()\-]{1,55}\s*:\s*", value))


def _label_block(text: str, label: str, *, max_lines: int = 10, max_chars: int = 2000) -> str | None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(rf"^\s*(?:{label})\s*(?::|[-\u2013\u2014])?\s*(.*?)\s*$", line, re.IGNORECASE)
        if not match:
            continue
        parts = [match.group(1).strip()] if match.group(1).strip() else []
        for continuation in lines[index + 1 : index + max_lines + 1]:
            if not continuation.strip() or _is_section_heading(continuation):
                break
            parts.append(continuation.strip().lstrip("-* \u2022"))
            if sum(len(part) for part in parts) >= max_chars:
                break
        result = re.sub(r"\s+", " ", " ".join(parts)).strip(" \t:;,")
        return result[:max_chars] or None
    return None


def extract_recruitment_fields(text: str) -> dict[str, Any]:
    fields: dict[str, list[str]] = {}
    for key in FIELD_LABELS:
        fields[key] = []

    for key, labels in {
        "organization": r"(?:organization|organisation|recruiting authority|department)",
        "recruitment_title": r"(?:recruitment title|post title|title of (?:the )?notification|advertisement for)",
        "notification_number": r"(?:notification|advertisement|advt|notice)\s*(?:no\.?|number|#|id)",
        "eligibility": r"(?:eligibility(?: criteria| requirements)?|essential qualification)",
        "age_requirements": r"(?:age\s+(?:limit|requirement|criteria)|minimum\s+age)",
        "educational_qualifications": r"(?:educational qualification|education requirement|minimum qualification)",
        "publication_date": DATE_LABELS["publication_date"],
    }.items():
        if key == "publication_date":
            continue
        value = (
            _label_block(text, labels)
            if key in {"eligibility", "age_requirements", "educational_qualifications"}
            else _label_value(text, labels)
        )
        if value:
            fields[key] = [value]

    dates: list[str] = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        for label, pattern in DATE_LABELS.items():
            match = re.match(rf"^\s*(?:{pattern})\s*(?::|[-\u2013\u2014])?\s*(.*?)\s*$", line, re.IGNORECASE)
            if not match:
                continue
            raw_value = match.group(1)
            if not raw_value and index + 1 < len(lines) and not _is_section_heading(lines[index + 1]):
                raw_value = lines[index + 1].strip()
            values = _date_values(raw_value)
            if label == "application_period" and len(values) > 1:
                dates.append(f"application_start: {values[0]}")
                dates.append(f"application_deadline: {values[-1]}")
            else:
                if label == "publication_date":
                    fields["publication_date"].extend(values)
                else:
                    dates.extend(f"{label}: {value}" for value in values)
    fields["important_dates"] = dates

    urls = re.findall(r"https?://[^\s<>\]\[()\"']+", text, flags=re.IGNORECASE)
    application_urls = []
    for raw_url in urls:
        url = raw_url.rstrip(".,;:")
        parsed = urlparse(url)
        url_line = next((index for index, line in enumerate(lines) if raw_url in line), -1)
        context_lines = lines[max(0, url_line - 1) : url_line + 2] if url_line >= 0 else []
        line_context = " ".join(context_lines)
        if parsed.scheme == "https" and parsed.netloc and (
            re.search(r"apply|application|recruit|career", parsed.netloc + parsed.path + " " + parsed.query, re.IGNORECASE)
            or re.search(r"apply|application|recruit|career|candidate portal", line_context, re.IGNORECASE)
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
