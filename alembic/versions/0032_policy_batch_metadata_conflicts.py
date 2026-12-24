"""Extend policy_documents, chunks, candidate rules, and add policy_document_conflicts.

Revision ID: 0032_policy_batch_conflicts
Revises: 0031_opa_bundle_activation
Create Date: 2026-12-23
"""

from __future__ import annotations

from alembic import op

revision = "0032_policy_batch_conflicts"
down_revision = "0031_opa_bundle_activation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. policy_documents metadata, OCR provenance, counts, and idempotency key
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS issuing_authority VARCHAR(256)")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS publication_date VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS effective_date VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS policy_domain VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS source_path TEXT")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS ocr_pages_count INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS ocr_required_pages_count INTEGER NOT NULL DEFAULT 0")
    op.execute(
        "ALTER TABLE public.policy_documents "
        "ADD COLUMN IF NOT EXISTS extraction_warnings_json JSONB NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute(
        "ALTER TABLE public.policy_documents "
        "ADD COLUMN IF NOT EXISTS extraction_metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS chunk_count INTEGER NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE public.policy_documents ADD COLUMN IF NOT EXISTS candidate_rule_count INTEGER NOT NULL DEFAULT 0")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_policy_documents_sha_version "
        "ON public.policy_documents (content_sha256, version)"
    )

    # 2. policy_document_chunks section heading & OCR provenance
    op.execute("ALTER TABLE public.policy_document_chunks ADD COLUMN IF NOT EXISTS section_heading VARCHAR(256)")
    op.execute("ALTER TABLE public.policy_document_chunks ADD COLUMN IF NOT EXISTS ocr_used BOOLEAN NOT NULL DEFAULT FALSE")
    op.execute(
        "ALTER TABLE public.policy_document_chunks "
        "ADD COLUMN IF NOT EXISTS extraction_method VARCHAR(32) NOT NULL DEFAULT 'pymupdf'"
    )

    # 3. policy_candidate_rules rich provenance, tests, future-effective & conflict tracking
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS issuing_authority VARCHAR(256)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS policy_domain VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS effective_date VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS publication_date VARCHAR(64)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS section_ref VARCHAR(256)")
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS applicability TEXT")
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS required_inputs_json JSONB NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS positive_tests_json JSONB NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS negative_tests_json JSONB NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute("ALTER TABLE public.policy_candidate_rules ADD COLUMN IF NOT EXISTS ambiguity_notes TEXT")
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS clarification_required BOOLEAN NOT NULL DEFAULT FALSE"
    )
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS effective_status VARCHAR(32) NOT NULL DEFAULT 'CURRENT'"
    )
    op.execute(
        "ALTER TABLE public.policy_candidate_rules "
        "ADD COLUMN IF NOT EXISTS conflict_flag BOOLEAN NOT NULL DEFAULT FALSE"
    )

    # 4. Cross-document conflict & supersession traceability table
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.policy_document_conflicts (
            conflict_id        VARCHAR(64) PRIMARY KEY,
            document_id_a      VARCHAR(64) REFERENCES public.policy_documents(document_id) ON DELETE CASCADE,
            document_id_b      VARCHAR(64) REFERENCES public.policy_documents(document_id) ON DELETE CASCADE,
            conflict_type      VARCHAR(64) NOT NULL,
            severity           VARCHAR(16) NOT NULL DEFAULT 'MEDIUM',
            description        TEXT NOT NULL,
            source_excerpt_a   TEXT,
            source_excerpt_b   TEXT,
            resolution_status  VARCHAR(32) NOT NULL DEFAULT 'UNRESOLVED',
            created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (document_id_a, document_id_b, conflict_type)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS public.policy_document_conflicts")
    op.execute("DROP INDEX IF EXISTS public.uq_policy_documents_sha_version")
    for col in (
        "conflict_flag",
        "effective_status",
        "clarification_required",
        "ambiguity_notes",
        "negative_tests_json",
        "positive_tests_json",
        "required_inputs_json",
        "applicability",
        "section_ref",
        "publication_date",
        "effective_date",
        "policy_domain",
        "issuing_authority",
    ):
        op.execute(f"ALTER TABLE public.policy_candidate_rules DROP COLUMN IF EXISTS {col}")
    for col in ("extraction_method", "ocr_used", "section_heading"):
        op.execute(f"ALTER TABLE public.policy_document_chunks DROP COLUMN IF EXISTS {col}")
    for col in (
        "candidate_rule_count",
        "chunk_count",
        "extraction_metadata_json",
        "extraction_warnings_json",
        "ocr_required_pages_count",
        "ocr_pages_count",
        "source_path",
        "policy_domain",
        "effective_date",
        "publication_date",
        "issuing_authority",
    ):
        op.execute(f"ALTER TABLE public.policy_documents DROP COLUMN IF EXISTS {col}")
