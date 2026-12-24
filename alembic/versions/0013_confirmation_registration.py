"""Create confirmation challenge & draft revision tables and unique draft grievance index (Phase 2.11).

Revision ID: 0013_confirmation_registration
Revises: 0012_cross_channel_conversations
Create Date: 2026-12-09 11:25:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0013_confirmation_registration"
down_revision = "0012_cross_channel_conversations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "grievance_confirmation_challenges",
        sa.Column("challenge_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "draft_id",
            sa.String(length=64),
            sa.ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.String(length=64),
            sa.ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("citizen_id", sa.String(length=64), nullable=True),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_account_id", sa.String(length=128), nullable=True),
        sa.Column("external_participant_id", sa.String(length=128), nullable=True),
        sa.Column("draft_version", sa.Integer(), nullable=False),
        sa.Column("snapshot_digest", sa.String(length=64), nullable=False),
        sa.Column("challenge_hash", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False, server_default="register_grievance"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("delivery_status", sa.String(length=32), nullable=False, server_default="PORTAL_SESSION"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gcc_draft_id", "grievance_confirmation_challenges", ["draft_id"])
    op.create_index("ix_gcc_conversation_id", "grievance_confirmation_challenges", ["conversation_id"])
    op.create_index("ix_gcc_citizen_id", "grievance_confirmation_challenges", ["citizen_id"])
    op.create_index("ix_gcc_status", "grievance_confirmation_challenges", ["status"])
    op.create_index("ix_gcc_expires_at", "grievance_confirmation_challenges", ["expires_at"])
    op.create_index("ix_gcc_draft_status", "grievance_confirmation_challenges", ["draft_id", "status"])

    op.create_table(
        "grievance_draft_revisions",
        sa.Column("revision_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "draft_id",
            sa.String(length=64),
            sa.ForeignKey("grievance_drafts.draft_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("draft_version", sa.Integer(), nullable=False),
        sa.Column("snapshot_digest", sa.String(length=64), nullable=False),
        sa.Column("change_source", sa.String(length=32), nullable=False),
        sa.Column("actor_ref", sa.String(length=128), nullable=False),
        sa.Column("changed_fields_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gdr_draft_id", "grievance_draft_revisions", ["draft_id"])

    op.create_index(
        "uq_grievances_draft_id",
        "grievances",
        ["draft_id"],
        unique=True,
        postgresql_where=sa.text("draft_id IS NOT NULL"),
        sqlite_where=sa.text("draft_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_grievances_draft_id", table_name="grievances")
    op.drop_index("ix_gdr_draft_id", table_name="grievance_draft_revisions")
    op.drop_table("grievance_draft_revisions")

    op.drop_index("ix_gcc_draft_status", table_name="grievance_confirmation_challenges")
    op.drop_index("ix_gcc_expires_at", table_name="grievance_confirmation_challenges")
    op.drop_index("ix_gcc_status", table_name="grievance_confirmation_challenges")
    op.drop_index("ix_gcc_citizen_id", table_name="grievance_confirmation_challenges")
    op.drop_index("ix_gcc_conversation_id", table_name="grievance_confirmation_challenges")
    op.drop_index("ix_gcc_draft_id", table_name="grievance_confirmation_challenges")
    op.drop_table("grievance_confirmation_challenges")
