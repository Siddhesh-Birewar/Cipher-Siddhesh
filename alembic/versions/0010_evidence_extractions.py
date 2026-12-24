"""Create evidence_extractions table for Phase 2.7 Universal Evidence Processing Engine.

Revision ID: 0010_evidence_extractions
Revises: 0009_harden_default_acls
Create Date: 2026-12-08 18:05:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0010_evidence_extractions"
down_revision = "0009_harden_default_acls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evidence_extractions",
        sa.Column("extraction_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evidence_id",
            sa.String(length=64),
            sa.ForeignKey("evidence_records.evidence_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("pipeline_version", sa.String(length=32), nullable=False, server_default="v1"),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("extraction_type", sa.String(length=32), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("engine_name", sa.String(length=64), nullable=True),
        sa.Column("engine_version", sa.String(length=128), nullable=True),
        sa.Column("detected_language", sa.String(length=64), nullable=True),
        sa.Column("language_probability", sa.Float(), nullable=True),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("page_metadata_json", sa.Text(), nullable=True),
        sa.Column("audio_segments_json", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("safe_error_code", sa.String(length=64), nullable=True),
        sa.Column("safe_error_message", sa.String(length=500), nullable=True),
        sa.Column("worker_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evidence_extractions_evidence_id", "evidence_extractions", ["evidence_id"])
    op.create_index("ix_evidence_extractions_source_sha256", "evidence_extractions", ["source_sha256"])
    op.create_index("ix_evidence_extractions_idempotency_key", "evidence_extractions", ["idempotency_key"], unique=True)
    op.create_index("ix_evidence_extractions_processing_status", "evidence_extractions", ["processing_status"])


def downgrade() -> None:
    op.drop_index("ix_evidence_extractions_processing_status", table_name="evidence_extractions")
    op.drop_index("ix_evidence_extractions_idempotency_key", table_name="evidence_extractions")
    op.drop_index("ix_evidence_extractions_source_sha256", table_name="evidence_extractions")
    op.drop_index("ix_evidence_extractions_evidence_id", table_name="evidence_extractions")
    op.drop_table("evidence_extractions")
