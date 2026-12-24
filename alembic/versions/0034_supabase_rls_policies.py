"""Add non-owner RLS policies for grievances, evidence_records, and enable RLS on remaining public tables.

Revision ID: 0034_supabase_rls_policies
Revises: 0033_admin_perf_evidence_rls
Create Date: 2026-12-24

All operations are strictly ADDITIVE and idempotent (zero drops, zero table
recreations, zero row mutations). Follows `app/db/runtime_context.py` session
claim contract (`app.actor_role`, `app.actor_id`, `app.allowed_domains`,
`app.sensitive_clearance`).
"""

from __future__ import annotations

from alembic import op

revision = "0034_supabase_rls_policies"
down_revision = "0033_admin_perf_evidence_rls"
branch_labels = None
depends_on = None

_BACKEND_ENABLE_RLS_TABLES = (
    "canonical_conversation_links",
    "channel_link_challenges",
    "cipher_departments",
    "cipher_officers",
    "cipher_resolution_proposals",
    "cipher_work_orders",
    "citizen_channel_identities",
    "delivery_outbox",
    "evidence_extractions",
    "grievance_confirmation_challenges",
    "grievance_draft_revisions",
    "grievance_field_values",
    "grievance_match_events",
    "grievance_status_events",
    "local_auth_refresh_tokens",
    "local_auth_revoked_jti",
    "local_auth_users",
    "master_continuation_jobs",
    "master_credential_revocations",
    "master_security_control_state",
    "policy_candidate_rules",
    "policy_document_chunks",
    "policy_document_conflicts",
    "policy_documents",
    "predictive_alert_events",
    "predictive_assessments",
    "predictive_sla_configs",
    "processing_failures",
    "system_escalations",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Additive helper matching app/db/runtime_context.py (`app.allowed_domains`)
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.cipher_claim_allowed_domains()
        RETURNS text[] LANGUAGE sql STABLE SET search_path = public, pg_temp
        AS $$
            SELECT CASE
                WHEN NULLIF(current_setting('app.allowed_domains', true), '') IS NULL THEN ARRAY[]::text[]
                ELSE string_to_array(upper(current_setting('app.allowed_domains', true)), ',')
            END;
        $$;
        """
    )

    # 2. Non-owner RLS policies for public.conversations (required for citizen ownership lookups)
    op.execute("ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS conversations_backend_owner ON public.conversations;")
    op.execute(
        """
        CREATE POLICY conversations_backend_owner ON public.conversations
        FOR ALL
        USING (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]))
        WITH CHECK (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]));
        """
    )
    op.execute("DROP POLICY IF EXISTS conversations_runtime_select ON public.conversations;")
    op.execute(
        """
        CREATE POLICY conversations_runtime_select ON public.conversations
        FOR SELECT
        USING (
            CURRENT_USER = 'cipher_runtime'::name
            AND (
                (
                    public.cipher_claim_role() = 'citizen'
                    AND conversations.external_user_id = public.cipher_claim_actor_id()
                )
                OR public.cipher_claim_role() = ANY (ARRAY[
                    'admin', 'district_admin', 'cybercrime_admin', 'online_fraud_admin',
                    'women_safety_admin', 'child_safety_admin', 'supervisor',
                    'intake_officer', 'investigator', 'restricted_specialist', 'auditor'
                ])
            )
        );
        """
    )

    # 3. Non-owner RLS policies for public.grievances
    op.execute("ALTER TABLE public.grievances ENABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS grievances_backend_owner ON public.grievances;")
    op.execute(
        """
        CREATE POLICY grievances_backend_owner ON public.grievances
        FOR ALL
        USING (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]))
        WITH CHECK (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]));
        """
    )
    op.execute("DROP POLICY IF EXISTS grievances_runtime_select ON public.grievances;")
    op.execute(
        """
        CREATE POLICY grievances_runtime_select ON public.grievances
        FOR SELECT
        USING (
            CURRENT_USER = 'cipher_runtime'::name
            AND (
                -- Citizen can only view grievances tied to their own conversation/actor ref
                (
                    public.cipher_claim_role() = 'citizen'
                    AND EXISTS (
                        SELECT 1 FROM public.conversations cv
                        WHERE cv.conversation_id = grievances.conversation_id
                          AND cv.external_user_id = public.cipher_claim_actor_id()
                    )
                )
                -- Department / district / specialist roles scoped by allowed_domains + sensitive clearance
                OR (
                    public.cipher_claim_role() = ANY (ARRAY[
                        'admin', 'district_admin', 'cybercrime_admin', 'online_fraud_admin',
                        'women_safety_admin', 'child_safety_admin', 'supervisor',
                        'intake_officer', 'investigator', 'restricted_specialist', 'auditor'
                    ])
                    AND (
                        upper(COALESCE(grievances.domain_id, '')) = ANY (public.cipher_claim_allowed_domains())
                    )
                    AND (
                        COALESCE(grievances.sensitivity_flag, false) = false
                        OR upper(COALESCE(grievances.domain_id, '')) NOT IN ('WOMEN_SAFETY', 'CHILD_SAFETY')
                        OR public.cipher_claim_sensitive() = true
                        OR public.cipher_claim_role() = 'restricted_specialist'
                    )
                )
            )
        );
        """
    )
    op.execute("DROP POLICY IF EXISTS grievances_runtime_insert ON public.grievances;")
    op.execute(
        """
        CREATE POLICY grievances_runtime_insert ON public.grievances
        FOR INSERT
        WITH CHECK (
            CURRENT_USER = ANY (ARRAY['cipher_runtime'::name, 'n8n_service'::name])
            AND public.cipher_claim_role() = ANY (ARRAY['citizen', 'intake_officer', 'n8n_service'])
        );
        """
    )

    # 3. Non-owner RLS policies for public.evidence_records
    op.execute("ALTER TABLE public.evidence_records ENABLE ROW LEVEL SECURITY;")
    op.execute("DROP POLICY IF EXISTS evidence_records_backend_owner ON public.evidence_records;")
    op.execute(
        """
        CREATE POLICY evidence_records_backend_owner ON public.evidence_records
        FOR ALL
        USING (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]))
        WITH CHECK (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]));
        """
    )
    op.execute("DROP POLICY IF EXISTS evidence_records_runtime_select ON public.evidence_records;")
    op.execute(
        """
        CREATE POLICY evidence_records_runtime_select ON public.evidence_records
        FOR SELECT
        USING (
            CURRENT_USER = 'cipher_runtime'::name
            AND (
                -- Citizen may only read evidence they uploaded themselves
                (
                    public.cipher_claim_role() = 'citizen'
                    AND evidence_records.uploaded_by_ref = public.cipher_claim_actor_id()
                )
                -- Authorized backend operators scoped by access_scope & clearance
                OR (
                    public.cipher_claim_role() = ANY (ARRAY[
                        'admin', 'district_admin', 'cybercrime_admin', 'online_fraud_admin',
                        'women_safety_admin', 'child_safety_admin', 'supervisor',
                        'intake_officer', 'investigator', 'restricted_specialist', 'auditor'
                    ])
                    AND (
                        COALESCE(evidence_records.access_scope, 'internal') <> 'restricted_specialist'
                        OR public.cipher_claim_role() = 'restricted_specialist'
                        OR public.cipher_claim_sensitive() = true
                    )
                )
            )
        );
        """
    )
    op.execute("DROP POLICY IF EXISTS evidence_records_runtime_insert ON public.evidence_records;")
    op.execute(
        """
        CREATE POLICY evidence_records_runtime_insert ON public.evidence_records
        FOR INSERT
        WITH CHECK (
            CURRENT_USER = ANY (ARRAY['cipher_runtime'::name, 'n8n_service'::name])
            AND public.cipher_claim_role() = ANY (ARRAY['citizen', 'intake_officer', 'n8n_service'])
        );
        """
    )

    # 4. Enable RLS on all remaining unprotected public tables (backend-only default, zero anon exposure)
    for tbl in _BACKEND_ENABLE_RLS_TABLES:
        pol_name = f"{tbl}_backend_owner"
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = '{tbl}'
                ) THEN
                    ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;
                    DROP POLICY IF EXISTS {pol_name} ON public.{tbl};
                    CREATE POLICY {pol_name} ON public.{tbl}
                    FOR ALL
                    USING (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]))
                    WITH CHECK (CURRENT_USER = ANY (ARRAY['postgres'::name, 'service_role'::name]));
                END IF;
            END $$;
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for tbl in _BACKEND_ENABLE_RLS_TABLES:
        pol_name = f"{tbl}_backend_owner"
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = '{tbl}'
                ) THEN
                    DROP POLICY IF EXISTS {pol_name} ON public.{tbl};
                    ALTER TABLE public.{tbl} DISABLE ROW LEVEL SECURITY;
                END IF;
            END $$;
            """
        )

    for pol in (
        "evidence_records_runtime_insert",
        "evidence_records_runtime_select",
        "evidence_records_backend_owner",
    ):
        op.execute(f"DROP POLICY IF EXISTS {pol} ON public.evidence_records;")
    for pol in (
        "grievances_runtime_insert",
        "grievances_runtime_select",
        "grievances_backend_owner",
    ):
        op.execute(f"DROP POLICY IF EXISTS {pol} ON public.grievances;")
    for pol in (
        "conversations_runtime_select",
        "conversations_backend_owner",
    ):
        op.execute(f"DROP POLICY IF EXISTS {pol} ON public.conversations;")

    op.execute("DROP FUNCTION IF EXISTS public.cipher_claim_allowed_domains();")
