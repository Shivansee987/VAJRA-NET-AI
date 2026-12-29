import hashlib
import logging
from collections import OrderedDict
from collections.abc import Sequence
from threading import Lock
from typing import Any

from app.config import get_settings
from app.services.model_paths import resolve_model_path


_nli_tokenizer = None
_nli_model = None
_nli_labels: dict[int, str] = {}
_nli_error: str | None = None
_nli_inference_error: str | None = None
_nli_lock = Lock()
_nli_cache_lock = Lock()
_NLI_CACHE_MAX = 1024
_nli_result_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
logger = logging.getLogger(__name__)


def _pair_cache_key(premise: str, hypothesis: str, model_name: str, threshold: float) -> str:
    payload = f"{model_name}\0{threshold:.6f}\0{premise}\0{hypothesis}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _load_nli_model() -> bool:
    global _nli_tokenizer, _nli_model, _nli_labels, _nli_error
    if _nli_model is not None:
        return True
    if _nli_error is not None:
        return False
    with _nli_lock:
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

    settings = get_settings()
    threshold = settings.nli_min_confidence
    model_name = settings.nli_model_name

    # Reuse hashed cache entries (no raw claim text stored) and deduplicate uncached pairs.
    resolved_results: list[dict[str, Any] | None] = [None] * len(pairs)
    unique_pairs: list[tuple[str, str]] = []
    unique_keys: list[str] = []
    key_to_unique: dict[str, int] = {}
    uncached_positions: list[tuple[int, int]] = []

    with _nli_cache_lock:
        for index, (premise, hypothesis) in enumerate(pairs):
            cache_key = _pair_cache_key(premise, hypothesis, model_name, threshold)
            cached = _nli_result_cache.get(cache_key)
            if cached is not None:
                _nli_result_cache.move_to_end(cache_key)
                resolved_results[index] = dict(cached)
            else:
                unique_index = key_to_unique.get(cache_key)
                if unique_index is None:
                    unique_index = len(unique_pairs)
                    key_to_unique[cache_key] = unique_index
                    unique_pairs.append((premise, hypothesis))
                    unique_keys.append(cache_key)
                uncached_positions.append((index, unique_index))

    if unique_pairs:
        try:
            import torch

            premises, hypotheses = zip(*unique_pairs)
            inputs = _nli_tokenizer(
                list(premises), list(hypotheses), padding=True, truncation=True, return_tensors="pt"
            )
            with torch.inference_mode():
                logits = _nli_model(**inputs).logits
                scores = torch.softmax(logits, dim=-1).cpu().tolist()
        except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
            _nli_inference_error = f"{type(error).__name__}: {error}"
            logger.exception("NLI inference failed for model %s", model_name)
            return [
                {
                    "label": "insufficient",
                    "confidence": None,
                    "model": model_name,
                    "method": "inference_error",
                    "error_type": type(error).__name__,
                }
                for _ in pairs
            ]
        unique_results = [_classify_scores(row, _nli_labels, threshold) for row in scores]
        with _nli_cache_lock:
            for cache_key, result in zip(unique_keys, unique_results, strict=True):
                _nli_result_cache[cache_key] = dict(result)
                _nli_result_cache.move_to_end(cache_key)
                while len(_nli_result_cache) > _NLI_CACHE_MAX:
                    _nli_result_cache.popitem(last=False)
        for index, unique_index in uncached_positions:
            resolved_results[index] = dict(unique_results[unique_index])

    return [result for result in resolved_results if result is not None]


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
    with _nli_lock:
        _nli_tokenizer = None
        _nli_model = None
        _nli_labels = {}
        _nli_error = None
        _nli_inference_error = None
    with _nli_cache_lock:
        _nli_result_cache.clear()
