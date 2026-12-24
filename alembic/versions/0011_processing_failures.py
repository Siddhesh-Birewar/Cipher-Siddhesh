"""Create processing_failures table for Phase 2.9 Centralized Failure Management.

Revision ID: 0011_processing_failures
Revises: 0010_evidence_extractions
Create Date: 2026-12-08 22:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0011_processing_failures"
down_revision = "0010_evidence_extractions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processing_failures",
        sa.Column("failure_id", sa.String(length=64), primary_key=True),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("source_channel", sa.String(length=32), nullable=False),
        sa.Column("source_record_ref", sa.String(length=128), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("workflow_id", sa.String(length=128), nullable=True),
        sa.Column("execution_id", sa.String(length=128), nullable=True),
        sa.Column("failure_category", sa.String(length=48), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=False),
        sa.Column("sanitized_diagnostic_message", sa.String(length=500), nullable=False),
        sa.Column("retryable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("state", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_failure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=192), nullable=False),
        sa.Column("safe_context_json", sa.Text(), nullable=True),
        sa.Column("worker_id", sa.String(length=64), nullable=True),
        sa.Column("last_operator_actor", sa.String(length=128), nullable=True),
        sa.Column("last_operator_action", sa.String(length=64), nullable=True),
        sa.Column("resolution_note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_processing_failures_operation_type", "processing_failures", ["operation_type"])
    op.create_index("ix_processing_failures_source_channel", "processing_failures", ["source_channel"])
    op.create_index("ix_processing_failures_source_record_ref", "processing_failures", ["source_record_ref"])
    op.create_index("ix_processing_failures_conversation_id", "processing_failures", ["conversation_id"])
    op.create_index("ix_processing_failures_draft_id", "processing_failures", ["draft_id"])
    op.create_index("ix_processing_failures_failure_category", "processing_failures", ["failure_category"])
    op.create_index("ix_processing_failures_state", "processing_failures", ["state"])
    op.create_index("ix_processing_failures_next_retry_at", "processing_failures", ["next_retry_at"])
    op.create_index("ix_processing_failures_idempotency_key", "processing_failures", ["idempotency_key"], unique=True)
    op.create_index(
        "ix_processing_failures_state_next_retry",
        "processing_failures",
        ["state", "next_retry_at"],
    )
    op.create_index(
        "ix_processing_failures_source_ref",
        "processing_failures",
        ["source_channel", "source_record_ref"],
    )
    op.create_index(
        "ix_processing_failures_workflow_exec",
        "processing_failures",
        ["workflow_id", "execution_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_processing_failures_workflow_exec", table_name="processing_failures")
    op.drop_index("ix_processing_failures_source_ref", table_name="processing_failures")
    op.drop_index("ix_processing_failures_state_next_retry", table_name="processing_failures")
    op.drop_index("ix_processing_failures_idempotency_key", table_name="processing_failures")
    op.drop_index("ix_processing_failures_next_retry_at", table_name="processing_failures")
    op.drop_index("ix_processing_failures_state", table_name="processing_failures")
    op.drop_index("ix_processing_failures_failure_category", table_name="processing_failures")
    op.drop_index("ix_processing_failures_draft_id", table_name="processing_failures")
    op.drop_index("ix_processing_failures_conversation_id", table_name="processing_failures")
    op.drop_index("ix_processing_failures_source_record_ref", table_name="processing_failures")
    op.drop_index("ix_processing_failures_source_channel", table_name="processing_failures")
    op.drop_index("ix_processing_failures_operation_type", table_name="processing_failures")
    op.drop_table("processing_failures")
