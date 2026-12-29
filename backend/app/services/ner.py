import logging
from threading import Lock
from typing import Any

from app.config import get_settings
from app.services.model_paths import resolve_model_path


_ner_pipeline = None
_ner_error: str | None = None
_ner_inference_error: str | None = None
_ner_lock = Lock()
logger = logging.getLogger(__name__)


def _load_ner_pipeline():
    global _ner_pipeline, _ner_error
    if _ner_pipeline is not None:
        return _ner_pipeline
    if _ner_error is not None:
        return None
    with _ner_lock:
        if _ner_pipeline is not None:
            return _ner_pipeline
        if _ner_error is not None:
            return None
        settings = get_settings()
        try:
            from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline

            tokenizer = AutoTokenizer.from_pretrained(
                resolve_model_path(settings.ner_model_name),
                local_files_only=settings.ai_models_local_only,
            )
            model = AutoModelForTokenClassification.from_pretrained(
                resolve_model_path(settings.ner_model_name),
                local_files_only=settings.ai_models_local_only,
            )
            _ner_pipeline = pipeline(
                "token-classification",
                model=model,
                tokenizer=tokenizer,
                aggregation_strategy="simple",
                stride=64,
                device=-1,
            )
        except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
            _ner_error = f"{type(error).__name__}: {error}"
            logger.exception("Could not load NER model %s", settings.ner_model_name)
        return _ner_pipeline


def extract_named_entities(text: str) -> list[dict[str, Any]]:
    global _ner_inference_error
    ner = _load_ner_pipeline()
    if ner is None:
        return []
    try:
        results = ner(text[:20_000])
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        _ner_inference_error = f"{type(error).__name__}: {error}"
        logger.exception("NER inference failed for model %s", get_settings().ner_model_name)
        return []
    return [
        {
            "text": str(result["word"]).strip(),
            "entity": str(result["entity_group"]),
            "score": float(result["score"]),
            "score_calibrated": False,
            "method": "pretrained NER token-classification score",
            "used_for_verdict": False,
        }
        for result in results
        if result.get("word") and result.get("entity_group")
    ]


def ner_status() -> dict[str, str]:
    if _ner_inference_error is not None or _ner_error is not None:
        status = "unavailable"
    elif _ner_pipeline is not None:
        status = "loaded"
    else:
        status = "not_loaded"
    result = {"status": status, "model": get_settings().ner_model_name}
    error = _ner_inference_error or _ner_error
    if error:
        result["error_type"] = error.split(":", 1)[0]
    return result
