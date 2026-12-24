"""Add app_admin role, Policy Intelligence tables, candidate OPA rules, and system_escalations.

Revision ID: 0030_app_admin_policy_intel
Revises: 0029_cross_dept_admin_role
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0030_app_admin_policy_intel"
down_revision = "0029_cross_dept_admin_role"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "DROP CONSTRAINT IF EXISTS local_auth_users_role_check"
    )
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "ADD CONSTRAINT local_auth_users_role_check "
        "CHECK (role IN ('citizen', 'officer', 'district_admin', 'domain_admin', 'cross_department_admin', 'app_admin', 'developer'))"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.policy_documents (
            document_id     VARCHAR(64) PRIMARY KEY,
            title           VARCHAR(256) NOT NULL,
            department_code VARCHAR(64) NOT NULL,
            source_filename VARCHAR(256) NOT NULL,
            content_sha256  VARCHAR(64) NOT NULL,
            version         VARCHAR(32) NOT NULL DEFAULT 'v1.0.0',
            page_count      INTEGER NOT NULL DEFAULT 0,
            status          VARCHAR(32) NOT NULL DEFAULT 'INDEXED',
            uploaded_by     VARCHAR(256) NOT NULL,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.policy_document_chunks (
            chunk_id        VARCHAR(64) PRIMARY KEY,
            document_id     VARCHAR(64) NOT NULL REFERENCES public.policy_documents(document_id) ON DELETE CASCADE,
            page_number     INTEGER NOT NULL DEFAULT 1,
            chunk_index     INTEGER NOT NULL DEFAULT 0,
            chunk_kind      VARCHAR(32) NOT NULL DEFAULT 'PROCEDURAL_GUIDANCE',
            content         TEXT NOT NULL,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.policy_candidate_rules (
            rule_id          VARCHAR(64) PRIMARY KEY,
            document_id      VARCHAR(64) NOT NULL REFERENCES public.policy_documents(document_id) ON DELETE CASCADE,
            page_number      INTEGER NOT NULL DEFAULT 1,
            source_provision TEXT NOT NULL,
            rule_summary     VARCHAR(512) NOT NULL,
            rego_snippet     TEXT NOT NULL,
            policy_version   VARCHAR(32) NOT NULL DEFAULT 'v1.0.0',
            approval_status  VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            approved_by      VARCHAR(256),
            approved_at      TIMESTAMPTZ,
            validation_note  TEXT,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.system_escalations (
            escalation_id    VARCHAR(64) PRIMARY KEY,
            idempotency_key  VARCHAR(128) NOT NULL UNIQUE,
            grievance_id     VARCHAR(64),
            execution_id     VARCHAR(64),
            originating_agent VARCHAR(64) NOT NULL DEFAULT 'MASTER',
            stage            VARCHAR(64) NOT NULL DEFAULT 'orchestration',
            error_category   VARCHAR(64) NOT NULL,
            reason_code      VARCHAR(128) NOT NULL,
            confidence_value DOUBLE PRECISION,
            confidence_source VARCHAR(64),
            attempted_tool   VARCHAR(128),
            sanitized_error  TEXT,
            checkpoint_ref   VARCHAR(128),
            retryable        BOOLEAN NOT NULL DEFAULT TRUE,
            status           VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            admin_question   TEXT,
            admin_response   TEXT,
            resolved_by      VARCHAR(256),
            resolved_at      TIMESTAMPTZ,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.system_escalations")
    op.execute("DROP TABLE IF EXISTS public.policy_candidate_rules")
    op.execute("DROP TABLE IF EXISTS public.policy_document_chunks")
    op.execute("DROP TABLE IF EXISTS public.policy_documents")
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "DROP CONSTRAINT IF EXISTS local_auth_users_role_check"
    )
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "ADD CONSTRAINT local_auth_users_role_check "
        "CHECK (role IN ('citizen', 'officer', 'district_admin', 'domain_admin', 'cross_department_admin', 'developer'))"
    )
