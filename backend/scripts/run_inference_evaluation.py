import argparse
import hashlib
import importlib.metadata
import json
import platform
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pymupdf as fitz
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.config import get_settings
from app.models import ReferenceVersion
from app.services.embeddings import embed_texts, embedding_status
from app.services.evaluation import evaluate_records
from app.services.ner import extract_named_entities, ner_status
from app.services.model_paths import cached_model_revision
from app.services.nli import classify_pairs, nli_status
from app.services.pdf_parser import ExtractedPDF
from app.services.reference_service import cosine_similarity, index_approved_reference
from app.services.recruitment import extract_recruitment_fields
from app.services.verification import verify_recruitment_document


DATASET_TYPES = {"synthetic", "public_benchmark", "curator_reviewed"}
VERDICTS = {
    "Supported by Official Evidence",
    "Discrepancy Detected",
    "Insufficient Evidence",
}


def _read_dataset(path: Path) -> list[dict]:
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("Evaluation dataset is empty.")
    for index, record in enumerate(records, start=1):
        if record.get("dataset_type") not in DATASET_TYPES:
            raise ValueError(f"Dataset row {index} must declare a supported dataset_type.")
        if not isinstance(record.get("document_text"), str) or not record["document_text"].strip():
            raise ValueError(f"Dataset row {index} is missing document_text.")
        if record.get("expected_verdict") not in VERDICTS:
            raise ValueError(f"Dataset row {index} has an invalid expected_verdict.")
    return records


def _pdf_bytes(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    contents = document.tobytes()
    document.close()
    return contents


def _reference_record(data: dict) -> ReferenceVersion:
    comparison_fields = {
        "organization": [data["organization"]],
        "recruitment_title": [data["recruitment_title"]],
        "notification_number": [data["notification_number"]],
        "publication_date": [data["publication_date"]],
        "important_dates": [
            f"application_start: {data['application_start_date']}",
            f"application_deadline: {data['application_deadline']}",
        ],
        "eligibility": [data["eligibility_requirements"]],
        "age_requirements": [data["age_requirements"]],
        "educational_qualifications": [data["educational_qualifications"]],
        "application_links": data["application_links"],
    }
    encoded_document = _pdf_bytes(data["document_text"])
    return ReferenceVersion(
        reference_id=data["reference_id"],
        version=1,
        authority="Synthetic evaluation fixture; not an issuing authority",
        organization=data["organization"],
        recruitment_title=data["recruitment_title"],
        notification_number=data["notification_number"],
        publication_date=data["publication_date"],
        application_start_date=data["application_start_date"],
        application_deadline=data["application_deadline"],
        eligibility_requirements=data["eligibility_requirements"],
        age_requirements=data["age_requirements"],
        educational_qualifications=data["educational_qualifications"],
        application_links=data["application_links"],
        extracted_fields={"comparison_fields": comparison_fields},
        source_url=data["source_url"],
        document_sha256=hashlib.sha256(encoded_document).hexdigest(),
        review_status="approved",
        reviewed_by="synthetic evaluation fixture",
        review_notes="Synthetic-only evaluation data; not an approved official source.",
        document_text=data["document_text"],
        document_pages=[data["document_text"]],
        document_bytes=encoded_document,
    )


def _same_reference_metadata(left: ReferenceVersion, right: ReferenceVersion) -> bool:
    fields = (
        "reference_id",
        "authority",
        "organization",
        "recruitment_title",
        "notification_number",
        "publication_date",
        "application_start_date",
        "application_deadline",
        "eligibility_requirements",
        "age_requirements",
        "educational_qualifications",
        "application_links",
        "source_url",
    )
    return all(getattr(left, field) == getattr(right, field) for field in fields)


def _retrieval_ranking(record: dict) -> tuple[list[str], list[dict]]:
    candidates = record.get("retrieval_candidates", [])
    if not candidates:
        return [], []
    query_vector = embed_texts([record["retrieval_query"]])[0]
    vectors = embed_texts([candidate["text"] for candidate in candidates])
    ranked = sorted(
        (
            (
                candidate["reference_id"],
                candidate["text"],
                cosine_similarity(query_vector, vector),
            )
            for candidate, vector in zip(candidates, vectors, strict=True)
        ),
        key=lambda item: item[2],
        reverse=True,
    )
    return (
        [reference_id for reference_id, _, _ in ranked],
        [
            {"reference_id": reference_id, "similarity": round(score, 6), "text": text}
            for reference_id, text, score in ranked
        ],
    )


def _model_revisions() -> dict[str, str]:
    statuses = (embedding_status(), nli_status(), ner_status())
    revisions = {}
    for status in statuses:
        model_id = status["model"]
        revision = cached_model_revision(model_id)
        if revision is None:
            raise RuntimeError(f"No recorded local model revision was found for {model_id}.")
        revisions[model_id] = revision
    return revisions


def run_evaluation(dataset_path: Path, output_dir: Path) -> tuple[dict, str]:
    records = _read_dataset(dataset_path)
    embed_texts(["warm-up query"])
    classify_pairs([("A synthetic premise.", "A synthetic hypothesis.")])
    extract_named_entities("Synthetic Defence Academy recruitment notice.")
    embedding = embedding_status()
    nli = nli_status()
    ner = ner_status()
    if (
        embedding["status"] != "loaded"
        or nli["status"] != "loaded"
        or ner["status"] != "loaded"
    ):
        raise RuntimeError(
            "Real embedding, NLI, and NER inference are required for this evaluation. "
            f"Current status: embedding={embedding['status']}, "
            f"nli={nli['status']}, ner={ner['status']}. "
            "Install optional dependencies and run scripts.cache_models first."
        )
    model_revisions = _model_revisions()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    metric_records = []
    inference_results = []
    indexed_references: dict[str, ReferenceVersion] = {}
    try:
        with Session(engine, expire_on_commit=False) as session:
            for record in records:
                extracted = extract_recruitment_fields(record["document_text"])
                predicted_fields = {
                    field: values
                    for field, values in extracted["fields"].items()
                    if values
                }
                nli_evaluations = []
                pairs = record.get("nli_pairs", [])
                assessments = classify_pairs([
                    (item["premise"], item["hypothesis"]) for item in pairs
                ])
                for expected, assessment in zip(pairs, assessments, strict=True):
                    nli_evaluations.append({
                        "expected_nli_label": expected["expected_label"],
                        "predicted_nli_label": assessment["label"],
                        "confidence": assessment["confidence"],
                        "method": assessment["method"],
                    })

                retrieved_ids, ranked_passages = _retrieval_ranking(record)
                reference = record.get("reference")
                if reference:
                    reference_version = _reference_record(reference)
                    existing_reference = indexed_references.get(reference_version.reference_id)
                    if existing_reference:
                        if not _same_reference_metadata(existing_reference, reference_version):
                            raise ValueError(
                                "Evaluation data reuses a reference_id for conflicting metadata: "
                                f"{reference_version.reference_id}"
                            )
                    else:
                        session.add(reference_version)
                        session.flush()
                        index_approved_reference(session, reference_version)
                        session.flush()
                        indexed_references[reference_version.reference_id] = reference_version

                start = time.perf_counter()
                report = verify_recruitment_document(
                    session,
                    ExtractedPDF(
                        text=record["document_text"],
                        page_count=1,
                        ocr_used=False,
                        page_texts=[record["document_text"]],
                    ),
                    filename=f"{record['record_id']}.synthetic.txt",
                )
                latency_ms = (time.perf_counter() - start) * 1000
                metric_records.append({
                    "expected_fields": record.get("expected_fields", {}),
                    "predicted_fields": predicted_fields,
                    "nli_evaluations": nli_evaluations,
                    "relevant_reference_ids": record.get("relevant_reference_ids", []),
                    "retrieved_reference_ids": retrieved_ids,
                    "expected_verdict": record["expected_verdict"],
                    "predicted_verdict": report["verdict"],
                    "latency_ms": latency_ms,
                })
                inference_results.append({
                    "record_id": record["record_id"],
                    "dataset_type": record["dataset_type"],
                    "extracted_fields": extracted["fields"],
                    "nli": nli_evaluations,
                    "retrieval": ranked_passages,
                    "expected_verdict": record["expected_verdict"],
                    "predicted_verdict": report["verdict"],
                    "warm_inference_latency_ms": round(latency_ms, 3),
                    "report": report,
                })
    finally:
        engine.dispose()

    metrics = evaluate_records(metric_records)
    dataset_counts = dict(Counter(record["dataset_type"] for record in records))
    result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(dataset_path),
            "record_count": len(records),
            "counts_by_type": dataset_counts,
            "synthetic_only": set(dataset_counts) == {"synthetic"},
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "torch": importlib.metadata.version("torch"),
            "transformers": importlib.metadata.version("transformers"),
            "sentence_transformers": importlib.metadata.version("sentence-transformers"),
            "nli_confidence_threshold": get_settings().nli_min_confidence,
        },
        "models": {
            "embedding": embedding,
            "nli": nli,
            "ner": ner,
            "cached_snapshot_revisions": model_revisions,
        },
        "metrics": metrics,
        "inference_results": inference_results,
        "limitations": [
            "The bundled dataset is synthetic and is not a public benchmark or curator-reviewed real-world corpus.",
            "Metrics characterize only these labeled examples and do not establish deployment accuracy or source authenticity.",
            "End-to-end timing is warm-model CPU time for the verification service and excludes process startup and PDF rasterization.",
            "NLI scores are uncalibrated; exact structured-field comparisons take precedence over NLI.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = datetime.now(timezone.utc).strftime("inference-%Y%m%dT%H%M%S%fZ")
    json_path = output_dir / f"{filename}.json"
    markdown_path = output_dir / f"{filename}.md"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    report_text = _markdown_report(result, json_path.name)
    markdown_path.write_text(report_text, encoding="utf-8")
    return result, str(json_path)


def _markdown_report(result: dict, json_filename: str) -> str:
    metrics = result["metrics"]
    extraction = metrics["extraction"]
    nli = metrics["nli"]
    retrieval = metrics["retrieval"]
    end_to_end = metrics["end_to_end"]
    timing = metrics["response_time_ms"]
    lines = [
        "# VAJRA-NET AI model evaluation",
        "",
        f"- Run: `{result['created_at']}`",
        f"- Dataset records: {result['dataset']['record_count']}",
        f"- Dataset type counts: `{json.dumps(result['dataset']['counts_by_type'], sort_keys=True)}`",
        "- Dataset classification: **synthetic-only; not real-world model performance**",
        f"- Full result: `{json_filename}`",
        "",
        "## Model and test configuration",
        "",
        f"- Embedding: `{result['models']['embedding']['model']}` ({result['models']['embedding']['status']})",
        f"- NLI: `{result['models']['nli']['model']}` ({result['models']['nli']['status']})",
        f"- NER: `{result['models']['ner']['model']}` ({result['models']['ner']['status']})",
        f"- Snapshot revisions: `{json.dumps(result['models']['cached_snapshot_revisions'], sort_keys=True)}`",
        f"- Runtime: Python {result['environment']['python']}, torch {result['environment']['torch']}, transformers {result['environment']['transformers']}, sentence-transformers {result['environment']['sentence_transformers']}",
        "- Device: CPU; models warmed before per-document timing.",
        "",
        "## Metrics",
        "",
        f"- Extraction macro precision / recall / F1: {extraction['macro_precision']} / {extraction['macro_recall']} / {extraction['macro_f1']}",
        f"- NLI accuracy / macro F1: {nli['accuracy'] if nli else None} / {nli['macro_f1'] if nli else None}",
        f"- NLI confusion matrix: `{json.dumps(nli['confusion_matrix'] if nli else None, sort_keys=True)}`",
        f"- Retrieval Recall@1 / Recall@5 / MRR: {retrieval['recall_at_k']['1'] if retrieval else None} / {retrieval['recall_at_k']['5'] if retrieval else None} / {retrieval['mean_reciprocal_rank'] if retrieval else None}",
        f"- End-to-end correct verdict rate / false-positive rate: {end_to_end['correct_verdict_rate'] if end_to_end else None} / {end_to_end['false_positive_rate'] if end_to_end else None}",
        f"- Warm service latency mean / p95 (ms): {timing['mean']} / {timing['p95']}",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {item}" for item in result["limitations"])
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run real local-model inference on labeled JSONL data.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "evaluation" / "results",
    )
    args = parser.parse_args()
    try:
        result, output_path = run_evaluation(args.dataset, args.output_dir)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        print(f"Evaluation failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(f"Saved real-inference evaluation results: {output_path}")
    print(json.dumps(result["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
