import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit, urlunsplit

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

from app.config import get_settings
from app.services.url_risk import FEATURE_NAMES, MODEL_FORMAT_VERSION, url_feature_vector


def _dedup_key(raw_url: str) -> str:
    value = raw_url.strip()
    candidate = value if "://" in value else f"https://{value}"
    parsed = urlsplit(candidate)
    hostname = (parsed.hostname or "").encode("idna").decode("ascii").casefold()
    try:
        port = parsed.port
    except ValueError as error:
        raise ValueError(f"Dataset contains an invalid URL port: {raw_url!r}") from error
    netloc = hostname if port is None else f"{hostname}:{port}"
    normalized_query = "&".join(
        f"{key}={value}" for key, value in sorted(parse_qsl(parsed.query, keep_blank_values=True))
    )
    return urlunsplit((parsed.scheme.casefold(), netloc, parsed.path or "/", normalized_query, ""))


def _load_rows(path: Path, phishing_label: str) -> tuple[list[dict], int, int, int]:
    records_by_key = {}
    conflicting_duplicates = set()
    duplicate_rows_removed = 0
    duplicate_label_conflicts = 0
    invalid_rows = 0
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")
        columns = {name.casefold(): name for name in reader.fieldnames}
        if "url" not in columns or "label" not in columns:
            raise ValueError("CSV must include URL and label columns.")
        for row in reader:
            raw_url = (row.get(columns["url"]) or "").strip()
            raw_label = (row.get(columns["label"]) or "").strip()
            if not raw_url or raw_label not in {"0", "1"}:
                invalid_rows += 1
                continue
            try:
                dedup_key = _dedup_key(raw_url)
            except (UnicodeError, ValueError):
                invalid_rows += 1
                continue
            label = int(raw_label == phishing_label)
            if dedup_key in conflicting_duplicates:
                duplicate_rows_removed += 1
                continue
            previous = records_by_key.get(dedup_key)
            if previous is not None:
                duplicate_rows_removed += 1
                if previous["label"] != label:
                    records_by_key.pop(dedup_key)
                    conflicting_duplicates.add(dedup_key)
                    duplicate_label_conflicts += 1
                continue
            features = url_feature_vector(raw_url)
            if features is None:
                invalid_rows += 1
                continue
            feature_values, host = features
            records_by_key[dedup_key] = {
                "features": [float(feature_values[name]) for name in FEATURE_NAMES],
                "host": host,
                "label": label,
            }
    return list(records_by_key.values()), invalid_rows, duplicate_rows_removed, duplicate_label_conflicts


def train(
    dataset_path: Path,
    *,
    dataset_name: str,
    dataset_source: str,
    phishing_label: str,
    model_path: Path,
    report_path: Path,
) -> dict:
    if phishing_label not in {"0", "1"}:
        raise ValueError("phishing_label must be '0' or '1'.")
    if not dataset_name.strip() or not dataset_source.startswith("https://"):
        raise ValueError("Provide the dataset name and an HTTPS provenance URL.")
    records, invalid_rows, duplicates_removed, duplicate_conflicts = _load_rows(
        dataset_path, phishing_label
    )
    if len(records) < 20:
        raise ValueError(f"At least 20 unique valid URL records are required; found {len(records)}.")
    labels = np.asarray([record["label"] for record in records], dtype=np.int64)
    groups = np.asarray([record["host"] for record in records], dtype=object)
    if len(set(labels.tolist())) != 2 or len(set(groups.tolist())) < 2:
        raise ValueError("The dataset must contain both classes and at least two distinct hosts.")
    matrix = np.asarray([record["features"] for record in records], dtype=np.float64)
    split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_indices, test_indices = next(split.split(matrix, labels, groups))
    train_labels = labels[train_indices]
    test_labels = labels[test_indices]
    if len(set(train_labels.tolist())) != 2 or len(set(test_labels.tolist())) != 2:
        raise ValueError("The host-grouped split must contain both classes in train and test.")

    scaler = StandardScaler()
    train_matrix = scaler.fit_transform(matrix[train_indices])
    test_matrix = scaler.transform(matrix[test_indices])
    classifier = LogisticRegression(
        class_weight="balanced",
        max_iter=1000,
        random_state=42,
        solver="lbfgs",
    )
    classifier.fit(train_matrix, train_labels)
    predicted = classifier.predict(test_matrix)
    matrix_counts = confusion_matrix(test_labels, predicted, labels=[0, 1])
    metrics = {
        "test_count": int(len(test_indices)),
        "phishing_precision": float(precision_score(test_labels, predicted, pos_label=1, zero_division=0)),
        "phishing_recall": float(recall_score(test_labels, predicted, pos_label=1, zero_division=0)),
        "phishing_f1": float(f1_score(test_labels, predicted, pos_label=1, zero_division=0)),
        "macro_f1": float(f1_score(test_labels, predicted, average="macro", zero_division=0)),
        "accuracy": float(accuracy_score(test_labels, predicted)),
        "confusion_matrix": {
            "labels": ["legitimate", "phishing"],
            "rows_actual_columns_predicted": matrix_counts.tolist(),
        },
        "host_overlap_train_test": len(
            set(groups[train_indices]).intersection(set(groups[test_indices]))
        ),
    }
    dataset_sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    model_data = {
        "format_version": MODEL_FORMAT_VERSION,
        "model_name": "LogisticRegression",
        "feature_names": list(FEATURE_NAMES),
        "means": scaler.mean_.tolist(),
        "scales": scaler.scale_.tolist(),
        "coefficients": classifier.coef_[0].tolist(),
        "intercept": float(classifier.intercept_[0]),
        "dataset_name": dataset_name,
        "dataset_source": dataset_source,
        "dataset_sha256": dataset_sha256,
        "phishing_label_in_source": phishing_label,
        "training_records": int(len(train_indices)),
        "test_records": int(len(test_indices)),
        "test_metrics": metrics,
        "confidence_calibrated": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    evaluation = {
        "dataset_name": dataset_name,
        "dataset_source": dataset_source,
        "dataset_sha256": dataset_sha256,
        "row_count_after_deduplication": len(records),
        "invalid_rows_skipped": invalid_rows,
        "duplicate_rows_removed": duplicates_removed,
        "conflicting_duplicate_url_groups_removed": duplicate_conflicts,
        "split": {
            "method": "GroupShuffleSplit by normalized hostname",
            "test_size": 0.2,
            "random_state": 42,
            "duplicate_urls_removed_before_split": duplicates_removed,
            "conflicting_duplicate_groups_removed": duplicate_conflicts,
            "host_overlap_train_test": metrics["host_overlap_train_test"],
        },
        "model": model_data["model_name"],
        "feature_names": list(FEATURE_NAMES),
        "metrics": metrics,
        "limitations": [
            "The dataset's original labels and collection process are inherited; results are not specific to defence recruitment sites.",
            "Host-grouping prevents the same normalized hostname from crossing train/test, but distinct subdomains may still share an owner.",
            "Logistic-regression scores are not calibrated probabilities and must not be presented as confidence.",
            "URL-only features cannot determine page behavior, domain ownership, or whether a site is safe.",
        ],
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(json.dumps(model_data, indent=2), encoding="utf-8")
    report_path.write_text(json.dumps(evaluation, indent=2), encoding="utf-8")
    return evaluation


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train an URL-only logistic regression from a locally supplied labeled CSV."
    )
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--dataset-source", required=True)
    parser.add_argument("--phishing-label", default="0")
    parser.add_argument("--model-output", type=Path, default=get_settings().url_risk_model_path)
    parser.add_argument(
        "--report-output",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "evaluation"
        / "results"
        / "url-risk-evaluation.json",
    )
    args = parser.parse_args()
    try:
        result = train(
            args.dataset,
            dataset_name=args.dataset_name,
            dataset_source=args.dataset_source,
            phishing_label=args.phishing_label,
            model_path=args.model_output,
            report_path=args.report_output,
        )
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        print(f"Training failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
