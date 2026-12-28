"""Add curated news evidence and claim review records.

Revision ID: 3c6d9b21a7f4
Revises: 091a8a3f036d
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3c6d9b21a7f4"
down_revision: Union[str, None] = "091a8a3f036d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "news_evidence_articles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("publication_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieval_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("title", sa.String(length=1000), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("ingestion_method", sa.String(length=32), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column("correction_status", sa.String(length=16), nullable=False),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_hash"),
    )
    op.create_index(
        op.f("ix_news_evidence_articles_content_hash"),
        "news_evidence_articles",
        ["content_hash"],
        unique=True,
    )
    op.create_index(
        op.f("ix_news_evidence_articles_review_status"),
        "news_evidence_articles",
        ["review_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_evidence_articles_retrieval_timestamp"),
        "news_evidence_articles",
        ["retrieval_timestamp"],
        unique=False,
    )
    op.create_table(
        "news_claim_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("news_report_id", sa.String(length=36), nullable=False),
        sa.Column("claim_index", sa.Integer(), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=16), nullable=False),
        sa.Column("reviewer_decision", sa.String(length=32), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["news_report_id"], ["news_verification_reports.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("news_report_id", "claim_index", name="uq_news_claim_review"),
    )
    op.create_index(
        "ix_news_claim_review_status_created",
        "news_claim_reviews",
        ["review_status", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_claim_reviews_created_at"),
        "news_claim_reviews",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_claim_reviews_news_report_id"),
        "news_claim_reviews",
        ["news_report_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_news_claim_reviews_review_status"),
        "news_claim_reviews",
        ["review_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_news_claim_reviews_review_status"), table_name="news_claim_reviews")
    op.drop_index(op.f("ix_news_claim_reviews_news_report_id"), table_name="news_claim_reviews")
    op.drop_index(op.f("ix_news_claim_reviews_created_at"), table_name="news_claim_reviews")
    op.drop_index("ix_news_claim_review_status_created", table_name="news_claim_reviews")
    op.drop_table("news_claim_reviews")
    op.drop_index(op.f("ix_news_evidence_articles_retrieval_timestamp"), table_name="news_evidence_articles")
    op.drop_index(op.f("ix_news_evidence_articles_review_status"), table_name="news_evidence_articles")
    op.drop_index(op.f("ix_news_evidence_articles_content_hash"), table_name="news_evidence_articles")
    op.drop_table("news_evidence_articles")
