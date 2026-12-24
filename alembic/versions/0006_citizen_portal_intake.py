"""Add citizen_profiles, intake_question_ledger, and intake_messages tables with RLS enabled.

Revision ID: 0006_citizen_portal_intake
Revises: 0005_gmail_intake
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_citizen_portal_intake"
down_revision: Union[str, None] = "0005_gmail_intake"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "citizen_profiles",
        sa.Column("citizen_id", sa.String(length=64), nullable=False),
        sa.Column("auth_provider", sa.String(length=32), nullable=False),
        sa.Column("auth_subject", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("email_verified", sa.Boolean(), nullable=False),
        sa.Column("account_identity_ref", sa.String(length=255), nullable=True),
        sa.Column("preferred_language", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("citizen_id"),
        sa.UniqueConstraint("auth_subject"),
    )
    op.create_index("ix_citizen_profiles_auth_subject", "citizen_profiles", ["auth_subject"])
    op.create_index("ix_citizen_profiles_email", "citizen_profiles", ["email"])

    op.create_table(
        "intake_question_ledger",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("draft_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("field_key", sa.String(length=64), nullable=False),
        sa.Column("question_status", sa.String(length=32), nullable=False),
        sa.Column("asked_count", sa.Integer(), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("answer_received", sa.Boolean(), nullable=False),
        sa.Column("answer_status", sa.String(length=32), nullable=False),
        sa.Column("last_question_text", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["draft_id"], ["grievance_drafts.draft_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("draft_id", "field_key", name="uq_intake_ledger_draft_field"),
    )
    op.create_index("ix_intake_question_ledger_draft_id", "intake_question_ledger", ["draft_id"])
    op.create_index("ix_intake_question_ledger_conversation_id", "intake_question_ledger", ["conversation_id"])

    op.create_table(
        "intake_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("message_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("draft_id", sa.String(length=64), nullable=False),
        sa.Column("citizen_id", sa.String(length=64), nullable=True),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("input_type", sa.String(length=16), nullable=False),
        sa.Column("processing_mode", sa.String(length=16), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("raw_transcript", sa.Text(), nullable=True),
        sa.Column("corrected_transcript", sa.Text(), nullable=True),
        sa.Column("transcription_language", sa.String(length=32), nullable=True),
        sa.Column("selected_language", sa.String(length=32), nullable=False),
        sa.Column("transcription_provider", sa.String(length=64), nullable=True),
        sa.Column("stt_request_id", sa.String(length=64), nullable=True),
        sa.Column("audio_evidence_id", sa.String(length=64), nullable=True),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["draft_id"], ["grievance_drafts.draft_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("message_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_intake_messages_message_id", "intake_messages", ["message_id"])
    op.create_index("ix_intake_messages_conversation_id", "intake_messages", ["conversation_id"])
    op.create_index("ix_intake_messages_draft_id", "intake_messages", ["draft_id"])
    op.create_index("ix_intake_messages_citizen_id", "intake_messages", ["citizen_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.citizen_profiles ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.intake_question_ledger ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.intake_messages ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_table("intake_messages")
    op.drop_table("intake_question_ledger")
    op.drop_table("citizen_profiles")
