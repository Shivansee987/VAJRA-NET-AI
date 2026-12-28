import json
import logging
import math
import re
import unicodedata
from difflib import SequenceMatcher
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from app.config import get_settings


logger = logging.getLogger(__name__)
MODEL_FORMAT_VERSION = 1
FEATURE_NAMES = (
    "url_length",
    "host_length",
    "subdomain_count",
    "is_ip_host",
    "has_credentials",
    "is_https",
    "uses_nonstandard_port",
    "has_punycode",
    "mixed_script",
    "special_char_count",
    "digit_ratio",
    "has_fragment",
    "suspicious_keyword_count",
    "near_match_count",
    "long_query",
    "hyphen_count",
)
DEFENCE_TERMS = ("indianarmy", "indiannavy", "indianairforce", "joinindianarmy", "agniveer", "upsc")
RECRUITMENT_TERMS = ("recruit", "vacancy", "apply", "agniveer", "army", "navy", "airforce", "defence")
SENSITIVE_TERMS = ("login", "verify", "payment", "password", "fee", "credential", "update", "official")


def _invalid_result() -> dict:
    return {
        "url_display": "Input could not be parsed",
        "domain": None,
        "risk_category": "Insufficient Information",
        "risk_score": None,
        "indicators": [],
        "features": {},
        "classifier": {
            "status": "not_run",
            "prediction": None,
            "score": None,
            "score_calibrated": False,
        },
        "classifier_status": url_classifier_status(),
        "explanation": "The input is not a supported HTTP or HTTPS URL. No network request was made.",
        "recommendations": ["Enter a syntactically valid public URL; this analyzer does not visit it."],
        "disclaimer": "URL signals are heuristic indicators, not a determination of ownership, legitimacy, or safety.",
    }


def _host_is_ip(hostname: str) -> bool:
    try:
        ip_address(hostname)
        return True
    except ValueError:
        return False


def _mixed_script(hostname: str) -> bool:
    scripts = {
        unicodedata.name(character, "").split(" ", 1)[0]
        for character in hostname
        if character.isalpha()
    }
    return len(scripts) > 1


def _near_match_count(hostname: str) -> int:
    labels = hostname.split(".")
    candidate_labels = [re.sub(r"[^a-z0-9]", "", label) for label in labels]
    matches = set()
    for candidate in candidate_labels:
        if len(candidate) < 6:
            continue
        for term in DEFENCE_TERMS:
            ratio = SequenceMatcher(None, candidate, term).ratio()
            if candidate != term and ratio >= 0.84:
                matches.add((candidate, term))
    return len(matches)


def _parse_url(raw_url: str):
    value = raw_url.strip()
    if not value or any(ord(character) < 32 or character.isspace() for character in value):
        return None
    explicit_scheme = re.match(r"^([a-z][a-z0-9+.-]*):", value, re.IGNORECASE)
    if explicit_scheme and "://" not in value:
        return None
    candidate = value if "://" in value else f"https://{value}"
    try:
        parsed = urlsplit(candidate)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme.casefold() not in {"http", "https"} or not hostname:
        return None
    hostname = hostname.rstrip(".").casefold()
    try:
        ascii_hostname = hostname.encode("idna").decode("ascii").casefold()
    except UnicodeError:
        return None
    if len(ascii_hostname) > 253 or not all(
        label and len(label) <= 63 for label in ascii_hostname.split(".")
    ):
        return None
    return candidate, parsed, hostname, ascii_hostname, port


def _url_features(raw_url: str, parsed, hostname: str, ascii_hostname: str, port: int | None) -> tuple[dict, list[dict], int]:
    is_ip = _host_is_ip(ascii_hostname)
    labels = hostname.split(".")
    subdomain_count = max(0, len(labels) - (1 if is_ip else 2))
    has_credentials = parsed.username is not None or parsed.password is not None
    has_punycode = "xn--" in ascii_hostname
    mixed_script = _mixed_script(hostname)
    full_url = raw_url.strip()
    lower_url = full_url.casefold()
    url_terms = sorted(set(term for term in RECRUITMENT_TERMS + SENSITIVE_TERMS if term in lower_url))
    near_match_count = _near_match_count(ascii_hostname)
    special_char_count = len(re.findall(r"[!$&'()*+,;=%@]", full_url))
    digit_ratio = sum(character.isdigit() for character in full_url) / max(1, len(full_url))
    default_port = 443 if parsed.scheme.casefold() == "https" else 80
    nonstandard_port = port is not None and port != default_port
    features = {
        "url_length": len(full_url),
        "host_length": len(ascii_hostname),
        "subdomain_count": subdomain_count,
        "is_ip_host": int(is_ip),
        "has_credentials": int(has_credentials),
        "is_https": int(parsed.scheme.casefold() == "https"),
        "uses_nonstandard_port": int(nonstandard_port),
        "has_punycode": int(has_punycode),
        "mixed_script": int(mixed_script),
        "special_char_count": special_char_count,
        "digit_ratio": round(digit_ratio, 6),
        "has_fragment": int(bool(parsed.fragment)),
        "suspicious_keyword_count": len(url_terms),
        "near_match_count": near_match_count,
        "long_query": int(len(parsed.query) > 160),
        "hyphen_count": ascii_hostname.count("-"),
    }
    indicators: list[dict] = []
    score = 0

    def add(code: str, label: str, detail: str, points: int = 0) -> None:
        nonlocal score
        indicators.append({"code": code, "label": label, "detail": detail, "risk_points": points})
        score += points

    if is_ip:
        add("ip_host", "IP-address host", "The host is a numeric IP address rather than a domain name.", 4)
    if has_credentials:
        add("embedded_credentials", "Credentials embedded in URL", "The URL contains user-info before the host.", 5)
    if has_punycode:
        add("punycode", "Punycode domain", "The hostname contains an IDN-encoded label; review the displayed domain carefully.", 3)
    if mixed_script:
        add("mixed_script", "Mixed-script hostname", "The Unicode hostname mixes writing systems, which can obscure lookalike characters.", 3)
    if not features["is_https"]:
        add("non_https", "No HTTPS scheme", "The submitted URL uses HTTP rather than HTTPS.", 1)
    if nonstandard_port:
        add("nonstandard_port", "Non-standard port", "The URL specifies an uncommon port; this is a context signal, not proof of abuse.", 1)
    if subdomain_count >= 4:
        add("deep_subdomain", "Deep subdomain chain", f"The hostname contains {subdomain_count} subdomain labels.", 2)
    elif subdomain_count >= 2:
        add("multiple_subdomains", "Multiple subdomains", f"The hostname contains {subdomain_count} subdomain labels.", 1)
    if len(full_url) > 250:
        add("very_long_url", "Very long URL", "The URL exceeds 250 characters.", 2)
    elif len(full_url) > 120:
        add("long_url", "Long URL", "The URL exceeds 120 characters.", 1)
    if special_char_count >= 8:
        add("special_characters", "Many special characters", f"The URL contains {special_char_count} selected punctuation characters.", 1)
    if features["hyphen_count"] >= 4:
        add("hyphenated_host", "Heavily hyphenated host", "The hostname contains four or more hyphens.", 1)
    if near_match_count:
        add("near_match", "Possible lookalike wording", "A domain label resembles a defence or public-service term; no official-domain list was used.", 3)
    if any(term in lower_url for term in SENSITIVE_TERMS):
        add("sensitive_action_words", "Sensitive action wording", "The URL contains login, verification, payment, credential, or urgency-related wording.", 1)
    if any(term in lower_url for term in RECRUITMENT_TERMS) and any(
        term in lower_url for term in ("login", "verify", "payment", "password", "fee", "credential")
    ):
        add("recruitment_credential_combo", "Recruitment and credential/payment wording", "Recruitment-related wording appears together with credential or payment language.", 2)
    if any(term in lower_url for term in RECRUITMENT_TERMS):
        add("recruitment_context", "Recruitment-related wording", "Recruitment keywords are present; this is common on both legitimate and deceptive sites and adds no risk points.")
    if features["is_https"]:
        add("https_present", "HTTPS scheme present", "Encryption in transit is present, but HTTPS does not establish site legitimacy.")
    return features, indicators, score


def _load_model() -> dict | None:
    model_path = get_settings().url_risk_model_path
    if not model_path.is_file():
        return None
    try:
        model = json.loads(model_path.read_text(encoding="utf-8"))
        if (
            model.get("format_version") != MODEL_FORMAT_VERSION
            or model.get("feature_names") != list(FEATURE_NAMES)
            or len(model.get("coefficients", [])) != len(FEATURE_NAMES)
            or len(model.get("means", [])) != len(FEATURE_NAMES)
            or len(model.get("scales", [])) != len(FEATURE_NAMES)
        ):
            raise ValueError("URL classifier artifact has an incompatible format.")
        return model
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as error:
        logger.exception("Could not load local URL risk model from %s", model_path)
        return {"load_error": type(error).__name__}


def url_classifier_status() -> dict:
    model = _load_model()
    if model is None:
        return {
            "status": "unavailable",
            "method": "explainable URL-feature rules",
            "reason": "No locally trained model artifact is configured; no training data or performance is fabricated.",
        }
    if model.get("load_error"):
        return {
            "status": "unavailable",
            "method": "explainable URL-feature rules",
            "error_type": model["load_error"],
        }
    return {
        "status": "loaded",
        "method": model.get("model_name", "logistic_regression"),
        "dataset_name": model.get("dataset_name"),
        "dataset_source": model.get("dataset_source"),
        "dataset_sha256": model.get("dataset_sha256"),
        "test_metrics": model.get("test_metrics"),
        "confidence_calibrated": False,
    }


def _classify_with_model(features: dict) -> dict:
    model = _load_model()
    if model is None or model.get("load_error"):
        return {"status": "unavailable", "prediction": None, "score": None, "score_calibrated": False}
    scaled = [
        (float(features[name]) - float(mean)) / float(scale)
        for name, mean, scale in zip(
            FEATURE_NAMES, model["means"], model["scales"], strict=True
        )
    ]
    logit = float(model["intercept"]) + sum(
        coefficient * value
        for coefficient, value in zip(model["coefficients"], scaled, strict=True)
    )
    probability = 1 / (1 + math.exp(-max(-60.0, min(60.0, logit))))
    return {
        "status": "loaded",
        "prediction": "phishing" if logit >= 0 else "legitimate",
        "score": round(probability, 6),
        "score_calibrated": False,
        "model": model.get("model_name", "logistic_regression"),
    }


def analyze_url(raw_url: str) -> dict:
    parsed_url = _parse_url(raw_url)
    if parsed_url is None:
        return _invalid_result()
    candidate, parsed, unicode_hostname, ascii_hostname, port = parsed_url
    features, indicators, score = _url_features(
        candidate, parsed, unicode_hostname, ascii_hostname, port
    )
    category = "High Risk" if score >= 7 else "Elevated Risk" if score >= 3 else "Low Observed Risk"
    display_host = ascii_hostname
    if unicode_hostname != ascii_hostname:
        display_host = f"{unicode_hostname} ({ascii_hostname})"
    url_display = f"{parsed.scheme.casefold()}://{display_host}"
    if parsed.path and parsed.path != "/":
        url_display += "/[path redacted]"
    if parsed.query:
        url_display += "?[query redacted]"
    if parsed.fragment:
        url_display += "#[fragment redacted]"
    recommendations = {
        "High Risk": [
            "Do not enter credentials, identity details, or payments on the page.",
            "Verify the recruitment notice through an independently located, curator-reviewed public source.",
        ],
        "Elevated Risk": [
            "Treat the URL cautiously and verify the host independently before sharing information.",
            "Do not use contact details or links supplied only by the submitted page.",
        ],
        "Low Observed Risk": [
            "Few configured URL indicators were observed; this is not a safety or legitimacy finding.",
            "Confirm the source independently before submitting sensitive information.",
        ],
    }[category]
    return {
        "url_display": url_display,
        "domain": ascii_hostname,
        "unicode_domain": unicode_hostname if unicode_hostname != ascii_hostname else None,
        "risk_category": category,
        "risk_score": score,
        "indicators": indicators,
        "features": features,
        "classifier": _classify_with_model(features),
        "classifier_status": url_classifier_status(),
        "explanation": (
            f"{len(indicators)} URL indicators were evaluated locally; the rule score is {score}. "
            "No DNS lookup, page visit, redirect, or external request was performed."
        ),
        "recommendations": recommendations,
        "disclaimer": "Risk categories reflect observable URL features only. A low observed risk does not mean a site is safe, official, or affiliated with any defence authority.",
    }


def url_feature_vector(raw_url: str) -> tuple[dict[str, int | float], str] | None:
    parsed_url = _parse_url(raw_url)
    if parsed_url is None:
        return None
    _, parsed, unicode_hostname, ascii_hostname, port = parsed_url
    features, _, _ = _url_features(
        raw_url.strip(), parsed, unicode_hostname, ascii_hostname, port
    )
    return features, ascii_hostname
