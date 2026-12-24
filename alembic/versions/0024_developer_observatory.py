"""Developer Observatory append-only execution runs, events, and revoked sessions.

Revision ID: 0024_developer_observatory
Revises: 0023_phase7_action_ops
Create Date: 2026-12-20
"""

from __future__ import annotations

from alembic import op

revision = "0024_developer_observatory"
down_revision = "0023_phase7_action_ops"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Execution Run Headers
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.developer_execution_runs (
            execution_id          VARCHAR(64) PRIMARY KEY,
            grievance_id          VARCHAR(64),
            conversation_id       VARCHAR(64),
            trace_id              VARCHAR(64),
            channel               VARCHAR(32) NOT NULL DEFAULT 'web_portal',
            status                VARCHAR(32) NOT NULL DEFAULT 'RUNNING',
            primary_domain        VARCHAR(64),
            subcategory           VARCHAR(128),
            detected_language     VARCHAR(64),
            preferred_language    VARCHAR(64),
            runtime_mode          VARCHAR(32),
            provider_name         VARCHAR(128),
            model_name            VARCHAR(128),
            is_restricted_domain  BOOLEAN NOT NULL DEFAULT FALSE,
            metadata_json         TEXT,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            completed_at          TIMESTAMPTZ
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_runs_grievance ON public.developer_execution_runs (grievance_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_runs_conv ON public.developer_execution_runs (conversation_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_runs_trace ON public.developer_execution_runs (trace_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_runs_status_created ON public.developer_execution_runs (status, created_at DESC)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_runs_domain_created ON public.developer_execution_runs (primary_domain, created_at DESC)")

    # 2. Append-Only Execution Events
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.developer_execution_events (
            event_id              VARCHAR(64) PRIMARY KEY,
            execution_id          VARCHAR(64) NOT NULL
                REFERENCES public.developer_execution_runs(execution_id) ON DELETE CASCADE,
            grievance_id          VARCHAR(64),
            sequence_no           INTEGER NOT NULL,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            stage                 VARCHAR(64) NOT NULL,
            agent_name            VARCHAR(64) NOT NULL,
            event_type            VARCHAR(64) NOT NULL,
            status                VARCHAR(32) NOT NULL,
            duration_ms           INTEGER,
            provider_name         VARCHAR(128),
            model_name            VARCHAR(128),
            runtime_mode          VARCHAR(32),
            sanitized_input_json  TEXT,
            sanitized_output_json TEXT,
            metadata_json         TEXT,
            error_detail          TEXT,
            CONSTRAINT uq_dev_events_exec_seq UNIQUE (execution_id, sequence_no)
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_events_exec ON public.developer_execution_events (execution_id, sequence_no)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_events_grievance ON public.developer_execution_events (grievance_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_events_stage ON public.developer_execution_events (stage)")

    # 3. Enforce append-only immutability on developer_execution_events
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.prevent_dev_exec_event_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'developer_execution_events is append-only; UPDATE and DELETE are prohibited';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_dev_exec_events_immutable ON public.developer_execution_events")
    op.execute(
        """
        CREATE TRIGGER trg_dev_exec_events_immutable
            BEFORE UPDATE OR DELETE ON public.developer_execution_events
            FOR EACH ROW
            EXECUTE FUNCTION public.prevent_dev_exec_event_mutation()
        """
    )

    # 4. Revoked Developer Session Ledger (logout invalidation across workers)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.developer_revoked_sessions (
            jti         VARCHAR(64) PRIMARY KEY,
            expires_at  TIMESTAMPTZ NOT NULL,
            revoked_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_dev_revoked_sessions_exp ON public.developer_revoked_sessions (expires_at)")

    # 5. Enable RLS on all three tables
    op.execute("ALTER TABLE public.developer_execution_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.developer_execution_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.developer_revoked_sessions ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP TRIGGER IF EXISTS trg_dev_exec_events_immutable ON public.developer_execution_events")
    op.execute("DROP FUNCTION IF EXISTS public.prevent_dev_exec_event_mutation()")
    op.execute("DROP TABLE IF EXISTS public.developer_execution_events")
    op.execute("DROP TABLE IF EXISTS public.developer_execution_runs")
    op.execute("DROP TABLE IF EXISTS public.developer_revoked_sessions")
