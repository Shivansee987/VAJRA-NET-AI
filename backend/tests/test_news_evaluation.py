import json

import pytest

from scripts.evaluate_news import _read_rows, evaluate_news_rows


def _row(**overrides):
    row = {
        "record_id": "synthetic-fixture-1",
        "category": "synthetic_alteration",
        "expected_verdict": "contradicted",
        "predicted_verdict": "supported",
        "relevant_source_ids": ["approved-source-1"],
        "retrieved_source_ids": ["approved-source-1"],
        "cited_source_ids": ["approved-source-1"],
        "valid_citation_source_ids": ["approved-source-1"],
        "expected_abstention": False,
        "predicted_abstention": False,
        "expected_temporal_consistent": True,
        "predicted_temporal_consistent": True,
        "latency_ms": 14.5,
    }
    return {**row, **overrides}


def test_evaluation_computes_metrics_from_supplied_labels_only():
    report = evaluate_news_rows([_row()])
    assert report["record_count"] == 1
    assert report["category_counts"]["synthetic_alteration"]["count"] == 1
    assert report["classification"]["false_positive_rate_for_supported"] == 1.0
    assert report["evidence_retrieval_recall_at_5"] == 1.0
    assert report["citation_accuracy"] == 1.0
    assert report["temporal_consistency_accuracy"] == 1.0
    assert report["response_latency_ms"]["mean"] == 14.5
    assert "not source-authenticity guarantees" in report["warning"]


def test_macro_f1_includes_absent_labels_as_zero():
    row = _row(
        expected_verdict="supported",
        predicted_verdict="supported",
        expected_abstention=False,
        predicted_abstention=False,
    )
    report = evaluate_news_rows([row])
    assert report["classification"]["macro_f1"] == 0.25


def test_evaluation_does_not_treat_missing_relevance_as_zero_or_invent_scores():
    row = _row(
        relevant_source_ids=[],
        cited_source_ids=[],
        expected_temporal_consistent=None,
        predicted_temporal_consistent=None,
        latency_ms=None,
    )
    report = evaluate_news_rows([row])
    assert report["evidence_retrieval_recall_at_5"] is None
    assert report["citation_accuracy"] is None
    assert report["temporal_consistency_accuracy"] is None
    assert report["response_latency_ms"] == {"mean": None, "p95": None}


def test_jsonl_reader_rejects_empty_unlabeled_collection(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="contains no labeled records"):
        _read_rows(path)


def test_jsonl_reader_validates_categories_and_unique_ids(tmp_path):
    path = tmp_path / "collection.jsonl"
    path.write_text(
        json.dumps(_row()) + "\n" + json.dumps(_row(record_id="synthetic-fixture-1")) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unique non-empty"):
        _read_rows(path)
