from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent


def resolve_database_url(value: str) -> str:
    """Anchor relative SQLite paths to the repository root regardless of working directory."""
    if not value or not value.startswith("sqlite"):
        return value
    parsed = make_url(value)
    database_path = parsed.database
    if not database_path or database_path == ":memory:":
        return value
    raw_path = Path(database_path)
    if raw_path.is_absolute() or database_path.startswith("/"):
        return value
    resolved = (PROJECT_ROOT / raw_path).resolve()
    query_suffix = ""
    if parsed.query:
        from urllib.parse import urlencode

        query_suffix = f"?{urlencode(parsed.query, doseq=True)}"
    return f"{parsed.drivername}:///{resolved.as_posix()}{query_suffix}"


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
    warmup_models_on_startup: bool = False
    nli_min_confidence: float = Field(default=0.55, ge=0.0, le=1.0)
    max_reference_chunks: int = Field(default=1500, gt=0, le=5000)
    rate_limit_requests: int = Field(default=60, gt=0, le=10000)
    rate_limit_window_seconds: int = Field(default=60, gt=0, le=3600)
    redis_url: str = ""
    trust_proxy_headers: bool = False
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    db_pool_recycle: int = Field(default=1800, ge=60, le=86400)
    auth_mode: str = "shared_key"
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    oidc_mfa_required: bool = False
    log_format: str = "text"
    news_feed_sources_json: str = "[]"
    news_feed_allowed_hosts: str = ""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        return resolve_database_url(value)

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
