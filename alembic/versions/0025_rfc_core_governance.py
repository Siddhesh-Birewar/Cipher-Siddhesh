"""RFC Core Governance: agent_control_flags, departments_registry, and additive grievances columns.

Revision ID: 0025_rfc_core_governance
Revises: 0024_developer_observatory
Create Date: 2026-12-22
"""

from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0025_rfc_core_governance"
down_revision = "0024_developer_observatory"
branch_labels = None
depends_on = None

SEED_CONTROL_NODES: tuple[tuple[str, str], ...] = (
    ("global_ai_nodes", "Master kill-switch for all optional AI/LLM pipeline nodes."),
    ("intake_llm_extractor", "Dual-AI intake conversational extractor (Sarvam/Ollama)."),
    ("cybercrime_completion_llm", "Dynamic Cybercrime batch completion LLM engine."),
    ("tier2_priority_tagger", "Hybrid Tier-2 bounded LLM priority rubric tagger."),
    ("sop_rag_advisor", "Case Memory & Department SOP RAG advisor."),
    ("notice_drafter", "Citizen / officer notice & draft assistant."),
)


def _json_compat() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    now_utc = datetime.now(timezone.utc)

    # 1. Governance Control Plane Kill-Switch Table
    if dialect == "postgresql":
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS public.agent_control_flags (
                node_name     TEXT PRIMARY KEY,
                is_enabled    BOOLEAN NOT NULL DEFAULT TRUE,
                fallback_mode TEXT NOT NULL DEFAULT 'DETERMINISTIC',
                updated_by    TEXT,
                updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                reason        TEXT
            );
            """
        )
    else:
        insp = sa.inspect(bind)
        if not insp.has_table("agent_control_flags"):
            op.create_table(
                "agent_control_flags",
                sa.Column("node_name", sa.Text(), primary_key=True),
                sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
                sa.Column("fallback_mode", sa.Text(), nullable=False, server_default="DETERMINISTIC"),
                sa.Column("updated_by", sa.Text(), nullable=True),
                sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
                sa.Column("reason", sa.Text(), nullable=True),
            )

    for node_name, reason in SEED_CONTROL_NODES:
        if dialect == "postgresql":
            bind.execute(
                sa.text(
                    """
                    INSERT INTO public.agent_control_flags
                        (node_name, is_enabled, fallback_mode, updated_by, updated_at, reason)
                    VALUES
                        (:node_name, TRUE, 'DETERMINISTIC', 'system:migration_0025', :updated_at, :reason)
                    ON CONFLICT (node_name) DO NOTHING
                    """
                ),
                {"node_name": node_name, "updated_at": now_utc, "reason": reason},
            )
        else:
            bind.execute(
                sa.text(
                    """
                    INSERT OR IGNORE INTO agent_control_flags
                        (node_name, is_enabled, fallback_mode, updated_by, updated_at, reason)
                    VALUES
                        (:node_name, 1, 'DETERMINISTIC', 'system:migration_0025', :updated_at, :reason)
                    """
                ),
                {"node_name": node_name, "updated_at": now_utc, "reason": reason},
            )

    # 2. Modular Plug-and-Play Department Registry
    if dialect == "postgresql":
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS public.departments_registry (
                department_id   TEXT PRIMARY KEY,
                display_name    TEXT NOT NULL,
                clearance_level TEXT NOT NULL DEFAULT 'STANDARD',
                config_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
                sop_doc_ids     JSONB NOT NULL DEFAULT '[]'::jsonb,
                is_active       BOOLEAN NOT NULL DEFAULT TRUE,
                created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_departments_registry_active ON public.departments_registry (is_active, clearance_level);"
        )
    else:
        insp = sa.inspect(bind)
        if not insp.has_table("departments_registry"):
            op.create_table(
                "departments_registry",
                sa.Column("department_id", sa.Text(), primary_key=True),
                sa.Column("display_name", sa.Text(), nullable=False),
                sa.Column("clearance_level", sa.Text(), nullable=False, server_default="STANDARD"),
                sa.Column("config_json", _json_compat(), nullable=False, server_default="{}"),
                sa.Column("sop_doc_ids", _json_compat(), nullable=False, server_default="[]"),
                sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
                sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            )
            op.create_index(
                "ix_departments_registry_active",
                "departments_registry",
                ["is_active", "clearance_level"],
            )

    # 3. Additive Nullable / Defaulted Columns on grievances
    if dialect == "postgresql":
        op.execute(
            """
            ALTER TABLE public.grievances
                ADD COLUMN IF NOT EXISTS priority_score INTEGER,
                ADD COLUMN IF NOT EXISTS priority_reasons JSONB NOT NULL DEFAULT '[]'::jsonb,
                ADD COLUMN IF NOT EXISTS is_ood BOOLEAN NOT NULL DEFAULT FALSE,
                ADD COLUMN IF NOT EXISTS prompt_injection_flag BOOLEAN NOT NULL DEFAULT FALSE,
                ADD COLUMN IF NOT EXISTS syndicate_cluster_id VARCHAR(96),
                ADD COLUMN IF NOT EXISTS evidence_sha256 VARCHAR(64),
                ADD COLUMN IF NOT EXISTS secondary_domains JSONB NOT NULL DEFAULT '[]'::jsonb;
            """
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_grievances_syndicate_cluster ON public.grievances (syndicate_cluster_id);"
        )
    else:
        insp = sa.inspect(bind)
        existing_cols = {c["name"] for c in insp.get_columns("grievances")}
        with op.batch_alter_table("grievances") as batch_op:
            if "priority_score" not in existing_cols:
                batch_op.add_column(sa.Column("priority_score", sa.Integer(), nullable=True))
            if "priority_reasons" not in existing_cols:
                batch_op.add_column(
                    sa.Column("priority_reasons", _json_compat(), nullable=False, server_default="[]")
                )
            if "is_ood" not in existing_cols:
                batch_op.add_column(
                    sa.Column("is_ood", sa.Boolean(), nullable=False, server_default=sa.false())
                )
            if "prompt_injection_flag" not in existing_cols:
                batch_op.add_column(
                    sa.Column(
                        "prompt_injection_flag",
                        sa.Boolean(),
                        nullable=False,
                        server_default=sa.false(),
                    )
                )
            if "syndicate_cluster_id" not in existing_cols:
                batch_op.add_column(sa.Column("syndicate_cluster_id", sa.String(length=96), nullable=True))
            if "evidence_sha256" not in existing_cols:
                batch_op.add_column(sa.Column("evidence_sha256", sa.String(length=64), nullable=True))
            if "secondary_domains" not in existing_cols:
                batch_op.add_column(
                    sa.Column("secondary_domains", _json_compat(), nullable=False, server_default="[]")
                )
        existing_idx = {idx["name"] for idx in insp.get_indexes("grievances")}
        if "ix_grievances_syndicate_cluster" not in existing_idx:
            op.create_index("ix_grievances_syndicate_cluster", "grievances", ["syndicate_cluster_id"])

    # 4. PostgreSQL Least-Privilege Grants & RLS (mirrors 0019 / 0024)
    if dialect == "postgresql":
        op.execute("ALTER TABLE public.agent_control_flags ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.departments_registry ENABLE ROW LEVEL SECURITY;")
        op.execute(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cipher_runtime') THEN
                    GRANT SELECT ON public.agent_control_flags, public.departments_registry TO cipher_runtime;
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname='public' AND tablename='agent_control_flags' AND policyname='acf_runtime_select'
                ) THEN
                    CREATE POLICY acf_runtime_select ON public.agent_control_flags
                    FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname='public' AND tablename='agent_control_flags' AND policyname='acf_admin_write'
                ) THEN
                    CREATE POLICY acf_admin_write ON public.agent_control_flags
                    FOR ALL USING (current_user IN ('postgres', 'service_role'))
                    WITH CHECK (current_user IN ('postgres', 'service_role'));
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname='public' AND tablename='departments_registry' AND policyname='dr_runtime_select'
                ) THEN
                    CREATE POLICY dr_runtime_select ON public.departments_registry
                    FOR SELECT USING (current_user IN ('postgres', 'service_role', 'cipher_runtime'));
                END IF;

                IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname='public' AND tablename='departments_registry' AND policyname='dr_admin_write'
                ) THEN
                    CREATE POLICY dr_admin_write ON public.departments_registry
                    FOR ALL USING (current_user IN ('postgres', 'service_role'))
                    WITH CHECK (current_user IN ('postgres', 'service_role'));
                END IF;
            END $$;
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        for tbl, pol in (
            ("departments_registry", "dr_admin_write"),
            ("departments_registry", "dr_runtime_select"),
            ("agent_control_flags", "acf_admin_write"),
            ("agent_control_flags", "acf_runtime_select"),
        ):
            op.execute(f"DROP POLICY IF EXISTS {pol} ON public.{tbl};")

        op.execute("DROP INDEX IF EXISTS public.ix_grievances_syndicate_cluster;")
        op.execute(
            """
            ALTER TABLE public.grievances
                DROP COLUMN IF EXISTS secondary_domains,
                DROP COLUMN IF EXISTS evidence_sha256,
                DROP COLUMN IF EXISTS syndicate_cluster_id,
                DROP COLUMN IF EXISTS prompt_injection_flag,
                DROP COLUMN IF EXISTS is_ood,
                DROP COLUMN IF EXISTS priority_reasons,
                DROP COLUMN IF EXISTS priority_score;
            """
        )
        op.execute("DROP INDEX IF EXISTS public.ix_departments_registry_active;")
        op.execute("DROP TABLE IF EXISTS public.departments_registry;")
        op.execute("DROP TABLE IF EXISTS public.agent_control_flags;")
    else:
        insp = sa.inspect(bind)
        existing_idx = {idx["name"] for idx in insp.get_indexes("grievances")}
        if "ix_grievances_syndicate_cluster" in existing_idx:
            op.drop_index("ix_grievances_syndicate_cluster", table_name="grievances")
        existing_cols = {c["name"] for c in insp.get_columns("grievances")}
        with op.batch_alter_table("grievances") as batch_op:
            for col in (
                "secondary_domains",
                "evidence_sha256",
                "syndicate_cluster_id",
                "prompt_injection_flag",
                "is_ood",
                "priority_reasons",
                "priority_score",
            ):
                if col in existing_cols:
                    batch_op.drop_column(col)
        if insp.has_table("departments_registry"):
            op.drop_table("departments_registry")
        if insp.has_table("agent_control_flags"):
            op.drop_table("agent_control_flags")
