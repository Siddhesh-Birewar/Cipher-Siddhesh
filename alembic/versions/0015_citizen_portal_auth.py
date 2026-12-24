"""Isolated citizen portal authentication profiles and ALTCHA replay protection.

Revision ID: 0015_citizen_portal_auth
Revises: 0014_unified_intake_engine
Create Date: 2026-12-16 10:45:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0015_citizen_portal_auth"
down_revision = "0014_unified_intake_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        for stmt in (
            """
            CREATE TABLE IF NOT EXISTS public.citizen_portal_profiles (
                auth_user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
                full_name TEXT NOT NULL,
                gender VARCHAR(16) NOT NULL CHECK (gender IN ('Male', 'Female', 'Transgender')),
                address TEXT NOT NULL,
                country_code VARCHAR(2) NOT NULL DEFAULT 'IN',
                state_code VARCHAR(16) NULL,
                district_code VARCHAR(64) NULL,
                postal_code VARCHAR(20) NOT NULL,
                mobile_number VARCHAR(24) NOT NULL,
                secondary_phone VARCHAR(24) NULL,
                profile_status VARCHAR(32) NOT NULL DEFAULT 'PENDING_ACTIVATION'
                    CHECK (profile_status IN ('PENDING_ACTIVATION', 'ACTIVE', 'SUSPENDED')),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT ck_cpp_india_address CHECK (
                    country_code <> 'IN'
                    OR (
                        state_code IS NOT NULL
                        AND district_code IS NOT NULL
                        AND postal_code ~ '^[1-9][0-9]{5}$'
                    )
                )
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_cpp_country_status ON public.citizen_portal_profiles (country_code, profile_status)",
            "ALTER TABLE public.citizen_portal_profiles ENABLE ROW LEVEL SECURITY",
            "DROP POLICY IF EXISTS citizen_portal_profiles_select_own ON public.citizen_portal_profiles",
            """
            CREATE POLICY citizen_portal_profiles_select_own
                ON public.citizen_portal_profiles
                FOR SELECT
                TO authenticated
                USING (auth.uid() = auth_user_id)
            """,
            "DROP POLICY IF EXISTS citizen_portal_profiles_update_own ON public.citizen_portal_profiles",
            """
            CREATE POLICY citizen_portal_profiles_update_own
                ON public.citizen_portal_profiles
                FOR UPDATE
                TO authenticated
                USING (auth.uid() = auth_user_id)
                WITH CHECK (auth.uid() = auth_user_id)
            """,
            "REVOKE ALL ON public.citizen_portal_profiles FROM anon",
            "REVOKE INSERT, DELETE ON public.citizen_portal_profiles FROM authenticated",
            "GRANT SELECT, UPDATE ON public.citizen_portal_profiles TO authenticated",
            """
            CREATE OR REPLACE FUNCTION public.cipher_protect_portal_profile_cols()
            RETURNS TRIGGER
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF auth.role() = 'authenticated' THEN
                    NEW.auth_user_id := OLD.auth_user_id;
                    NEW.profile_status := OLD.profile_status;
                    NEW.created_at := OLD.created_at;
                END IF;
                NEW.updated_at := NOW();
                RETURN NEW;
            END;
            $$
            """,
            "DROP TRIGGER IF EXISTS trg_cpp_protect_cols ON public.citizen_portal_profiles",
            """
            CREATE TRIGGER trg_cpp_protect_cols
                BEFORE UPDATE ON public.citizen_portal_profiles
                FOR EACH ROW
                EXECUTE FUNCTION public.cipher_protect_portal_profile_cols()
            """,
            """
            CREATE TABLE IF NOT EXISTS public.altcha_consumed_challenges (
                challenge VARCHAR(128) PRIMARY KEY,
                expires_at TIMESTAMPTZ NOT NULL,
                consumed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_acc_expires_at ON public.altcha_consumed_challenges (expires_at)",
            "ALTER TABLE public.altcha_consumed_challenges ENABLE ROW LEVEL SECURITY",
            "REVOKE ALL ON public.altcha_consumed_challenges FROM anon, authenticated",
        ):
            op.execute(stmt)
    else:
        op.create_table(
            "citizen_portal_profiles",
            sa.Column("auth_user_id", sa.String(length=36), primary_key=True),
            sa.Column("full_name", sa.Text(), nullable=False),
            sa.Column("gender", sa.String(length=16), nullable=False),
            sa.Column("address", sa.Text(), nullable=False),
            sa.Column("country_code", sa.String(length=2), nullable=False, server_default="IN"),
            sa.Column("state_code", sa.String(length=16), nullable=True),
            sa.Column("district_code", sa.String(length=64), nullable=True),
            sa.Column("postal_code", sa.String(length=20), nullable=False),
            sa.Column("mobile_number", sa.String(length=24), nullable=False),
            sa.Column("secondary_phone", sa.String(length=24), nullable=True),
            sa.Column("profile_status", sa.String(length=32), nullable=False, server_default="PENDING_ACTIVATION"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_cpp_country_status", "citizen_portal_profiles", ["country_code", "profile_status"])
        op.create_table(
            "altcha_consumed_challenges",
            sa.Column("challenge", sa.String(length=128), primary_key=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_acc_expires_at", "altcha_consumed_challenges", ["expires_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for stmt in (
            "DROP TRIGGER IF EXISTS trg_cpp_protect_cols ON public.citizen_portal_profiles",
            "DROP FUNCTION IF EXISTS public.cipher_protect_portal_profile_cols()",
            "DROP TABLE IF EXISTS public.altcha_consumed_challenges",
            "DROP TABLE IF EXISTS public.citizen_portal_profiles",
        ):
            op.execute(stmt)
    else:
        op.drop_index("ix_acc_expires_at", table_name="altcha_consumed_challenges")
        op.drop_table("altcha_consumed_challenges")
        op.drop_index("ix_cpp_country_status", table_name="citizen_portal_profiles")
        op.drop_table("citizen_portal_profiles")
