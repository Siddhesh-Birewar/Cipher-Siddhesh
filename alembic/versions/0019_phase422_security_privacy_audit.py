"""Phase 4.2.2: Least-privilege runtime DB role, RLS policies, and append-only audit triggers.

Revision ID: 0019_phase422_sec_audit
Revises: 0018_cipher_agentic_master
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0019_phase422_sec_audit"
down_revision = "0018_cipher_agentic_master"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Create dedicated non-superuser, NOBYPASSRLS runtime role (switchable via SET LOCAL ROLE).
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cipher_runtime') THEN
                CREATE ROLE cipher_runtime NOLOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE NOSUPERUSER;
            END IF;
        END $$;
        """
    )
    op.execute("GRANT cipher_runtime TO postgres;")
    op.execute("GRANT USAGE ON SCHEMA public TO cipher_runtime;")

    # Least-privilege table grants
    op.execute(
        """
        GRANT SELECT ON
            public.case_memory_documents,
            public.case_memory_embeddings,
            public.cipher_category_master,
            public.cipher_policy_master
        TO cipher_runtime;
        """
    )
    op.execute(
        """
        GRANT SELECT, INSERT ON
            public.policy_decisions,
            public.audit_events
        TO cipher_runtime;
        """
    )
    op.execute("GRANT USAGE, SELECT ON SEQUENCE public.audit_events_id_seq TO cipher_runtime;")

    # Deny UPDATE/DELETE/TRUNCATE on append-only audit tables
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON public.policy_decisions, public.audit_events FROM cipher_runtime;")
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON public.policy_decisions, public.audit_events FROM PUBLIC;")

    # 2. Strengthen RLS policies on Case Memory, Policy Master, and Audit tables.
    for tbl in (
        "case_memory_documents",
        "case_memory_embeddings",
        "cipher_category_master",
        "cipher_policy_master",
        "policy_decisions",
        "audit_events",
    ):
        op.execute(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;")

    op.execute("DROP POLICY IF EXISTS cm_docs_backend_read ON public.case_memory_documents;")
    op.execute("DROP POLICY IF EXISTS cm_emb_backend_read ON public.case_memory_embeddings;")

    op.execute(
        """
        CREATE POLICY cm_docs_backend_read ON public.case_memory_documents
        FOR SELECT
        USING (
            current_user IN ('postgres', 'service_role')
            OR (
                current_user = 'cipher_runtime'
                AND is_holdout = FALSE
                AND is_negative_eval = FALSE
                AND (
                    (
                        access_scope = 'CIPHER_INTERNAL'
                        AND current_setting('app.case_memory_role', true) IN (
                            'citizen', 'grievance_officer', 'system',
                            'women_safety_officer', 'restricted_specialist', 'investigator', 'admin'
                        )
                    )
                    OR (
                        access_scope = 'RESTRICTED_WOMEN_SAFETY'
                        AND current_setting('app.case_memory_role', true) IN (
                            'women_safety_officer', 'restricted_specialist', 'investigator', 'admin'
                        )
                    )
                )
            )
        );
        """
    )

    op.execute(
        """
        CREATE POLICY cm_emb_backend_read ON public.case_memory_embeddings
        FOR SELECT
        USING (
            current_user IN ('postgres', 'service_role')
            OR (
                current_user = 'cipher_runtime'
                AND is_holdout = FALSE
                AND is_negative_eval = FALSE
                AND (
                    (
                        access_scope = 'CIPHER_INTERNAL'
                        AND current_setting('app.case_memory_role', true) IN (
                            'citizen', 'grievance_officer', 'system',
                            'women_safety_officer', 'restricted_specialist', 'investigator', 'admin'
                        )
                    )
                    OR (
                        access_scope = 'RESTRICTED_WOMEN_SAFETY'
                        AND current_setting('app.case_memory_role', true) IN (
                            'women_safety_officer', 'restricted_specialist', 'investigator', 'admin'
                        )
                    )
                )
            )
        );
        """
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='cipher_category_master' AND policyname='ccm_runtime_select') THEN
                CREATE POLICY ccm_runtime_select ON public.cipher_category_master
                FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='cipher_policy_master' AND policyname='cpm_runtime_select') THEN
                CREATE POLICY cpm_runtime_select ON public.cipher_policy_master
                FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='cipher_policy_master' AND policyname='cpm_admin_write') THEN
                CREATE POLICY cpm_admin_write ON public.cipher_policy_master
                FOR ALL USING (current_user IN ('postgres', 'service_role'))
                WITH CHECK (current_user IN ('postgres', 'service_role'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='policy_decisions' AND policyname='pd_runtime_append_read') THEN
                CREATE POLICY pd_runtime_append_read ON public.policy_decisions
                FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='policy_decisions' AND policyname='pd_runtime_insert') THEN
                CREATE POLICY pd_runtime_insert ON public.policy_decisions
                FOR INSERT WITH CHECK (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='audit_events' AND policyname='ae_runtime_append_read') THEN
                CREATE POLICY ae_runtime_append_read ON public.audit_events
                FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;

            IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname='public' AND tablename='audit_events' AND policyname='ae_runtime_insert') THEN
                CREATE POLICY ae_runtime_insert ON public.audit_events
                FOR INSERT WITH CHECK (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
            END IF;
        END $$;
        """
    )

    # 3. Append-only database triggers on policy_decisions and audit_events (defense-in-depth).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.cipher_reject_audit_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'APPEND_ONLY_VIOLATION: % on %.% is prohibited', TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME;
        END;
        $$;
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_policy_decisions_append_only ON public.policy_decisions;")
    op.execute(
        """
        CREATE TRIGGER trg_policy_decisions_append_only
        BEFORE UPDATE OR DELETE ON public.policy_decisions
        FOR EACH ROW EXECUTE FUNCTION public.cipher_reject_audit_mutation();
        """
    )
    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON public.audit_events;")
    op.execute(
        """
        CREATE TRIGGER trg_audit_events_append_only
        BEFORE UPDATE OR DELETE ON public.audit_events
        FOR EACH ROW EXECUTE FUNCTION public.cipher_reject_audit_mutation();
        """
    )

    # 4. Refresh planner statistics for partial IVFFlat indexes.
    op.execute("ANALYZE public.case_memory_embeddings;")
    op.execute("ANALYZE public.case_memory_documents;")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON public.audit_events;")
    op.execute("DROP TRIGGER IF EXISTS trg_policy_decisions_append_only ON public.policy_decisions;")
    op.execute("DROP FUNCTION IF EXISTS public.cipher_reject_audit_mutation();")

    for tbl, pol in (
        ("audit_events", "ae_runtime_insert"),
        ("audit_events", "ae_runtime_append_read"),
        ("policy_decisions", "pd_runtime_insert"),
        ("policy_decisions", "pd_runtime_append_read"),
        ("cipher_policy_master", "cpm_admin_write"),
        ("cipher_policy_master", "cpm_runtime_select"),
        ("cipher_category_master", "ccm_runtime_select"),
    ):
        op.execute(f"DROP POLICY IF EXISTS {pol} ON public.{tbl};")
