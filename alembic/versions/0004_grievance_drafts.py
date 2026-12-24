"""Add grievance_drafts table with RLS enabled.

Revision ID: 0004_grievance_drafts
Revises: 0003_grievance_ai_analyses
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_grievance_drafts"
down_revision: Union[str, None] = "0003_grievance_ai_analyses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "grievance_drafts",
        sa.Column("draft_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("telegram_user_id", sa.String(length=64), nullable=True),
        sa.Column("telegram_chat_id", sa.String(length=64), nullable=False),
        sa.Column("draft_version", sa.Integer(), nullable=False),
        sa.Column("original_complaint_text", sa.Text(), nullable=False),
        sa.Column("normalized_complaint_text", sa.Text(), nullable=False),
        sa.Column("structured_grievance_json", sa.Text(), nullable=False),
        sa.Column("provisional_classification_json", sa.Text(), nullable=True),
        sa.Column("evidence_references_json", sa.Text(), nullable=False),
        sa.Column("missing_fields_json", sa.Text(), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("citizen_confirmation_status", sa.String(length=32), nullable=False),
        sa.Column("last_processed_update_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("draft_id"),
    )
    op.create_index("ix_grievance_drafts_conversation_id", "grievance_drafts", ["conversation_id"])
    op.create_index("ix_grievance_drafts_telegram_user_id", "grievance_drafts", ["telegram_user_id"])
    op.create_index("ix_grievance_drafts_telegram_chat_id", "grievance_drafts", ["telegram_chat_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.grievance_drafts ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_table("grievance_drafts")
