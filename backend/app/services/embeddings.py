import hashlib
import logging
import math
import re
from collections import OrderedDict
from collections.abc import Sequence
from threading import Lock

from app.config import get_settings
from app.models import EMBEDDING_DIMENSIONS
from app.services.model_paths import resolve_model_path


_sentence_model = None
_sentence_model_error: str | None = None
_sentence_inference_error: str | None = None
_model_lock = Lock()
_cache_lock = Lock()
_EMBEDDING_CACHE_MAX = 2048
_embedding_cache: OrderedDict[str, tuple[str, list[float]]] = OrderedDict()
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
    with _model_lock:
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


def _backend_cache_tag() -> str:
    return "semantic" if _load_sentence_model() is not None else "lexical"


def embed_cached_documents(
    items: Sequence[tuple[str, str]],
    *,
    embed_fn=None,
) -> list[list[float]]:
    """Embed public approved documents while reusing cached vectors keyed by content hash.

    Only pass stable identifiers for approved public content (never arbitrary private queries).
    """
    if not items:
        return []
    if embed_fn is not None and embed_fn is not embed_texts:
        return embed_fn([text for _, text in items])
    tag = _backend_cache_tag()
    results: list[list[float] | None] = [None] * len(items)
    missing_indices: dict[str, list[int]] = {}
    missing_texts: dict[str, str] = {}

    with _cache_lock:
        for index, (cache_key, text) in enumerate(items):
            cached = _embedding_cache.get(cache_key)
            if cached is not None and cached[0] == tag:
                _embedding_cache.move_to_end(cache_key)
                results[index] = cached[1]
            else:
                if cache_key not in missing_indices:
                    missing_indices[cache_key] = []
                    missing_texts[cache_key] = text
                missing_indices[cache_key].append(index)

    if missing_texts:
        keys = list(missing_texts.keys())
        vectors = embed_texts([missing_texts[key] for key in keys])
        with _cache_lock:
            for key, vector in zip(keys, vectors, strict=True):
                _embedding_cache[key] = (tag, vector)
                _embedding_cache.move_to_end(key)
                while len(_embedding_cache) > _EMBEDDING_CACHE_MAX:
                    _embedding_cache.popitem(last=False)
                for index in missing_indices[key]:
                    results[index] = vector

    return [vector for vector in results if vector is not None]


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
    with _model_lock:
        _sentence_model = None
        _sentence_model_error = None
        _sentence_inference_error = None
    with _cache_lock:
        _embedding_cache.clear()
