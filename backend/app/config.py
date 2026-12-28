from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'var' / 'vajra_net.db').as_posix()}"
    reference_catalog_path: Path = BACKEND_ROOT / "reference_catalog.json"
    max_upload_mb: int = Field(default=10, gt=0, le=100)
    max_pdf_pages: int = Field(default=100, gt=0, le=1000)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=BACKEND_ROOT.parent / ".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
