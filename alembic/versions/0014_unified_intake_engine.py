"""Unified multi-channel engine schema extensions (session states, mode isolation, field provenance, outbox).

Revision ID: 0014_unified_intake_engine
Revises: 0013_confirmation_registration
Create Date: 2026-12-11 14:20:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0014_unified_intake_engine"
down_revision = "0013_confirmation_registration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("conversations") as batch_op:
        batch_op.add_column(sa.Column("intake_mode", sa.String(length=16), nullable=False, server_default="FREEFORM"))
        batch_op.add_column(sa.Column("session_state", sa.String(length=32), nullable=False, server_default="NEW"))
        batch_op.add_column(sa.Column("processing_mode", sa.String(length=16), nullable=False, server_default="online"))
        batch_op.add_column(sa.Column("domain_code", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("session_lock_token", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("session_lock_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("provider_reply_context_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("last_execution_id", sa.String(length=64), nullable=True))
    op.create_index("ix_conversations_session_state", "conversations", ["session_state"])

    with op.batch_alter_table("evidence_extractions") as batch_op:
        batch_op.add_column(sa.Column("processing_mode", sa.String(length=16), nullable=False, server_default="online"))
        batch_op.add_column(sa.Column("provider_name", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("model_id", sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column("artifact_status", sa.String(length=32), nullable=False, server_default="PENDING"))
        batch_op.add_column(sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("visual_analysis_json", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("translated_text", sa.Text(), nullable=True))
    op.create_index("ix_evidence_extractions_mode_status", "evidence_extractions", ["processing_mode", "artifact_status"])

    op.create_table(
        "grievance_field_values",
        sa.Column("field_value_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.String(length=64),
            sa.ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("field_key", sa.String(length=64), nullable=False),
        sa.Column("requirement_level", sa.String(length=16), nullable=False, server_default="mandatory"),
        sa.Column("value_status", sa.String(length=32), nullable=False, server_default="PROVIDED"),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("source_artifact_id", sa.String(length=64), nullable=True),
        sa.Column("original_value_json", sa.Text(), nullable=True),
        sa.Column("provenance_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gfv_conversation_field", "grievance_field_values", ["conversation_id", "field_key"])

    op.create_table(
        "grievance_status_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "conversation_id",
            sa.String(length=64),
            sa.ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("from_state", sa.String(length=32), nullable=False),
        sa.Column("to_state", sa.String(length=32), nullable=False),
        sa.Column("execution_id", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gse_conversation_id", "grievance_status_events", ["conversation_id"])
    op.create_index("ix_gse_grievance_id", "grievance_status_events", ["grievance_id"])

    op.create_table(
        "delivery_outbox",
        sa.Column("outbox_id", sa.String(length=64), primary_key=True),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column(
            "conversation_id",
            sa.String(length=64),
            sa.ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("recipient_ref", sa.String(length=255), nullable=False),
        sa.Column("reply_context_json", sa.Text(), nullable=True),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("provider_message_id", sa.String(length=128), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_do_status_channel", "delivery_outbox", ["status", "channel"])
    op.create_index("ix_do_grievance_id", "delivery_outbox", ["grievance_id"])


def downgrade() -> None:
    op.drop_index("ix_do_grievance_id", table_name="delivery_outbox")
    op.drop_index("ix_do_status_channel", table_name="delivery_outbox")
    op.drop_table("delivery_outbox")

    op.drop_index("ix_gse_grievance_id", table_name="grievance_status_events")
    op.drop_index("ix_gse_conversation_id", table_name="grievance_status_events")
    op.drop_table("grievance_status_events")

    op.drop_index("ix_gfv_conversation_field", table_name="grievance_field_values")
    op.drop_table("grievance_field_values")

    op.drop_index("ix_evidence_extractions_mode_status", table_name="evidence_extractions")
    with op.batch_alter_table("evidence_extractions") as batch_op:
        batch_op.drop_column("translated_text")
        batch_op.drop_column("visual_analysis_json")
        batch_op.drop_column("lease_expires_at")
        batch_op.drop_column("artifact_status")
        batch_op.drop_column("model_id")
        batch_op.drop_column("provider_name")
        batch_op.drop_column("processing_mode")

    op.drop_index("ix_conversations_session_state", table_name="conversations")
    with op.batch_alter_table("conversations") as batch_op:
        batch_op.drop_column("last_execution_id")
        batch_op.drop_column("provider_reply_context_json")
        batch_op.drop_column("session_lock_expires_at")
        batch_op.drop_column("session_lock_token")
        batch_op.drop_column("domain_code")
        batch_op.drop_column("processing_mode")
        batch_op.drop_column("session_state")
        batch_op.drop_column("intake_mode")
