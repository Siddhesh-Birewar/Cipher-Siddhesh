"""Add local development authentication tables (users, hashed refresh tokens, revoked JTIs).

Revision ID: 0028_local_dev_auth
Revises: 0027_master_security_controls
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0028_local_dev_auth"
down_revision = "0027_master_security_controls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    if dialect == "postgresql":
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS public.local_auth_users (
                user_id               VARCHAR(64) PRIMARY KEY,
                email                 VARCHAR(254) NOT NULL UNIQUE,
                full_name             VARCHAR(160) NOT NULL,
                role                  VARCHAR(32) NOT NULL DEFAULT 'citizen'
                    CHECK (role IN ('citizen', 'officer', 'district_admin', 'domain_admin', 'developer')),
                password_hash         TEXT NOT NULL,
                allowed_domains_json  TEXT NOT NULL DEFAULT '[]',
                department_code       VARCHAR(64),
                jurisdiction_scope    VARCHAR(128),
                sensitive_clearance   BOOLEAN NOT NULL DEFAULT FALSE,
                is_active             BOOLEAN NOT NULL DEFAULT TRUE,
                email_verified        BOOLEAN NOT NULL DEFAULT TRUE,
                created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_local_auth_users_role ON public.local_auth_users (role, is_active)"
        )
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS public.local_auth_refresh_tokens (
                token_id              VARCHAR(64) PRIMARY KEY,
                user_id               VARCHAR(64) NOT NULL
                    REFERENCES public.local_auth_users(user_id) ON DELETE CASCADE,
                token_hash            VARCHAR(128) NOT NULL UNIQUE,
                family_id             VARCHAR(64) NOT NULL,
                expires_at            TIMESTAMPTZ NOT NULL,
                revoked_at            TIMESTAMPTZ,
                replaced_by_token_id  VARCHAR(64),
                created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_local_auth_rt_user_family ON public.local_auth_refresh_tokens (user_id, family_id)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_local_auth_rt_expires ON public.local_auth_refresh_tokens (expires_at)"
        )
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS public.local_auth_revoked_jti (
                jti         VARCHAR(64) PRIMARY KEY,
                user_id     VARCHAR(64) NOT NULL,
                expires_at  TIMESTAMPTZ NOT NULL,
                revoked_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_local_auth_jti_exp ON public.local_auth_revoked_jti (expires_at)"
        )
    else:
        op.create_table(
            "local_auth_users",
            sa.Column("user_id", sa.String(64), primary_key=True),
            sa.Column("email", sa.String(254), nullable=False, unique=True),
            sa.Column("full_name", sa.String(160), nullable=False),
            sa.Column("role", sa.String(32), nullable=False, server_default="citizen"),
            sa.Column("password_hash", sa.Text(), nullable=False),
            sa.Column("allowed_domains_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("department_code", sa.String(64), nullable=True),
            sa.Column("jurisdiction_scope", sa.String(128), nullable=True),
            sa.Column("sensitive_clearance", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_local_auth_users_role", "local_auth_users", ["role", "is_active"])
        op.create_table(
            "local_auth_refresh_tokens",
            sa.Column("token_id", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(64), sa.ForeignKey("local_auth_users.user_id", ondelete="CASCADE"), nullable=False),
            sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
            sa.Column("family_id", sa.String(64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_token_id", sa.String(64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_local_auth_rt_user_family", "local_auth_refresh_tokens", ["user_id", "family_id"])
        op.create_index("ix_local_auth_rt_expires", "local_auth_refresh_tokens", ["expires_at"])
        op.create_table(
            "local_auth_revoked_jti",
            sa.Column("jti", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(64), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_local_auth_jti_exp", "local_auth_revoked_jti", ["expires_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for stmt in (
            "DROP INDEX IF EXISTS public.ix_local_auth_jti_exp",
            "DROP TABLE IF EXISTS public.local_auth_revoked_jti",
            "DROP INDEX IF EXISTS public.ix_local_auth_rt_expires",
            "DROP INDEX IF EXISTS public.ix_local_auth_rt_user_family",
            "DROP TABLE IF EXISTS public.local_auth_refresh_tokens",
            "DROP INDEX IF EXISTS public.ix_local_auth_users_role",
            "DROP TABLE IF EXISTS public.local_auth_users",
        ):
            op.execute(stmt)
    else:
        op.drop_index("ix_local_auth_jti_exp", table_name="local_auth_revoked_jti")
        op.drop_table("local_auth_revoked_jti")
        op.drop_index("ix_local_auth_rt_expires", table_name="local_auth_refresh_tokens")
        op.drop_index("ix_local_auth_rt_user_family", table_name="local_auth_refresh_tokens")
        op.drop_table("local_auth_refresh_tokens")
        op.drop_index("ix_local_auth_users_role", table_name="local_auth_users")
        op.drop_table("local_auth_users")
