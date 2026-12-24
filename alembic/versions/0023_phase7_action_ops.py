"""Phase 7-10: Action Orchestrator, governed Department/Officer Masters, Work Orders, and Resolution Proposals.

Revision ID: 0023_phase7_action_ops
Revises: 0022_phase6_predictive
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0023_phase7_action_ops"
down_revision = "0022_phase6_predictive"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Governed Department Master (starts EMPTY — zero fabricated departments)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_departments (
            department_code       VARCHAR(64) PRIMARY KEY,
            department_name       VARCHAR(255) NOT NULL,
            supported_domains_json TEXT NOT NULL DEFAULT '[]',
            supported_subcategories_json TEXT NOT NULL DEFAULT '[]',
            jurisdiction_scope    VARCHAR(128) NOT NULL DEFAULT 'UNCONFIGURED',
            is_active             BOOLEAN NOT NULL DEFAULT TRUE,
            approval_status       VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            approved_by           VARCHAR(128),
            provenance            VARCHAR(128) NOT NULL DEFAULT 'CIPHER_ADMIN_GOVERNED',
            version               VARCHAR(32) NOT NULL DEFAULT '1.0',
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    # 2. Governed Officer Master (starts EMPTY — zero fictional personas)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_officers (
            officer_id            VARCHAR(96) PRIMARY KEY,
            identity_ref          VARCHAR(255) NOT NULL UNIQUE,
            display_name          VARCHAR(255) NOT NULL,
            department_code       VARCHAR(64) REFERENCES public.cipher_departments(department_code) ON DELETE SET NULL,
            allowed_domains_json  TEXT NOT NULL DEFAULT '[]',
            jurisdiction_scope    VARCHAR(128) NOT NULL DEFAULT 'UNCONFIGURED',
            sensitive_clearance   BOOLEAN NOT NULL DEFAULT FALSE,
            capacity_limit        INTEGER CHECK (capacity_limit IS NULL OR capacity_limit > 0),
            is_active             BOOLEAN NOT NULL DEFAULT TRUE,
            approval_status       VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            approved_by           VARCHAR(128),
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    # 3. Structured Work Orders (independent per grievance even when linked to a root incident)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_work_orders (
            work_order_id         VARCHAR(96) PRIMARY KEY,
            grievance_id          VARCHAR(64) NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            root_incident_id      VARCHAR(96),
            department_code       VARCHAR(64),
            assigned_officer_id   VARCHAR(96),
            title                 VARCHAR(255) NOT NULL,
            description           TEXT NOT NULL,
            priority              VARCHAR(16) NOT NULL DEFAULT 'P3',
            status                VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            due_at                TIMESTAMPTZ,
            created_by            VARCHAR(128) NOT NULL,
            policy_decision_id    VARCHAR(96),
            trace_id              VARCHAR(96),
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_cipher_wo_gid_status
            ON public.cipher_work_orders (grievance_id, status);
        """
    )

    # 4. Separate Resolution Proposals (never conflated with permanent grievance closure)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.cipher_resolution_proposals (
            proposal_id           VARCHAR(96) PRIMARY KEY,
            grievance_id          VARCHAR(64) NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            proposed_by           VARCHAR(128) NOT NULL,
            proposal_source       VARCHAR(32) NOT NULL DEFAULT 'OFFICER',
            outcome_summary       TEXT NOT NULL,
            evidence_refs_json    TEXT NOT NULL DEFAULT '[]',
            policy_decision_id    VARCHAR(96),
            approval_status       VARCHAR(32) NOT NULL DEFAULT 'PENDING_HUMAN_APPROVAL',
            approved_by           VARCHAR(128),
            citizen_confirmation  VARCHAR(32) NOT NULL DEFAULT 'PENDING',
            citizen_response_note TEXT,
            trace_id              VARCHAR(96),
            created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_cipher_rp_gid_status
            ON public.cipher_resolution_proposals (grievance_id, approval_status);
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("DROP TABLE IF EXISTS public.cipher_resolution_proposals;")
    op.execute("DROP TABLE IF EXISTS public.cipher_work_orders;")
    op.execute("DROP TABLE IF EXISTS public.cipher_officers;")
    op.execute("DROP TABLE IF EXISTS public.cipher_departments;")
