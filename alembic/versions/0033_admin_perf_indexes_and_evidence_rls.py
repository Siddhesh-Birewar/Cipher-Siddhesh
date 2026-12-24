"""Add Admin Queue / Case Dashboard composite indexes and PostgreSQL-guarded evidence RLS helpers.

Revision ID: 0033_admin_perf_evidence_rls
Revises: 0032_policy_batch_conflicts
Create Date: 2026-12-24

Consolidates idempotent composite performance indexes from canonical branch
`integration/cipher-selective-features-20261223` (`f21dc16`) without colliding
with local migrations `0026_master_continuation_queue` and
`0027_master_security_controls`.
"""

from __future__ import annotations

from alembic import op

revision = "0033_admin_perf_evidence_rls"
down_revision = "0032_policy_batch_conflicts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_grievances_domain_status_created "
        "ON public.grievances (domain_id, status, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_grievances_created_at_desc "
        "ON public.grievances (created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_sla_alerts_grievance_id "
        "ON public.sla_alerts (grievance_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_root_incident_members_root_active "
        "ON public.root_incident_members (root_incident_id, active)"
    )

    if bind.dialect.name != "postgresql":
        return

    # Least-privilege NOBYPASSRLS group roles (production pools must authenticate
    # via dedicated NOBYPASSRLS LOGIN roles granted membership in these roles).
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cipher_runtime') THEN
                CREATE ROLE cipher_runtime NOLOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE NOSUPERUSER;
            END IF;
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'n8n_service') THEN
                CREATE ROLE n8n_service NOLOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE NOSUPERUSER;
            END IF;
        END $$;
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO cipher_runtime, n8n_service;")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.cipher_claim_role()
        RETURNS text LANGUAGE sql STABLE SET search_path = public, pg_temp
        AS $$ SELECT COALESCE(NULLIF(lower(current_setting('app.actor_role', true)), ''), ''); $$;
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.cipher_claim_actor_id()
        RETURNS text LANGUAGE sql STABLE SET search_path = public, pg_temp
        AS $$ SELECT COALESCE(NULLIF(current_setting('app.actor_id', true), ''), ''); $$;
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.cipher_claim_sensitive()
        RETURNS boolean LANGUAGE sql STABLE SET search_path = public, pg_temp
        AS $$ SELECT COALESCE(lower(current_setting('app.sensitive_clearance', true)) = 'true', false); $$;
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    op.execute("DROP INDEX IF EXISTS public.ix_root_incident_members_root_active")
    op.execute("DROP INDEX IF EXISTS public.ix_sla_alerts_grievance_id")
    op.execute("DROP INDEX IF EXISTS public.ix_grievances_created_at_desc")
    op.execute("DROP INDEX IF EXISTS public.ix_grievances_domain_status_created")
    if bind.dialect.name == "postgresql":
        op.execute("DROP FUNCTION IF EXISTS public.cipher_claim_sensitive();")
        op.execute("DROP FUNCTION IF EXISTS public.cipher_claim_actor_id();")
        op.execute("DROP FUNCTION IF EXISTS public.cipher_claim_role();")
