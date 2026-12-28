import json

from app.config import get_settings
from app.services.url_risk import FEATURE_NAMES, MODEL_FORMAT_VERSION, analyze_url, url_classifier_status


def test_url_analysis_is_offline_and_does_not_store_sensitive_url_parts(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "url_risk_model_path",
        tmp_path / "model-not-trained.json",
    )
    report = analyze_url("http://user:secret@192.0.2.1/login?token=private")
    assert report["risk_category"] == "High Risk"
    assert {item["code"] for item in report["indicators"]} >= {
        "ip_host",
        "embedded_credentials",
        "non_https",
        "sensitive_action_words",
    }
    assert "secret" not in report["url_display"]
    assert "private" not in report["url_display"]
    assert report["classifier"]["status"] == "unavailable"
    assert "No DNS lookup" in report["explanation"]


def test_low_observed_risk_is_not_called_safe(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "url_risk_model_path",
        tmp_path / "model-not-trained.json",
    )
    report = analyze_url("https://example.org/recruitment/apply?session=redacted")
    assert report["risk_category"] == "Low Observed Risk"
    assert "session=redacted" not in report["url_display"]
    assert any("not a safety" in item.lower() for item in report["recommendations"])
    assert report["disclaimer"].startswith("Risk categories reflect observable URL features only")


def test_invalid_or_non_web_schemes_return_insufficient_information():
    report = analyze_url("javascript:alert(1)")
    assert report["risk_category"] == "Insufficient Information"
    assert report["domain"] is None
    assert "No network request was made" in report["explanation"]


def test_idn_host_is_reported_as_punycode_and_possible_mixed_script(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "url_risk_model_path",
        tmp_path / "model-not-trained.json",
    )
    report = analyze_url("https://раypal.example/apply")
    assert report["unicode_domain"] is not None
    codes = {item["code"] for item in report["indicators"]}
    assert "punycode" in codes
    assert "mixed_script" in codes


def test_model_status_is_explicit_when_no_local_training_artifact_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(
        get_settings(),
        "url_risk_model_path",
        tmp_path / "not-present.json",
    )
    assert url_classifier_status()["status"] == "unavailable"


def test_local_json_classifier_artifact_runs_and_marks_raw_score_uncalibrated(tmp_path, monkeypatch):
    artifact = tmp_path / "url-model.json"
    artifact.write_text(json.dumps({
        "format_version": MODEL_FORMAT_VERSION,
        "model_name": "LogisticRegression",
        "feature_names": list(FEATURE_NAMES),
        "means": [0.0] * len(FEATURE_NAMES),
        "scales": [1.0] * len(FEATURE_NAMES),
        "coefficients": [0.0] * len(FEATURE_NAMES),
        "intercept": 0.1,
        "dataset_name": "Synthetic unit fixture",
        "dataset_source": "https://example.org/dataset",
        "dataset_sha256": "0" * 64,
        "test_metrics": {},
    }), encoding="utf-8")
    monkeypatch.setattr(get_settings(), "url_risk_model_path", artifact)

    report = analyze_url("https://example.org/apply")
    assert report["classifier"]["status"] == "loaded"
    assert report["classifier"]["prediction"] == "phishing"
    assert report["classifier"]["score"] == 0.524979
    assert report["classifier"]["score_calibrated"] is False
    assert report["risk_category"] == "Low Observed Risk"
