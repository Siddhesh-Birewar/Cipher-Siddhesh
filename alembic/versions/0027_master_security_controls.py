"""Add persistent shared security-control and credential-revocation tables for MASTER.

Revision ID: 0027_master_security_controls
Revises: 0026_master_continuation_queue
Create Date: 2026-12-22
"""

from __future__ import annotations

from alembic import op

revision = "0027_master_security_controls"
down_revision = "0026_master_continuation_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.master_security_control_state (
            control_key     VARCHAR(64) PRIMARY KEY,
            paused          BOOLEAN NOT NULL DEFAULT FALSE,
            reason          TEXT NOT NULL DEFAULT '',
            triggered_by    VARCHAR(160),
            triggered_at    TIMESTAMPTZ,
            cleared_by      VARCHAR(160),
            cleared_at      TIMESTAMPTZ,
            policy_version  VARCHAR(64) NOT NULL DEFAULT 'master-authority-v1.0.0',
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        INSERT INTO public.master_security_control_state (control_key, paused, reason, policy_version)
        VALUES ('global', FALSE, '', 'master-authority-v1.0.0')
        ON CONFLICT (control_key) DO NOTHING
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.master_credential_revocations (
            scope_key       VARCHAR(160) PRIMARY KEY,
            revoked         BOOLEAN NOT NULL DEFAULT TRUE,
            reason          TEXT NOT NULL DEFAULT '',
            revoked_by      VARCHAR(160) NOT NULL,
            revoked_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            restored_by     VARCHAR(160),
            restored_at     TIMESTAMPTZ,
            policy_version  VARCHAR(64) NOT NULL DEFAULT 'master-authority-v1.0.0',
            updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_master_cred_rev_active
        ON public.master_credential_revocations (revoked, scope_key)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.ix_master_cred_rev_active")
    op.execute("DROP TABLE IF EXISTS public.master_credential_revocations")
    op.execute("DROP TABLE IF EXISTS public.master_security_control_state")
