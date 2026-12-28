import math
from statistics import mean
from typing import Any

from sklearn.metrics import accuracy_score, f1_score


NLI_LABELS = ("supported", "contradicted", "insufficient")


def _value_set(values: Any) -> set[str]:
    if values is None:
        return set()
    if isinstance(values, str):
        return {values.casefold().strip()} if values.strip() else set()
    if isinstance(values, list):
        return {str(value).casefold().strip() for value in values if str(value).strip()}
    raise ValueError("Field annotations must be strings or lists of strings.")


def _field_scores(records: list[dict]) -> dict[str, dict[str, float | int]]:
    fields = sorted({
        field
        for record in records
        for field in set(record.get("expected_fields", {})) | set(record.get("predicted_fields", {}))
    })
    results = {}
    for field in fields:
        true_positive = false_positive = false_negative = 0
        for record in records:
            expected = _value_set(record.get("expected_fields", {}).get(field))
            predicted = _value_set(record.get("predicted_fields", {}).get(field))
            true_positive += len(expected & predicted)
            false_positive += len(predicted - expected)
            false_negative += len(expected - predicted)
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
        recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        results[field] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
        }
    return results


def _nli_scores(records: list[dict]) -> dict[str, Any] | None:
    labeled = []
    for record in records:
        annotations = record.get("nli_evaluations", [record])
        labeled.extend(
            item for item in annotations
            if item.get("expected_nli_label") in NLI_LABELS
            and item.get("predicted_nli_label") in NLI_LABELS
        )
    if not labeled:
        return None
    expected = [record["expected_nli_label"] for record in labeled]
    predicted = [record["predicted_nli_label"] for record in labeled]
    confusion = {
        expected_label: {
            predicted_label: sum(
                record["expected_nli_label"] == expected_label
                and record["predicted_nli_label"] == predicted_label
                for record in labeled
            )
            for predicted_label in NLI_LABELS
        }
        for expected_label in NLI_LABELS
    }
    return {
        "sample_count": len(labeled),
        "accuracy": float(accuracy_score(expected, predicted)),
        "macro_f1": float(f1_score(expected, predicted, labels=NLI_LABELS, average="macro", zero_division=0)),
        "labels": list(NLI_LABELS),
        "confusion_matrix": confusion,
    }


def _end_to_end_scores(records: list[dict]) -> dict[str, Any] | None:
    labels = {
        "Supported by Official Evidence",
        "Discrepancy Detected",
        "Insufficient Evidence",
    }
    labeled = [
        record for record in records
        if record.get("expected_verdict") in labels
        and record.get("predicted_verdict") in labels
    ]
    if not labeled:
        return None
    negative_cases = [
        record for record in labeled
        if record["expected_verdict"] != "Supported by Official Evidence"
    ]
    false_supported = sum(
        record["predicted_verdict"] == "Supported by Official Evidence"
        for record in negative_cases
    )
    return {
        "sample_count": len(labeled),
        "correct_verdict_rate": sum(
            record["expected_verdict"] == record["predicted_verdict"] for record in labeled
        ) / len(labeled),
        "false_positive_rate": (
            false_supported / len(negative_cases) if negative_cases else None
        ),
        "false_positive_definition": (
            "Predicted Supported by Official Evidence when the labeled verdict is discrepancy or insufficient."
        ),
    }


def _retrieval_scores(records: list[dict], ks: tuple[int, ...]) -> dict[str, Any] | None:
    rows = [
        record for record in records
        if record.get("relevant_reference_ids")
    ]
    if not rows:
        return None
    recall_at_k = {}
    for k in ks:
        recalls = []
        for record in rows:
            relevant = set(record["relevant_reference_ids"])
            retrieved = record.get("retrieved_reference_ids", [])[:k]
            recalls.append(len(relevant & set(retrieved)) / len(relevant))
        recall_at_k[str(k)] = mean(recalls)
    reciprocal_ranks = []
    for record in rows:
        relevant = set(record["relevant_reference_ids"])
        first_rank = next(
            (rank for rank, reference_id in enumerate(record.get("retrieved_reference_ids", []), 1)
             if reference_id in relevant),
            None,
        )
        reciprocal_ranks.append(1 / first_rank if first_rank else 0.0)
    return {
        "sample_count": len(rows),
        "recall_at_k": recall_at_k,
        "mean_reciprocal_rank": mean(reciprocal_ranks),
    }


def evaluate_records(records: list[dict], ks: tuple[int, ...] = (1, 3, 5)) -> dict[str, Any]:
    if not records:
        raise ValueError("Evaluation requires labeled records; no results are fabricated for an empty dataset.")
    latencies = [
        float(record["latency_ms"])
        for record in records
        if isinstance(record.get("latency_ms"), (int, float))
        and math.isfinite(float(record["latency_ms"]))
        and float(record["latency_ms"]) >= 0
    ]
    sorted_latencies = sorted(latencies)
    percentile_95 = (
        sorted_latencies[max(0, math.ceil(len(sorted_latencies) * 0.95) - 1)]
        if sorted_latencies else None
    )
    field_metrics = _field_scores(records)
    return {
        "dataset_rows": len(records),
        "extraction": {
            "per_field": field_metrics,
            "macro_precision": mean([item["precision"] for item in field_metrics.values()])
            if field_metrics else None,
            "macro_recall": mean([item["recall"] for item in field_metrics.values()])
            if field_metrics else None,
            "macro_f1": mean([item["f1"] for item in field_metrics.values()])
            if field_metrics else None,
        },
        "nli": _nli_scores(records),
        "end_to_end": _end_to_end_scores(records),
        "retrieval": _retrieval_scores(records, ks),
        "response_time_ms": {
            "sample_count": len(latencies),
            "mean": mean(latencies) if latencies else None,
            "p95": percentile_95,
        },
        "warning": "Metrics describe only the supplied labeled dataset and are not real-world verification guarantees.",
    }
