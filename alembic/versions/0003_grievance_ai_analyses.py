"""Add grievance_ai_analyses table with RLS enabled.

Revision ID: 0003_grievance_ai_analyses
Revises: 0002_outbox_and_notifications
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_grievance_ai_analyses"
down_revision: Union[str, None] = "0002_outbox_and_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "grievance_ai_analyses",
        sa.Column("analysis_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("taxonomy_version", sa.String(length=64), nullable=False),
        sa.Column("source_record_hash", sa.String(length=64), nullable=False),
        sa.Column("detected_language", sa.String(length=32), nullable=True),
        sa.Column("normalized_description", sa.Text(), nullable=True),
        sa.Column("structured_summary", sa.Text(), nullable=True),
        sa.Column("incident_facts_json", sa.Text(), nullable=True),
        sa.Column("classification_result_json", sa.Text(), nullable=True),
        sa.Column("classification_status", sa.String(length=32), nullable=True),
        sa.Column("confidence_metadata_json", sa.Text(), nullable=True),
        sa.Column("missing_fields_json", sa.Text(), nullable=True),
        sa.Column("suggested_clarification_questions_json", sa.Text(), nullable=True),
        sa.Column("sensitivity_flags_json", sa.Text(), nullable=True),
        sa.Column("evidence_references_json", sa.Text(), nullable=True),
        sa.Column("related_case_suggestions_json", sa.Text(), nullable=True),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("human_review_status", sa.String(length=32), nullable=False),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.grievance_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("analysis_id"),
    )
    op.create_index("ix_grievance_ai_analyses_grievance_id", "grievance_ai_analyses", ["grievance_id"])
    op.create_index("ix_grievance_ai_analyses_source_record_hash", "grievance_ai_analyses", ["source_record_hash"])
    op.create_index("ix_grievance_ai_analyses_processing_status", "grievance_ai_analyses", ["processing_status"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.grievance_ai_analyses ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_table("grievance_ai_analyses")
