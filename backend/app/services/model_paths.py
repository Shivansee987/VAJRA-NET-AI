import json
from pathlib import Path

from app.config import get_settings


def cached_model_directory(model_id: str) -> Path | None:
    configured_path = Path(model_id).expanduser()
    if configured_path.is_dir():
        return configured_path

    cache_root = get_settings().model_cache_dir
    if not cache_root.is_dir():
        return None
    candidates = []
    for directory in cache_root.iterdir():
        manifest_path = directory / "vajra-model.json"
        if not directory.is_dir() or not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("model_id") == model_id:
            candidates.append((directory.stat().st_mtime, directory))
    return max(candidates, default=(0.0, None), key=lambda item: item[0])[1]


def resolve_model_path(model_id: str) -> str:
    path = cached_model_directory(model_id)
    if path is not None:
        return str(path)
    return model_id


def cached_model_revision(model_id: str) -> str | None:
    path = cached_model_directory(model_id)
    if path is None:
        return None
    manifest_path = path / "vajra-model.json"
    if not manifest_path.is_file():
        return None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return manifest.get("revision")
