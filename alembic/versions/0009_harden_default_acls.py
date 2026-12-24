"""Revoke future default public table privileges from anon and authenticated roles for postgres.

Revision ID: 0009_harden_default_acls
Revises: 0008_n8n_replay_nonces
Create Date: 2026-12-07
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0009_harden_default_acls"
down_revision: Union[str, None] = "0008_n8n_replay_nonces"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public "
            "REVOKE ALL ON TABLES FROM anon, authenticated;"
        )
        op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;")


def downgrade() -> None:
    # Intentionally do not restore broad anon/authenticated privileges on downgrade.
    pass
