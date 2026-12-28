import argparse
import json
import math
import statistics
import sys
from pathlib import Path

LABELS = ("supported", "contradicted", "insufficient", "human_review_required")
CATEGORIES = ("genuine_evidence", "synthetic_alteration", "unverified_claim")
ABSTENTION_LABELS = {"insufficient", "human_review_required"}


def _read_rows(path: Path) -> list[dict]:
    rows = []
    seen_ids = set()
    try:
        with path.open(encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"Line {line_number} is not valid JSON.") from error
                if not isinstance(row, dict):
                    raise ValueError(f"Line {line_number} must contain a JSON object.")
                record_id = row.get("record_id")
                if not isinstance(record_id, str) or not record_id.strip() or record_id in seen_ids:
                    raise ValueError(f"Line {line_number} must have a unique non-empty record_id.")
                seen_ids.add(record_id)
                _validate_row(row, line_number)
                rows.append(row)
    except OSError as error:
        raise ValueError(f"Could not read evaluation file: {error}") from error
    if not rows:
        raise ValueError("Evaluation file contains no labeled records; no metrics were produced.")
    return rows


def _validate_row(row: dict, line_number: int) -> None:
    required = {
        "category", "expected_verdict", "predicted_verdict", "relevant_source_ids",
        "retrieved_source_ids", "cited_source_ids", "valid_citation_source_ids",
        "expected_abstention", "predicted_abstention",
    }
    missing = required - row.keys()
    if missing:
        raise ValueError(f"Line {line_number} is missing: {', '.join(sorted(missing))}.")
    if row["category"] not in CATEGORIES:
        raise ValueError(f"Line {line_number} has an unsupported category.")
    if row["expected_verdict"] not in LABELS or row["predicted_verdict"] not in LABELS:
        raise ValueError(f"Line {line_number} has an unsupported verification label.")
    for key in ("relevant_source_ids", "retrieved_source_ids", "cited_source_ids", "valid_citation_source_ids"):
        if not isinstance(row[key], list) or not all(isinstance(item, str) for item in row[key]):
            raise ValueError(f"Line {line_number} field {key} must be a list of source IDs.")
    for key in ("expected_abstention", "predicted_abstention"):
        if not isinstance(row[key], bool):
            raise ValueError(f"Line {line_number} field {key} must be boolean.")
    if row["expected_abstention"] != (row["expected_verdict"] in ABSTENTION_LABELS):
        raise ValueError(f"Line {line_number} expected_abstention conflicts with expected_verdict.")
    if row["predicted_abstention"] != (row["predicted_verdict"] in ABSTENTION_LABELS):
        raise ValueError(f"Line {line_number} predicted_abstention conflicts with predicted_verdict.")
    latency = row.get("latency_ms")
    if latency is not None and (
        isinstance(latency, bool)
        or not isinstance(latency, (int, float))
        or not math.isfinite(latency)
        or latency < 0
    ):
        raise ValueError(f"Line {line_number} latency_ms must be a finite non-negative number.")
    for key in ("expected_temporal_consistent", "predicted_temporal_consistent"):
        if key in row and row[key] is not None and not isinstance(row[key], bool):
            raise ValueError(f"Line {line_number} field {key} must be boolean or null.")


def _f1_for_label(rows: list[dict], label: str) -> float | None:
    actual = [row["expected_verdict"] for row in rows]
    predicted = [row["predicted_verdict"] for row in rows]
    tp = sum(expected == label and predicted_value == label for expected, predicted_value in zip(actual, predicted, strict=True))
    fp = sum(expected != label and predicted_value == label for expected, predicted_value in zip(actual, predicted, strict=True))
    fn = sum(expected == label and predicted_value != label for expected, predicted_value in zip(actual, predicted, strict=True))
    if tp + fp + fn == 0:
        return 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def evaluate_news_rows(rows: list[dict]) -> dict:
    f1_by_label = {label: _f1_for_label(rows, label) for label in LABELS}
    all_f1 = list(f1_by_label.values())
    confusion = {
        expected: {
            predicted: sum(
                row["expected_verdict"] == expected and row["predicted_verdict"] == predicted
                for row in rows
            )
            for predicted in LABELS
        }
        for expected in LABELS
    }
    unsupported_rows = [row for row in rows if row["expected_verdict"] != "supported"]
    false_supports = sum(row["predicted_verdict"] == "supported" for row in unsupported_rows)
    recall_rows = [row for row in rows if row["relevant_source_ids"]]
    recall_at_5 = [
        len(set(row["relevant_source_ids"]) & set(row["retrieved_source_ids"][:5]))
        / len(set(row["relevant_source_ids"]))
        for row in recall_rows
    ]
    citation_pairs = [
        (citation, set(row["valid_citation_source_ids"]))
        for row in rows for citation in row["cited_source_ids"]
    ]
    temporal_rows = [
        row for row in rows
        if row.get("expected_temporal_consistent") is not None
        and row.get("predicted_temporal_consistent") is not None
    ]
    expected_abstentions = [row for row in rows if row["expected_abstention"]]
    latency = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]

    def mean(values: list[float]) -> float | None:
        return round(statistics.mean(values), 6) if values else None

    def p95(values: list[float]) -> float | None:
        if not values:
            return None
        ordered = sorted(values)
        return round(ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)], 3)

    per_category = {}
    for category in CATEGORIES:
        category_rows = [row for row in rows if row["category"] == category]
        per_category[category] = {
            "count": len(category_rows),
            "macro_f1": (
                round(mean([score for score in (
                    _f1_for_label(category_rows, label) for label in LABELS
                ) if score is not None]) or 0.0, 6)
                if category_rows else None
            ),
        }
    return {
        "record_count": len(rows),
        "category_counts": per_category,
        "classification": {
            "labels": list(LABELS),
            "macro_f1": round(mean(all_f1) or 0.0, 6),
            "f1_by_label": f1_by_label,
            "confusion_matrix_expected_rows_predicted_columns": confusion,
            "false_positive_rate_for_supported": (
                round(false_supports / len(unsupported_rows), 6) if unsupported_rows else None
            ),
        },
        "evidence_retrieval_recall_at_5": mean(recall_at_5),
        "citation_accuracy": (
            round(sum(citation in valid_ids for citation, valid_ids in citation_pairs) / len(citation_pairs), 6)
            if citation_pairs else None
        ),
        "temporal_consistency_accuracy": (
            round(sum(
                row["expected_temporal_consistent"] == row["predicted_temporal_consistent"]
                for row in temporal_rows
            ) / len(temporal_rows), 6)
            if temporal_rows else None
        ),
        "abstention": {
            "rate": round(sum(row["predicted_abstention"] for row in rows) / len(rows), 6),
            "correct_rate_when_expected": (
                round(sum(row["predicted_abstention"] for row in expected_abstentions) / len(expected_abstentions), 6)
                if expected_abstentions else None
            ),
            "false_abstention_rate_when_not_expected": (
                round(sum(row["predicted_abstention"] for row in rows if not row["expected_abstention"])
                      / sum(not row["expected_abstention"] for row in rows), 6)
                if any(not row["expected_abstention"] for row in rows) else None
            ),
            "label_consistency_violations": sum(
                row["predicted_abstention"] != (row["predicted_verdict"] in ABSTENTION_LABELS)
                for row in rows
            ),
        },
        "response_latency_ms": {"mean": mean(latency), "p95": p95(latency)},
        "warning": "Metrics apply only to the independently reviewed records supplied; they are not source-authenticity guarantees.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate an independently reviewed defence-news JSONL collection.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = evaluate_news_rows(_read_rows(args.dataset))
    except ValueError as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered + "\n", encoding="utf-8")
        except OSError as error:
            print(f"Could not write evaluation report: {error}", file=sys.stderr)
            return 2
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
