"""Add headline-only news discovery candidates queue.

Revision ID: 4e7f8a92b1c3
Revises: 3c6d9b21a7f4
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4e7f8a92b1c3"
down_revision: Union[str, None] = "3c6d9b21a7f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "news_discovery_candidates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("feed_id", sa.String(length=64), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("title", sa.String(length=1000), nullable=False),
        sa.Column("discovery_hash", sa.String(length=64), nullable=False),
        sa.Column("publication_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column("evidence_article_id", sa.String(length=36), nullable=True),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["evidence_article_id"], ["news_evidence_articles.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("discovery_hash"),
    )
    op.create_index(
        op.f("ix_news_discovery_candidates_feed_id"),
        "news_discovery_candidates",
        ["feed_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_discovery_candidates_discovery_hash"),
        "news_discovery_candidates",
        ["discovery_hash"],
        unique=True,
    )
    op.create_index(
        op.f("ix_news_discovery_candidates_discovered_at"),
        "news_discovery_candidates",
        ["discovered_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_discovery_candidates_review_status"),
        "news_discovery_candidates",
        ["review_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_news_discovery_candidates_review_status"),
        table_name="news_discovery_candidates",
    )
    op.drop_index(
        op.f("ix_news_discovery_candidates_discovered_at"),
        table_name="news_discovery_candidates",
    )
    op.drop_index(
        op.f("ix_news_discovery_candidates_discovery_hash"),
        table_name="news_discovery_candidates",
    )
    op.drop_index(
        op.f("ix_news_discovery_candidates_feed_id"),
        table_name="news_discovery_candidates",
    )
    op.drop_table("news_discovery_candidates")
