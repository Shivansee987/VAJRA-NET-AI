import json
import sys
from pathlib import Path

import httpx
from huggingface_hub import HfApi, snapshot_download
from huggingface_hub.errors import HfHubHTTPError

from app.config import get_settings


def main() -> int:
    settings = get_settings()
    model_ids = (
        settings.embedding_model_name,
        settings.nli_model_name,
        settings.ner_model_name,
    )
    settings.model_cache_dir.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    failed = False
    for model_id in model_ids:
        try:
            revision = api.model_info(model_id).sha
            if not revision:
                raise ValueError(f"Hugging Face returned no commit revision for {model_id}.")
            model_path = settings.model_cache_dir / f"{model_id.replace('/', '--')}-{revision[:12]}"
            snapshot_path = snapshot_download(
                repo_id=model_id,
                revision=revision,
                local_dir=str(model_path),
                local_files_only=False,
                allow_patterns=("*.json", "*.txt", "*.model", "*.safetensors", "*.spm"),
            )
        except (
            HfHubHTTPError,
            OSError,
            RuntimeError,
            ValueError,
            httpx.HTTPError,
        ) as error:
            failed = True
            print(
                f"FAILED {model_id}: {type(error).__name__}: {error}",
                file=sys.stderr,
            )
            continue
        if not list(Path(snapshot_path).rglob("*.safetensors")):
            failed = True
            print(
                f"FAILED {model_id}: repository snapshot did not contain safe tensor weights.",
                file=sys.stderr,
            )
            continue
        manifest_path = model_path / "vajra-model.json"
        manifest_path.write_text(
            json.dumps({"model_id": model_id, "revision": revision}, indent=2),
            encoding="utf-8",
        )
        print(f"CACHED {model_id} revision={revision}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
