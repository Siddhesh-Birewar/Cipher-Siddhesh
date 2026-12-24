"""Add durable n8n_replay_nonces table and revoke unneeded anon/authenticated table grants.

Revision ID: 0008_n8n_replay_nonces
Revises: 0007_n8n_intake_metadata
Create Date: 2026-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_n8n_replay_nonces"
down_revision: Union[str, None] = "0007_n8n_intake_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "n8n_replay_nonces",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nonce_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nonce_hash"),
    )
    op.create_index("ix_n8n_replay_nonces_nonce_hash", "n8n_replay_nonces", ["nonce_hash"])
    op.create_index("ix_n8n_replay_nonces_expires_at", "n8n_replay_nonces", ["expires_at"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.n8n_replay_nonces ENABLE ROW LEVEL SECURITY;")
        op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;")


def downgrade() -> None:
    op.drop_table("n8n_replay_nonces")
