"""Add Gmail intake tables (gmail_accounts, gmail_messages, gmail_attachments) with RLS enabled.

Revision ID: 0005_gmail_intake
Revises: 0004_grievance_drafts
Create Date: 2026-12-06
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_gmail_intake"
down_revision: Union[str, None] = "0004_grievance_drafts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gmail_accounts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email_address", sa.String(length=255), nullable=False),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("oauth_scope", sa.Text(), nullable=True),
        sa.Column("last_history_id", sa.String(length=64), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("sync_locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email_address"),
    )
    op.create_index("ix_gmail_accounts_email_address", "gmail_accounts", ["email_address"])

    op.create_table(
        "gmail_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mailbox_account", sa.String(length=255), nullable=False),
        sa.Column("gmail_message_id", sa.String(length=128), nullable=False),
        sa.Column("gmail_thread_id", sa.String(length=128), nullable=False),
        sa.Column("history_id", sa.String(length=64), nullable=True),
        sa.Column("sender_email", sa.String(length=320), nullable=True),
        sa.Column("sender_name", sa.String(length=255), nullable=True),
        sa.Column("sender_verified", sa.Boolean(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("body_html_sanitized", sa.Text(), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("internal_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("header_date", sa.String(length=128), nullable=True),
        sa.Column("label_ids_json", sa.Text(), nullable=False),
        sa.Column("raw_headers_json", sa.Text(), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("draft_id", sa.String(length=64), nullable=True),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.conversation_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["draft_id"], ["grievance_drafts.draft_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mailbox_account", "gmail_message_id", name="uq_gmail_mailbox_message"),
    )
    op.create_index("ix_gmail_messages_mailbox_account", "gmail_messages", ["mailbox_account"])
    op.create_index("ix_gmail_messages_gmail_message_id", "gmail_messages", ["gmail_message_id"])
    op.create_index("ix_gmail_messages_gmail_thread_id", "gmail_messages", ["gmail_thread_id"])
    op.create_index("ix_gmail_messages_sender_email", "gmail_messages", ["sender_email"])
    op.create_index("ix_gmail_messages_conversation_id", "gmail_messages", ["conversation_id"])
    op.create_index("ix_gmail_messages_draft_id", "gmail_messages", ["draft_id"])

    op.create_table(
        "gmail_attachments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gmail_message_id_fk", sa.Integer(), nullable=False),
        sa.Column("gmail_attachment_id", sa.String(length=255), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("evidence_id", sa.String(length=64), nullable=True),
        sa.Column("storage_object_key", sa.String(length=512), nullable=True),
        sa.Column("storage_status", sa.String(length=32), nullable=False),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_records.evidence_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["gmail_message_id_fk"], ["gmail_messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_gmail_attachments_gmail_message_id_fk", "gmail_attachments", ["gmail_message_id_fk"])
    op.create_index("ix_gmail_attachments_evidence_id", "gmail_attachments", ["evidence_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.gmail_accounts ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.gmail_messages ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.gmail_attachments ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_table("gmail_attachments")
    op.drop_table("gmail_messages")
    op.drop_table("gmail_accounts")
