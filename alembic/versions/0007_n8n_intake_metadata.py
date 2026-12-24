"""Add n8n intake metadata columns and account-aware partial unique index to intake_messages.

Revision ID: 0007_n8n_intake_metadata
Revises: 0006_citizen_portal_intake
Create Date: 2026-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_n8n_intake_metadata"
down_revision: Union[str, None] = "0006_citizen_portal_intake"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("intake_messages", sa.Column("channel", sa.String(length=32), nullable=True))
    op.add_column("intake_messages", sa.Column("external_account_id", sa.String(length=128), nullable=True))
    op.add_column("intake_messages", sa.Column("external_message_id", sa.String(length=128), nullable=True))
    op.add_column("intake_messages", sa.Column("n8n_workflow_id", sa.String(length=128), nullable=True))
    op.add_column("intake_messages", sa.Column("n8n_execution_id", sa.String(length=128), nullable=True))
    op.add_column(
        "intake_messages",
        sa.Column("processing_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("intake_messages", sa.Column("ai_provider", sa.String(length=64), nullable=True))
    op.add_column("intake_messages", sa.Column("ai_model", sa.String(length=64), nullable=True))
    op.add_column("intake_messages", sa.Column("prompt_version", sa.String(length=32), nullable=True))

    op.create_index("ix_intake_messages_n8n_execution_id", "intake_messages", ["n8n_execution_id"])
    op.create_index(
        "uq_intake_messages_channel_account_external",
        "intake_messages",
        ["channel", "external_account_id", "external_message_id"],
        unique=True,
        postgresql_where=sa.text(
            "channel IS NOT NULL AND external_account_id IS NOT NULL AND external_message_id IS NOT NULL"
        ),
        sqlite_where=sa.text(
            "channel IS NOT NULL AND external_account_id IS NOT NULL AND external_message_id IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_intake_messages_channel_account_external", table_name="intake_messages")
    op.drop_index("ix_intake_messages_n8n_execution_id", table_name="intake_messages")
    op.drop_column("intake_messages", "prompt_version")
    op.drop_column("intake_messages", "ai_model")
    op.drop_column("intake_messages", "ai_provider")
    op.drop_column("intake_messages", "processing_attempts")
    op.drop_column("intake_messages", "n8n_execution_id")
    op.drop_column("intake_messages", "n8n_workflow_id")
    op.drop_column("intake_messages", "external_message_id")
    op.drop_column("intake_messages", "external_account_id")
    op.drop_column("intake_messages", "channel")
