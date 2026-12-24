"""Phase 1-9 additive schema: Category Master, Policy Master, Policy Decisions, Duplicate Detection, Actions, Disputes, SLA Alerts.

Revision ID: 0018_cipher_agentic_master
Revises: 0017_case_memory_sec_idx
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0018_cipher_agentic_master"
down_revision = "0017_case_memory_sec_idx"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_category_master (
            category_entry_id VARCHAR(128) PRIMARY KEY,
            category_id VARCHAR(64) NOT NULL,
            category_code VARCHAR(64) NOT NULL,
            subcategory_id VARCHAR(128) NOT NULL,
            subcategory_code VARCHAR(128) NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            classification_guidance TEXT NOT NULL DEFAULT '',
            secondary_domains_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            required_fields_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            optional_fields_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            sensitive_by_default BOOLEAN NOT NULL DEFAULT FALSE,
            identity_hiding_by_default BOOLEAN NOT NULL DEFAULT FALSE,
            human_review_conditions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            min_confidence DOUBLE PRECISION NOT NULL DEFAULT 0.75,
            allowed_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            prohibited_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            department_code VARCHAR(128) NOT NULL DEFAULT 'UNCONFIGURED',
            default_assignee VARCHAR(128),
            sla_hours INTEGER,
            sla_calendar_mode VARCHAR(32) NOT NULL DEFAULT 'UNCONFIGURED',
            priority_default VARCHAR(32) NOT NULL DEFAULT 'MEDIUM',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            approval_status VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            version VARCHAR(32) NOT NULL DEFAULT 'v1.0.0',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_ccm_cat_sub ON public.cipher_category_master (category_code, subcategory_code);")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_policy_master (
            policy_id VARCHAR(128) PRIMARY KEY,
            policy_version VARCHAR(32) NOT NULL,
            category_code VARCHAR(64) NOT NULL,
            subcategory_code VARCHAR(128),
            sensitive_required BOOLEAN NOT NULL DEFAULT FALSE,
            identity_hiding_required BOOLEAN NOT NULL DEFAULT FALSE,
            human_review_required BOOLEAN NOT NULL DEFAULT TRUE,
            min_confidence DOUBLE PRECISION NOT NULL DEFAULT 0.75,
            auto_assign_eligible BOOLEAN NOT NULL DEFAULT FALSE,
            auto_resolve_eligible BOOLEAN NOT NULL DEFAULT FALSE,
            auto_close_prohibited BOOLEAN NOT NULL DEFAULT TRUE,
            allowed_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            prohibited_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            required_obligations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            approval_status VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            created_by VARCHAR(128) NOT NULL DEFAULT 'system',
            approved_by VARCHAR(128),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.policy_decisions (
            decision_id VARCHAR(64) PRIMARY KEY,
            grievance_id VARCHAR(64) NOT NULL,
            trace_id VARCHAR(64) NOT NULL,
            decision VARCHAR(48) NOT NULL,
            policy_version VARCHAR(32) NOT NULL,
            category_master_version VARCHAR(32) NOT NULL,
            sensitive BOOLEAN NOT NULL DEFAULT FALSE,
            identity_hiding BOOLEAN NOT NULL DEFAULT FALSE,
            human_review_required BOOLEAN NOT NULL DEFAULT TRUE,
            allowed_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            blocked_actions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            required_obligations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            reason_codes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            decision_rationale TEXT NOT NULL DEFAULT '',
            actor_id VARCHAR(128) NOT NULL DEFAULT 'system',
            actor_role VARCHAR(64) NOT NULL DEFAULT 'system',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_pd_grievance ON public.policy_decisions (grievance_id);")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.live_grievance_embeddings (
            grievance_id VARCHAR(64) PRIMARY KEY
                REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            domain_id VARCHAR(64) NOT NULL,
            subgroup_id VARCHAR(128),
            access_scope VARCHAR(64) NOT NULL DEFAULT 'CIPHER_INTERNAL',
            text_hash VARCHAR(64) NOT NULL,
            embedding_model VARCHAR(128) NOT NULL DEFAULT 'bge-m3',
            embedding vector(1024) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.root_incidents (
            root_incident_id VARCHAR(64) PRIMARY KEY,
            relationship_type VARCHAR(32) NOT NULL,
            primary_domain VARCHAR(64) NOT NULL,
            confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
            human_approval_status VARCHAR(32) NOT NULL DEFAULT 'PENDING_REVIEW',
            evidence_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.root_incident_members (
            id SERIAL PRIMARY KEY,
            root_incident_id VARCHAR(64) NOT NULL REFERENCES public.root_incidents(root_incident_id) ON DELETE CASCADE,
            grievance_id VARCHAR(64) NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            relationship_type VARCHAR(32) NOT NULL,
            similarity_score DOUBLE PRECISION,
            active BOOLEAN NOT NULL DEFAULT TRUE,
            removed_reason TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_rim_grievance ON public.root_incident_members (grievance_id);")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.agent_action_executions (
            action_id VARCHAR(64) PRIMARY KEY,
            idempotency_key VARCHAR(128) NOT NULL UNIQUE,
            grievance_id VARCHAR(64) NOT NULL,
            trace_id VARCHAR(64) NOT NULL,
            action_type VARCHAR(64) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'PROPOSED',
            actor_id VARCHAR(128) NOT NULL DEFAULT 'AI_SYSTEM',
            actor_role VARCHAR(64) NOT NULL DEFAULT 'system',
            policy_decision_id VARCHAR(64),
            inputs_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_aae_grievance ON public.agent_action_executions (grievance_id);")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.grievance_disputes (
            dispute_id VARCHAR(64) PRIMARY KEY,
            grievance_id VARCHAR(64) NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            citizen_id VARCHAR(128) NOT NULL,
            reason TEXT NOT NULL,
            evidence_refs_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            previous_status VARCHAR(32) NOT NULL,
            previous_resolution_summary TEXT,
            status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.sla_alerts (
            alert_id VARCHAR(64) PRIMARY KEY,
            grievance_id VARCHAR(64) NOT NULL,
            sla_deadline TIMESTAMPTZ,
            remaining_seconds INTEGER,
            estimated_risk VARCHAR(32) NOT NULL,
            contributing_factors_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            recommended_action VARCHAR(64) NOT NULL,
            ruleset_version VARCHAR(32) NOT NULL DEFAULT 'sla-rules-v1.0',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    # Enable RLS on sensitive new tables
    for tbl in (
        "cipher_category_master",
        "cipher_policy_master",
        "policy_decisions",
        "live_grievance_embeddings",
        "root_incidents",
        "root_incident_members",
        "agent_action_executions",
        "grievance_disputes",
        "sla_alerts",
    ):
        op.execute(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for tbl in (
        "sla_alerts",
        "grievance_disputes",
        "agent_action_executions",
        "root_incident_members",
        "root_incidents",
        "live_grievance_embeddings",
        "policy_decisions",
        "cipher_policy_master",
        "cipher_category_master",
    ):
        op.execute(f"DROP TABLE IF EXISTS public.{tbl};")
