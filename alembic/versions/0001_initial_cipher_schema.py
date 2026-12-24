"""Initial CIPHER PostgreSQL schema with RLS enabled.

Revision ID: 0001_initial_cipher
Revises:
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_cipher"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLES = (
    "conversations",
    "grievances",
    "telegram_updates",
    "evidence_records",
    "evidence_access_logs",
    "audit_events",
)


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_user_id", sa.String(length=64), nullable=True),
        sa.Column("external_chat_id", sa.String(length=64), nullable=False),
        sa.Column("preferred_language", sa.String(length=32), nullable=False),
        sa.Column("preferred_language_code", sa.String(length=16), nullable=False),
        sa.Column("detected_input_language", sa.String(length=32), nullable=True),
        sa.Column("citizen_name", sa.String(length=255), nullable=True),
        sa.Column("citizen_email", sa.String(length=255), nullable=True),
        sa.Column("email_verification_status", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=48), nullable=False),
        sa.Column("state_version", sa.Integer(), nullable=False),
        sa.Column("draft_status", sa.String(length=32), nullable=False),
        sa.Column("current_question_key", sa.String(length=64), nullable=True),
        sa.Column("editing_field_key", sa.String(length=64), nullable=True),
        sa.Column("draft_json", sa.Text(), nullable=True),
        sa.Column("collected_fields_json", sa.Text(), nullable=True),
        sa.Column("missing_fields_json", sa.Text(), nullable=True),
        sa.Column("field_provenance_json", sa.Text(), nullable=True),
        sa.Column("change_history_json", sa.Text(), nullable=True),
        sa.Column("provisional_classification_json", sa.Text(), nullable=True),
        sa.Column("voice_response_enabled", sa.Boolean(), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("conversation_id"),
    )
    op.create_index("ix_conversations_draft_id", "conversations", ["draft_id"])
    op.create_index("ix_conversations_external_user_id", "conversations", ["external_user_id"])
    op.create_index("ix_conversations_external_chat_id", "conversations", ["external_chat_id"])
    op.create_index("ix_conversations_grievance_id", "conversations", ["grievance_id"])

    op.create_table(
        "grievances",
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("citizen_name", sa.String(length=255), nullable=True),
        sa.Column("citizen_email", sa.String(length=255), nullable=True),
        sa.Column("email_verification_status", sa.String(length=32), nullable=True),
        sa.Column("category", sa.String(length=128), nullable=False),
        sa.Column("domain_id", sa.String(length=64), nullable=True),
        sa.Column("group_id", sa.String(length=64), nullable=True),
        sa.Column("subgroup_id", sa.String(length=64), nullable=True),
        sa.Column("classification_status", sa.String(length=32), nullable=True),
        sa.Column("taxonomy_version", sa.String(length=32), nullable=True),
        sa.Column("human_review_required", sa.Boolean(), nullable=False),
        sa.Column("sensitivity_flag", sa.Boolean(), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=False),
        sa.Column("provenance_json", sa.Text(), nullable=True),
        sa.Column("evidence_ids_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("grievance_id"),
    )
    op.create_index("ix_grievances_draft_id", "grievances", ["draft_id"])
    op.create_index("ix_grievances_conversation_id", "grievances", ["conversation_id"])

    op.create_table(
        "telegram_updates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("update_id", sa.BigInteger(), nullable=False),
        sa.Column("telegram_user_id", sa.BigInteger(), nullable=True),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=True),
        sa.Column("callback_query_id", sa.String(length=128), nullable=True),
        sa.Column("message_type", sa.String(length=32), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=True),
        sa.Column("normalized_text", sa.Text(), nullable=True),
        sa.Column("raw_transcript", sa.Text(), nullable=True),
        sa.Column("translated_text", sa.Text(), nullable=True),
        sa.Column("detected_language", sa.String(length=32), nullable=True),
        sa.Column("selected_response_language", sa.String(length=32), nullable=True),
        sa.Column("media_file_id", sa.String(length=255), nullable=True),
        sa.Column("media_unique_id", sa.String(length=255), nullable=True),
        sa.Column("media_mime_type", sa.String(length=128), nullable=True),
        sa.Column("media_file_name", sa.String(length=255), nullable=True),
        sa.Column("media_file_size", sa.BigInteger(), nullable=True),
        sa.Column("media_local_path", sa.String(length=512), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("update_id"),
    )
    op.create_index("ix_telegram_updates_update_id", "telegram_updates", ["update_id"], unique=True)
    op.create_index("ix_telegram_updates_telegram_user_id", "telegram_updates", ["telegram_user_id"])
    op.create_index("ix_telegram_updates_telegram_chat_id", "telegram_updates", ["telegram_chat_id"])
    op.create_index("ix_telegram_updates_conversation_id", "telegram_updates", ["conversation_id"])
    op.create_index("ix_telegram_updates_grievance_id", "telegram_updates", ["grievance_id"])

    op.create_table(
        "evidence_records",
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("detected_mime_type", sa.String(length=128), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_object_key", sa.String(length=512), nullable=False),
        sa.Column("telegram_message_id", sa.String(length=64), nullable=True),
        sa.Column("telegram_file_id", sa.String(length=255), nullable=True),
        sa.Column("uploaded_by_ref", sa.String(length=128), nullable=True),
        sa.Column("malware_scan_status", sa.String(length=32), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("evidence_type", sa.String(length=32), nullable=False),
        sa.Column("access_scope", sa.String(length=64), nullable=False),
        sa.Column("retention_metadata", sa.String(length=128), nullable=True),
        sa.Column("derived_artifacts_json", sa.Text(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.grievance_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("evidence_id"),
    )
    op.create_index("ix_evidence_records_draft_id", "evidence_records", ["draft_id"])
    op.create_index("ix_evidence_records_grievance_id", "evidence_records", ["grievance_id"])
    op.create_index("ix_evidence_records_conversation_id", "evidence_records", ["conversation_id"])
    op.create_index("ix_evidence_records_sha256_hash", "evidence_records", ["sha256_hash"])

    op.create_table(
        "evidence_access_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("actor_role", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("allowed", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("accessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_records.evidence_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_access_logs_evidence_id", "evidence_access_logs", ["evidence_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("actor_ref", sa.String(length=128), nullable=True),
        sa.Column("details_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])
    op.create_index("ix_audit_events_conversation_id", "audit_events", ["conversation_id"])
    op.create_index("ix_audit_events_grievance_id", "audit_events", ["grievance_id"])

    # Enable Row Level Security on all public tables in PostgreSQL so Data APIs have default-deny for anon/public.
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in _TABLES:
            op.execute(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    for tbl in reversed(_TABLES):
        op.drop_table(tbl)
