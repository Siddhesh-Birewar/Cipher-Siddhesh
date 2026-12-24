"""Add outbox, telegram_notifications, compact_summary, and originating_chat_id.

Revision ID: 0002_outbox_and_notifications
Revises: 0001_initial_cipher
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_outbox_and_notifications"
down_revision: Union[str, None] = "0001_initial_cipher"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("compact_summary", sa.Text(), nullable=True))
    op.add_column(
        "grievances",
        sa.Column("originating_channel", sa.String(length=32), nullable=False, server_default="telegram"),
    )
    op.add_column("grievances", sa.Column("originating_chat_id", sa.String(length=64), nullable=True))
    op.create_index("ix_grievances_originating_chat_id", "grievances", ["originating_chat_id"])

    op.create_table(
        "orchestrator_outbox",
        sa.Column("outbox_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.grievance_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("outbox_id"),
    )
    op.create_index("ix_orchestrator_outbox_grievance_id", "orchestrator_outbox", ["grievance_id"])
    op.create_index("ix_orchestrator_outbox_correlation_id", "orchestrator_outbox", ["correlation_id"])

    op.create_table(
        "telegram_notifications",
        sa.Column("notification_id", sa.String(length=64), nullable=False),
        sa.Column("grievance_id", sa.String(length=64), nullable=False),
        sa.Column("telegram_chat_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("message_text", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("delivery_status", sa.String(length=32), nullable=False),
        sa.Column("telegram_message_id", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.grievance_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("notification_id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_telegram_notifications_grievance_id", "telegram_notifications", ["grievance_id"])
    op.create_index("ix_telegram_notifications_telegram_chat_id", "telegram_notifications", ["telegram_chat_id"])
    op.create_index("ix_telegram_notifications_idempotency_key", "telegram_notifications", ["idempotency_key"], unique=True)

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.orchestrator_outbox ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.telegram_notifications ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_table("telegram_notifications")
    op.drop_table("orchestrator_outbox")
    op.drop_index("ix_grievances_originating_chat_id", table_name="grievances")
    op.drop_column("grievances", "originating_chat_id")
    op.drop_column("grievances", "originating_channel")
    op.drop_column("conversations", "compact_summary")
