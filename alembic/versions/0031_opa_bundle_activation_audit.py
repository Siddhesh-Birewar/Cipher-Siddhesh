"""Extend policy_candidate_rules with atomic OPA bundle activation & rollback audit fields.

Revision ID: 0031_opa_bundle_activation
Revises: 0030_app_admin_policy_intel
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0031_opa_bundle_activation"
down_revision = "0030_app_admin_policy_intel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS active_version VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS bundle_path TEXT")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS opa_policy_id VARCHAR(128)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS activated_by VARCHAR(256)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS activated_at TIMESTAMPTZ")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS runtime_verification_status VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS runtime_verification_note TEXT")
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS rollback_history_json JSONB NOT NULL DEFAULT '[]'::jsonb"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS rollback_history_json")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS runtime_verification_note")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS runtime_verification_status")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS activated_at")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS activated_by")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS opa_policy_id")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS bundle_path")
    op.execute("ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS active_version")
