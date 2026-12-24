"""Allow cross_department_admin role in local_auth_users_role_check.

Revision ID: 0029_cross_dept_admin_role
Revises: 0028_local_dev_auth
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0029_cross_dept_admin_role"
down_revision = "0028_local_dev_auth"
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
        "CHECK (role IN ('citizen', 'officer', 'district_admin', 'domain_admin', 'cross_department_admin', 'developer'))"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "DROP CONSTRAINT IF EXISTS local_auth_users_role_check"
    )
    op.execute(
        "ALTER TABLE public.local_auth_users "
        "ADD CONSTRAINT local_auth_users_role_check "
        "CHECK (role IN ('citizen', 'officer', 'district_admin', 'domain_admin', 'developer'))"
    )
