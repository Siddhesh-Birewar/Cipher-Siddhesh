"""Phase 5.1: Enforce single canonical active root incident membership per grievance.

Revision ID: 0021_phase51_canonical_rim
Revises: 0020_phase5_dup_detection
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0021_phase51_canonical_rim"
down_revision = "0020_phase5_dup_detection"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # Fail safely if unexpected duplicate active memberships already exist
    op.execute(
        """
        DO $$
        DECLARE
            conflict_cnt INTEGER;
        BEGIN
            SELECT count(*) INTO conflict_cnt FROM (
                SELECT grievance_id
                FROM public.root_incident_members
                WHERE active = TRUE
                GROUP BY grievance_id
                HAVING count(*) > 1
            ) t;
            IF conflict_cnt > 0 THEN
                RAISE EXCEPTION 'Cannot add uq_rim_one_active_root_per_grievance: % conflicting grievances found', conflict_cnt;
            END IF;
        END $$;
        """
    )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_rim_one_active_root_per_grievance
        ON public.root_incident_members (grievance_id)
        WHERE active = TRUE;
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP INDEX IF EXISTS public.uq_rim_one_active_root_per_grievance;")
