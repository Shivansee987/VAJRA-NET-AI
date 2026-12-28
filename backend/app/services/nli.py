import logging
from collections.abc import Sequence
from typing import Any

from app.config import get_settings
from app.services.model_paths import resolve_model_path


_nli_tokenizer = None
_nli_model = None
_nli_labels: dict[int, str] = {}
_nli_error: str | None = None
_nli_inference_error: str | None = None
logger = logging.getLogger(__name__)


def _load_nli_model() -> bool:
    global _nli_tokenizer, _nli_model, _nli_labels, _nli_error
    if _nli_model is not None:
        return True
    if _nli_error is not None:
        return False
    settings = get_settings()
    try:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        _nli_tokenizer = AutoTokenizer.from_pretrained(
            resolve_model_path(settings.nli_model_name),
            local_files_only=settings.ai_models_local_only,
        )
        _nli_model = AutoModelForSequenceClassification.from_pretrained(
            resolve_model_path(settings.nli_model_name),
            local_files_only=settings.ai_models_local_only,
        )
        _nli_model.eval()
        _nli_labels = {int(index): str(label).casefold() for index, label in _nli_model.config.id2label.items()}
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
        _nli_error = f"{type(error).__name__}: {error}"
        logger.exception("Could not load NLI model %s", settings.nli_model_name)
        return False
    return True


def _classify_scores(
    scores: Sequence[float], labels: dict[int, str], minimum_confidence: float
) -> dict[str, Any]:
    roles: dict[int, str] = {}
    for index, label in labels.items():
        normalized = label.casefold().replace("_", "").replace("-", "")
        if "entail" in normalized:
            roles[index] = "supported"
        elif "contrad" in normalized:
            roles[index] = "contradicted"
    neutral_index = next(
        (
            index
            for index, label in labels.items()
            if "neutral" in label.casefold()
        ),
        None,
    )
    best_index = max(range(len(scores)), key=lambda index: scores[index])
    confidence = float(scores[best_index])
    decision = "insufficient" if best_index == neutral_index else roles.get(best_index, "insufficient")
    if confidence < minimum_confidence:
        decision = "insufficient"
    return {
        "label": decision,
        "confidence": confidence,
        "model": get_settings().nli_model_name,
        "method": "pretrained_nli",
    }


def classify_pairs(pairs: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
    global _nli_inference_error
    if not pairs:
        return []
    if not _load_nli_model():
        return [
            {
                "label": "insufficient",
                "confidence": None,
                "model": get_settings().nli_model_name,
                "method": "unavailable",
            }
            for _ in pairs
        ]

    try:
        import torch

        premises, hypotheses = zip(*pairs)
        inputs = _nli_tokenizer(
            list(premises), list(hypotheses), padding=True, truncation=True, return_tensors="pt"
        )
        with torch.inference_mode():
            logits = _nli_model(**inputs).logits
            scores = torch.softmax(logits, dim=-1).cpu().tolist()
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
        _nli_inference_error = f"{type(error).__name__}: {error}"
        logger.exception("NLI inference failed for model %s", get_settings().nli_model_name)
        return [
            {
                "label": "insufficient",
                "confidence": None,
                "model": get_settings().nli_model_name,
                "method": "inference_error",
                "error_type": type(error).__name__,
            }
            for _ in pairs
        ]
    threshold = get_settings().nli_min_confidence
    return [_classify_scores(row, _nli_labels, threshold) for row in scores]


def nli_status() -> dict[str, str | float]:
    if _nli_inference_error is not None:
        status = "unavailable"
    elif _nli_model is not None:
        status = "loaded"
    elif _nli_error is not None:
        status = "unavailable"
    else:
        status = "not_loaded"
    settings = get_settings()
    result: dict[str, str | float] = {
        "status": status,
        "model": settings.nli_model_name,
        "confidence_threshold": settings.nli_min_confidence,
    }
    error = _nli_inference_error or _nli_error
    if error:
        result["error_type"] = error.split(":", 1)[0]
    return result


def reset_nli_model_for_tests() -> None:
    global _nli_tokenizer, _nli_model, _nli_labels, _nli_error, _nli_inference_error
    _nli_tokenizer = None
    _nli_model = None
    _nli_labels = {}
    _nli_error = None
    _nli_inference_error = None
