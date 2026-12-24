"""Phase 5: Duplicate Detection & Incident Grouping additive constraints and match events.

Revision ID: 0020_phase5_dup_detection
Revises: 0019_phase422_sec_audit
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0020_phase5_dup_detection"
down_revision = "0019_phase422_sec_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Prevent duplicate memberships of the same grievance in the same root incident.
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'uq_rim_incident_grievance'
            ) THEN
                ALTER TABLE public.root_incident_members
                ADD CONSTRAINT uq_rim_incident_grievance UNIQUE (root_incident_id, grievance_id);
            END IF;
        END $$;
        """
    )

    # 2. Index active grievance embeddings by domain and access scope.
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_lge_domain_scope
        ON public.live_grievance_embeddings (domain_id, access_scope, embedding_model);
        """
    )

    # 3. Create append-only match decision audit table.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.grievance_match_events (
            match_event_id VARCHAR(64) PRIMARY KEY,
            idempotency_key VARCHAR(128) NOT NULL UNIQUE,
            grievance_id VARCHAR(64) NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            root_incident_id VARCHAR(64) REFERENCES public.root_incidents(root_incident_id) ON DELETE SET NULL,
            candidate_grievance_ids_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            relationship_type VARCHAR(32) NOT NULL,
            confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            decision_status VARCHAR(32) NOT NULL,
            signals_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            reason_codes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            explanation TEXT NOT NULL DEFAULT '',
            embedding_model VARCHAR(128) NOT NULL DEFAULT 'bge-m3',
            trace_id VARCHAR(64) NOT NULL,
            audit_actor VARCHAR(128) NOT NULL DEFAULT 'AI_SYSTEM',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_gme_grievance
        ON public.grievance_match_events (grievance_id);
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_gme_incident
        ON public.grievance_match_events (root_incident_id);
        """
    )

    # 4. Defense-in-depth grants and append-only trigger for match events.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cipher_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON public.root_incidents TO cipher_runtime;
                GRANT SELECT, INSERT ON public.root_incident_members TO cipher_runtime;
                GRANT SELECT, INSERT ON public.live_grievance_embeddings TO cipher_runtime;
                GRANT SELECT, INSERT ON public.grievance_match_events TO cipher_runtime;
                GRANT USAGE, SELECT ON SEQUENCE public.root_incident_members_id_seq TO cipher_runtime;
                REVOKE UPDATE, DELETE, TRUNCATE ON public.grievance_match_events FROM cipher_runtime;
            END IF;
        END $$;
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_grievance_match_events_append_only ON public.grievance_match_events;")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_proc WHERE proname = 'cipher_reject_audit_mutation') THEN
                CREATE TRIGGER trg_grievance_match_events_append_only
                BEFORE UPDATE OR DELETE ON public.grievance_match_events
                FOR EACH ROW EXECUTE FUNCTION public.cipher_reject_audit_mutation();
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP TRIGGER IF EXISTS trg_grievance_match_events_append_only ON public.grievance_match_events;")
    op.execute("DROP TABLE IF EXISTS public.grievance_match_events;")
    op.execute("DROP INDEX IF EXISTS public.ix_lge_domain_scope;")
    op.execute("ALTER TABLE public.root_incident_members DROP CONSTRAINT IF EXISTS uq_rim_incident_grievance;")
