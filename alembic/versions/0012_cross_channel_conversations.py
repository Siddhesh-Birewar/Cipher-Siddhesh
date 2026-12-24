"""Create cross-channel identity, challenge, and canonical conversation link tables (Phase 2.10).

Revision ID: 0012_cross_channel_conversations
Revises: 0011_processing_failures
Create Date: 2026-12-09 11:10:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0012_cross_channel_conversations"
down_revision = "0011_processing_failures"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "citizen_channel_identities",
        sa.Column("identity_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "citizen_id",
            sa.String(length=64),
            sa.ForeignKey("citizen_profiles.citizen_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_account_id", sa.String(length=128), nullable=False),
        sa.Column("external_participant_id", sa.String(length=128), nullable=False),
        sa.Column("verification_state", sa.String(length=32), nullable=False, server_default="PENDING_VERIFICATION"),
        sa.Column("verification_method", sa.String(length=64), nullable=True),
        sa.Column("initiated_by_ref", sa.String(length=128), nullable=True),
        sa.Column("verified_by_ref", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "channel",
            "external_account_id",
            "external_participant_id",
            name="uq_channel_account_participant",
        ),
    )
    op.create_index("ix_cci_citizen_id", "citizen_channel_identities", ["citizen_id"])
    op.create_index("ix_cci_channel", "citizen_channel_identities", ["channel"])
    op.create_index("ix_cci_verification_state", "citizen_channel_identities", ["verification_state"])
    op.create_index("ix_cci_citizen_state", "citizen_channel_identities", ["citizen_id", "verification_state"])

    op.create_table(
        "channel_link_challenges",
        sa.Column("challenge_id", sa.String(length=64), primary_key=True),
        sa.Column(
            "citizen_id",
            sa.String(length=64),
            sa.ForeignKey("citizen_profiles.citizen_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_account_id", sa.String(length=128), nullable=False),
        sa.Column("external_participant_id", sa.String(length=128), nullable=False),
        sa.Column("allowed_action", sa.String(length=32), nullable=False, server_default="link_channel"),
        sa.Column("challenge_code_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("delivery_status", sa.String(length=32), nullable=False, server_default="PENDING_CHANNEL_PROOF"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clc_citizen_id", "channel_link_challenges", ["citizen_id"])
    op.create_index("ix_clc_status", "channel_link_challenges", ["status"])
    op.create_index("ix_clc_expires_at", "channel_link_challenges", ["expires_at"])
    op.create_index("ix_clc_citizen_status", "channel_link_challenges", ["citizen_id", "status"])

    op.create_table(
        "canonical_conversation_links",
        sa.Column("link_id", sa.String(length=64), primary_key=True),
        sa.Column("canonical_conversation_id", sa.String(length=64), nullable=False),
        sa.Column(
            "conversation_id",
            sa.String(length=64),
            sa.ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "citizen_id",
            sa.String(length=64),
            sa.ForeignKey("citizen_profiles.citizen_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("grievance_id", sa.String(length=64), nullable=True),
        sa.Column("association_method", sa.String(length=64), nullable=False),
        sa.Column("associated_by_ref", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ccl_canonical_conversation_id", "canonical_conversation_links", ["canonical_conversation_id"])
    op.create_index("ix_ccl_conversation_id", "canonical_conversation_links", ["conversation_id"], unique=True)
    op.create_index("ix_ccl_citizen_id", "canonical_conversation_links", ["citizen_id"])
    op.create_index("ix_ccl_grievance_id", "canonical_conversation_links", ["grievance_id"])


def downgrade() -> None:
    op.drop_index("ix_ccl_grievance_id", table_name="canonical_conversation_links")
    op.drop_index("ix_ccl_citizen_id", table_name="canonical_conversation_links")
    op.drop_index("ix_ccl_conversation_id", table_name="canonical_conversation_links")
    op.drop_index("ix_ccl_canonical_conversation_id", table_name="canonical_conversation_links")
    op.drop_table("canonical_conversation_links")

    op.drop_index("ix_clc_citizen_status", table_name="channel_link_challenges")
    op.drop_index("ix_clc_expires_at", table_name="channel_link_challenges")
    op.drop_index("ix_clc_status", table_name="channel_link_challenges")
    op.drop_index("ix_clc_citizen_id", table_name="channel_link_challenges")
    op.drop_table("channel_link_challenges")

    op.drop_index("ix_cci_citizen_state", table_name="citizen_channel_identities")
    op.drop_index("ix_cci_verification_state", table_name="citizen_channel_identities")
    op.drop_index("ix_cci_channel", table_name="citizen_channel_identities")
    op.drop_index("ix_cci_citizen_id", table_name="citizen_channel_identities")
    op.drop_table("citizen_channel_identities")
