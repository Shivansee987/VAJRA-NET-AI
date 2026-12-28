from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'var' / 'vajra_net.db').as_posix()}"
    auto_create_schema: bool = True
    max_upload_mb: int = Field(default=10, gt=0, le=100)
    max_pdf_pages: int = Field(default=100, gt=0, le=1000)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    curator_api_key: str = ""
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    nli_model_name: str = "cross-encoder/nli-deberta-v3-small"
    ner_model_name: str = "dslim/bert-base-NER"
    model_cache_dir: Path = Path.home() / ".cache" / "vajra-net-ai" / "models"
    url_risk_model_path: Path = BACKEND_ROOT / "var" / "url-risk-model.json"
    ai_models_local_only: bool = True
    nli_min_confidence: float = Field(default=0.55, ge=0.0, le=1.0)
    max_reference_chunks: int = Field(default=1500, gt=0, le=5000)
    rate_limit_requests: int = Field(default=60, gt=0, le=10000)
    rate_limit_window_seconds: int = Field(default=60, gt=0, le=3600)
    trust_proxy_headers: bool = False
    news_feed_sources_json: str = "[]"
    news_feed_allowed_hosts: str = ""

    model_config = SettingsConfigDict(env_file=BACKEND_ROOT.parent / ".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_news_feed_hosts(self) -> set[str]:
        return {
            host.strip().casefold().rstrip(".")
            for host in self.news_feed_allowed_hosts.split(",")
            if host.strip()
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
