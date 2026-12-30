from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.config import get_settings


def test_initial_alembic_revision_creates_complete_schema(tmp_path, monkeypatch):
    database_path = tmp_path / "alembic.db"
    monkeypatch.setattr(get_settings(), "database_url", f"sqlite:///{database_path.as_posix()}")
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        article_columns = {column["name"] for column in inspector.get_columns("news_evidence_articles")}
        discovery_columns = {column["name"] for column in inspector.get_columns("news_discovery_candidates")}
        chunk_indexes = {idx["name"] for idx in inspector.get_indexes("reference_chunks")}
    finally:
        engine.dispose()
    assert "ix_reference_chunks_embedding_hnsw" not in chunk_indexes
    assert "ix_reference_chunks_reference_version_id" in chunk_indexes
    assert {
        "alembic_version",
        "verification_reports",
        "reference_versions",
        "reference_chunks",
        "website_risk_reports",
        "news_verification_reports",
        "news_evidence_articles",
        "news_discovery_candidates",
        "news_claim_reviews",
        "audit_events",
    } <= tables
    assert {
        "source_name",
        "source_url",
        "publication_timestamp",
        "retrieval_timestamp",
        "title",
        "source_type",
        "content_hash",
        "review_status",
        "correction_status",
    } <= article_columns
    assert {
        "feed_id",
        "source_name",
        "source_type",
        "source_url",
        "title",
        "discovery_hash",
        "publication_timestamp",
        "discovered_at",
        "review_status",
        "evidence_article_id",
    } <= discovery_columns


def test_postgresql_offline_migration_includes_hnsw_index(monkeypatch, capsys):
    monkeypatch.setattr(
        get_settings(),
        "database_url",
        "postgresql+psycopg://vajra:pass@localhost:5432/vajra_net",
    )
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head", sql=True)
    sql_output = capsys.readouterr().out
    assert "ix_reference_chunks_embedding_hnsw" in sql_output
    assert "USING hnsw" in sql_output
    assert "CREATE TABLE news_discovery_candidates" in sql_output
