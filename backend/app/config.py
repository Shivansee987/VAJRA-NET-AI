from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'var' / 'vajra_net.db').as_posix()}"
    max_upload_mb: int = Field(default=10, gt=0, le=100)
    max_pdf_pages: int = Field(default=100, gt=0, le=1000)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    curator_api_key: str = ""
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    nli_model_name: str = "cross-encoder/nli-deberta-v3-small"
    ner_model_name: str = "dslim/bert-base-NER"
    model_cache_dir: Path = Path.home() / ".cache" / "vajra-net-ai" / "models"
    ai_models_local_only: bool = True
    nli_min_confidence: float = Field(default=0.55, ge=0.0, le=1.0)
    max_reference_chunks: int = Field(default=1500, gt=0, le=5000)

    model_config = SettingsConfigDict(env_file=BACKEND_ROOT.parent / ".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
