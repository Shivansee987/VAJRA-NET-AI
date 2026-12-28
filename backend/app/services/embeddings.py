import hashlib
import logging
import math
import re
from collections.abc import Sequence

from app.config import get_settings
from app.models import EMBEDDING_DIMENSIONS
from app.services.model_paths import resolve_model_path


_sentence_model = None
_sentence_model_error: str | None = None
_sentence_inference_error: str | None = None
logger = logging.getLogger(__name__)


class EmbeddingError(ValueError):
    pass


def _lexical_vector(text: str) -> list[float]:
    tokens = re.findall(r"[\w]+", text.casefold(), flags=re.UNICODE)
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for size in (1, 2, 3):
        for offset in range(max(0, len(tokens) - size + 1)):
            feature = " ".join(tokens[offset : offset + size]).encode("utf-8")
            digest = hashlib.blake2b(feature, digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % EMBEDDING_DIMENSIONS
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm else vector


def _load_sentence_model():
    global _sentence_model, _sentence_model_error
    if _sentence_model is not None:
        return _sentence_model
    if _sentence_model_error is not None:
        return None
    settings = get_settings()
    try:
        from sentence_transformers import SentenceTransformer

        _sentence_model = SentenceTransformer(
            resolve_model_path(settings.embedding_model_name),
            local_files_only=settings.ai_models_local_only,
            device="cpu",
        )
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
        _sentence_model_error = f"{type(error).__name__}: {error}"
        logger.exception("Could not load embedding model %s", settings.embedding_model_name)
    return _sentence_model


def embed_texts(texts: Sequence[str]) -> list[list[float]]:
    global _sentence_inference_error
    if not texts:
        return []
    model = _load_sentence_model()
    if model is None:
        return [_lexical_vector(text) for text in texts]

    try:
        encoded = model.encode(list(texts), normalize_embeddings=True, convert_to_numpy=True)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        _sentence_inference_error = f"{type(error).__name__}: {error}"
        logger.exception("Embedding inference failed for model %s", get_settings().embedding_model_name)
        raise EmbeddingError(
            "Semantic embedding inference failed; the request was not ranked with mixed vector types."
        ) from error
    vectors = encoded.tolist()
    if any(len(vector) != EMBEDDING_DIMENSIONS for vector in vectors):
        raise EmbeddingError(
            f"Embedding model must produce {EMBEDDING_DIMENSIONS}-dimension vectors."
        )
    return [[float(value) for value in vector] for vector in vectors]


def embedding_status() -> dict[str, str | int]:
    if _sentence_inference_error is not None:
        return {
            "status": "unavailable",
            "implementation": "Sentence Transformers inference failed; restart after resolving the model error",
            "model": get_settings().embedding_model_name,
            "dimensions": EMBEDDING_DIMENSIONS,
            "error_type": _sentence_inference_error.split(":", 1)[0],
        }
    if _sentence_model is not None:
        return {
            "status": "loaded",
            "implementation": "sentence-transformers",
            "model": get_settings().embedding_model_name,
            "dimensions": EMBEDDING_DIMENSIONS,
        }
    if _sentence_model_error is not None:
        return {
            "status": "lexical_fallback",
            "implementation": "hashed word and phrase vectors; not contextual semantics",
            "model": get_settings().embedding_model_name,
            "dimensions": EMBEDDING_DIMENSIONS,
            "error_type": _sentence_model_error.split(":", 1)[0],
        }
    return {
        "status": "not_loaded",
        "implementation": "Sentence Transformers loads from local model cache on first use; otherwise lexical fallback",
        "model": get_settings().embedding_model_name,
        "dimensions": EMBEDDING_DIMENSIONS,
    }


def reset_embedding_model_for_tests() -> None:
    global _sentence_model, _sentence_model_error, _sentence_inference_error
    _sentence_model = None
    _sentence_model_error = None
    _sentence_inference_error = None
