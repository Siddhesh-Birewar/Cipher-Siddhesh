"""Add durable master_continuation_jobs queue table for recoverable MASTER HITL resumptions.

Revision ID: 0026_master_continuation_queue
Revises: 0025_rfc_core_governance
Create Date: 2026-12-22
"""

from __future__ import annotations

from alembic import op

revision = "0026_master_continuation_queue"
down_revision = "0025_rfc_core_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.master_continuation_jobs (
            continuation_id   VARCHAR(64) PRIMARY KEY,
            execution_id      VARCHAR(64) NOT NULL
                REFERENCES public.developer_execution_runs(execution_id) ON DELETE CASCADE,
            grievance_id      VARCHAR(64),
            decision          VARCHAR(64) NOT NULL,
            status            VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
            lease_owner       VARCHAR(128),
            lease_expires_at  TIMESTAMPTZ,
            attempts          INTEGER NOT NULL DEFAULT 0,
            max_attempts      INTEGER NOT NULL DEFAULT 3,
            result_status     VARCHAR(64),
            last_error        TEXT,
            created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            completed_at      TIMESTAMPTZ
        )
        """
    )
    # Guarantee at most one active QUEUED/RUNNING continuation per execution_id
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_master_cont_active_exec
        ON public.master_continuation_jobs (execution_id)
        WHERE status IN ('QUEUED', 'RUNNING')
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_master_cont_status_lease
        ON public.master_continuation_jobs (status, lease_expires_at)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.ix_master_cont_status_lease")
    op.execute("DROP INDEX IF EXISTS public.uq_master_cont_active_exec")
    op.execute("DROP TABLE IF EXISTS public.master_continuation_jobs")
