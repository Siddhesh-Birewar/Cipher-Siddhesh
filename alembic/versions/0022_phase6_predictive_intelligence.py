"""Phase 6: Predictive Intelligence Agent — SLA configs, prediction snapshots, and idempotent alerts.

Revision ID: 0022_phase6_predictive
Revises: 0021_phase51_canonical_rim
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0022_phase6_predictive"
down_revision = "0021_phase51_canonical_rim"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Versioned SLA configuration table (starts EMPTY — never fabricates SLAs)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.predictive_sla_configs (
            sla_config_id        VARCHAR(96) PRIMARY KEY,
            config_version       VARCHAR(32) NOT NULL DEFAULT '1.0',
            category_code        VARCHAR(64) NOT NULL,
            subcategory_code     VARCHAR(96),
            department_code      VARCHAR(64) NOT NULL DEFAULT 'UNCONFIGURED',
            stage_name           VARCHAR(64) NOT NULL DEFAULT 'RESOLUTION',
            target_hours         INTEGER NOT NULL CHECK (target_hours > 0),
            calendar_mode        VARCHAR(32) NOT NULL DEFAULT 'CALENDAR_24X7',
            at_risk_threshold_pct DOUBLE PRECISION NOT NULL DEFAULT 0.75 CHECK (at_risk_threshold_pct > 0 AND at_risk_threshold_pct < 1),
            imminent_threshold_pct DOUBLE PRECISION NOT NULL DEFAULT 0.90 CHECK (imminent_threshold_pct > at_risk_threshold_pct AND imminent_threshold_pct <= 1),
            pause_allowed        BOOLEAN NOT NULL DEFAULT FALSE,
            max_extension_hours  INTEGER NOT NULL DEFAULT 0 CHECK (max_extension_hours >= 0),
            approval_status      VARCHAR(32) NOT NULL DEFAULT 'PENDING_APPROVAL',
            approved_by          VARCHAR(128),
            effective_from       TIMESTAMPTZ NOT NULL,
            effective_to         TIMESTAMPTZ,
            source_reference     TEXT,
            created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_pred_sla_lookup
            ON public.predictive_sla_configs (category_code, subcategory_code, stage_name, approval_status);
        """
    )

    # 2. Time-specific, immutable prediction snapshots (never overwrites history)
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.predictive_assessments (
            prediction_id          VARCHAR(96) PRIMARY KEY,
            grievance_id           VARCHAR(64) REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            root_incident_id       VARCHAR(96),
            domain_id              VARCHAR(64),
            prediction_type        VARCHAR(64) NOT NULL,
            capability_status      VARCHAR(32) NOT NULL,
            risk_state             VARCHAR(32),
            priority_level         VARCHAR(32),
            rule_or_model_version  VARCHAR(64) NOT NULL,
            sla_config_id          VARCHAR(96) REFERENCES public.predictive_sla_configs(sla_config_id) ON DELETE SET NULL,
            sla_config_version     VARCHAR(32),
            elapsed_hours          DOUBLE PRECISION,
            remaining_hours        DOUBLE PRECISION,
            deadline_at            TIMESTAMPTZ,
            confidence             DOUBLE PRECISION,
            uncertainty_note       TEXT,
            feature_snapshot_json  TEXT NOT NULL DEFAULT '{}',
            reason_codes_json      TEXT NOT NULL DEFAULT '[]',
            source_refs_json       TEXT NOT NULL DEFAULT '[]',
            trace_id               VARCHAR(96),
            audit_actor            VARCHAR(64) NOT NULL DEFAULT 'AI_SYSTEM',
            supersedes_id          VARCHAR(96),
            evaluated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_pred_assess_gid_type
            ON public.predictive_assessments (grievance_id, prediction_type, evaluated_at DESC);
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_pred_assess_domain_risk
            ON public.predictive_assessments (domain_id, prediction_type, risk_state);
        """
    )

    # 3. Idempotent predictive alert events ready for the future Action Orchestrator
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.predictive_alert_events (
            alert_id           VARCHAR(96) PRIMARY KEY,
            idempotency_key    VARCHAR(200) NOT NULL UNIQUE,
            alert_type         VARCHAR(64) NOT NULL,
            grievance_id       VARCHAR(64) REFERENCES public.grievances(grievance_id) ON DELETE CASCADE,
            root_incident_id   VARCHAR(96),
            domain_id          VARCHAR(64),
            severity           VARCHAR(24) NOT NULL,
            status             VARCHAR(32) NOT NULL DEFAULT 'GENERATED',
            prediction_id      VARCHAR(96) REFERENCES public.predictive_assessments(prediction_id) ON DELETE SET NULL,
            recipient_scope    VARCHAR(96) NOT NULL DEFAULT 'DOMAIN_SUPERVISOR',
            evidence_json      TEXT NOT NULL DEFAULT '{}',
            reason_codes_json  TEXT NOT NULL DEFAULT '[]',
            trace_id           VARCHAR(96),
            audit_actor        VARCHAR(64) NOT NULL DEFAULT 'AI_SYSTEM',
            acknowledged_by    VARCHAR(128),
            acknowledged_at    TIMESTAMPTZ,
            created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_pred_alert_status_domain
            ON public.predictive_alert_events (status, domain_id, created_at DESC);
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("DROP TABLE IF EXISTS public.predictive_alert_events;")
    op.execute("DROP TABLE IF EXISTS public.predictive_assessments;")
    op.execute("DROP TABLE IF EXISTS public.predictive_sla_configs;")
