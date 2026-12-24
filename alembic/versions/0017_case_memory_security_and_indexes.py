"""Phase 4.1.1: Women Safety / sensitivity isolation, RLS policies, and partial IVFFlat indexes.

Revision ID: 0017_case_memory_sec_idx
Revises: 0016_case_memory_pgvector
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op

revision = "0017_case_memory_sec_idx"
down_revision = "0016_case_memory_pgvector"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # 1. Re-scope Cybercrime records carrying Women Safety / Harassment / High Sensitivity metadata
    #    so they can never leak through general CIPHER_INTERNAL Cybercrime retrieval.
    op.execute("SET statement_timeout = 0;")
    op.execute("SET maintenance_work_mem = 65536;")
    op.execute(
        """
        UPDATE public.case_memory_documents
        SET access_scope = 'RESTRICTED_WOMEN_SAFETY'
        WHERE collection_name = 'cipher_cybercrime_memory'
          AND access_scope = 'CIPHER_INTERNAL'
          AND (
            sensitivity_flags::text ILIKE '%WOMEN_SAFETY%'
            OR sensitivity_flags::text ILIKE '%HARASSMENT_SENSITIVE%'
            OR context_tags::text ILIKE '%WOMEN_SAFETY%'
          );
        """
    )
    op.execute(
        """
        UPDATE public.case_memory_documents
        SET access_scope = 'RESTRICTED_HIGH_SENSITIVITY'
        WHERE collection_name = 'cipher_cybercrime_memory'
          AND access_scope = 'CIPHER_INTERNAL'
          AND sensitivity_flags::text ILIKE '%HIGH_SENSITIVITY%';
        """
    )
    op.execute(
        """
        UPDATE public.case_memory_embeddings e
        SET access_scope = d.access_scope
        FROM public.case_memory_documents d
        WHERE e.document_id = d.document_id
          AND e.collection_name = 'cipher_cybercrime_memory'
          AND e.access_scope IS DISTINCT FROM d.access_scope;
        """
    )

    # 2. Mark superseded/interrupted ingestion runs cleanly.
    op.execute(
        """
        UPDATE public.case_memory_ingestion_runs
        SET status = 'INTERRUPTED', updated_at = NOW()
        WHERE status = 'RUNNING'
          AND run_id <> 'cmrun-c395642a4ea1';
        """
    )

    # 3. Enable Row Level Security (RLS) on Case Memory tables with explicit policies.
    for tbl in ("case_memory_documents", "case_memory_embeddings", "case_memory_ingestion_runs"):
        op.execute(f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;")

    # Allow backend privileged roles; restrict anon/authenticated PostgREST access.
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'case_memory_documents' AND policyname = 'cm_docs_backend_read'
            ) THEN
                CREATE POLICY cm_docs_backend_read ON public.case_memory_documents
                FOR SELECT
                USING (
                    current_user IN ('postgres', 'service_role')
                    OR (
                        access_scope = 'CIPHER_INTERNAL'
                        AND is_holdout = FALSE
                        AND is_negative_eval = FALSE
                        AND current_setting('app.case_memory_role', true) IN ('citizen', 'grievance_officer', 'admin')
                    )
                );
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'case_memory_embeddings' AND policyname = 'cm_emb_backend_read'
            ) THEN
                CREATE POLICY cm_emb_backend_read ON public.case_memory_embeddings
                FOR SELECT
                USING (
                    current_user IN ('postgres', 'service_role')
                    OR (
                        access_scope = 'CIPHER_INTERNAL'
                        AND is_holdout = FALSE
                        AND is_negative_eval = FALSE
                        AND current_setting('app.case_memory_role', true) IN ('citizen', 'grievance_officer', 'admin')
                    )
                );
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'case_memory_ingestion_runs' AND policyname = 'cm_runs_backend_only'
            ) THEN
                CREATE POLICY cm_runs_backend_only ON public.case_memory_ingestion_runs
                FOR ALL
                USING (current_user IN ('postgres', 'service_role'))
                WITH CHECK (current_user IN ('postgres', 'service_role'));
            END IF;
        END $$;
        """
    )

    # 4. Drop legacy global HNSW index if present and create collection-scoped partial IVFFlat indexes
    #    sized to fit Supabase Micro's 32MB maintenance_work_mem limit.
    op.execute("DROP INDEX IF EXISTS public.ix_cm_emb_hnsw_cos;")
    op.execute("SET statement_timeout = 0;")
    op.execute("SET maintenance_work_mem = 65536;")
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_cm_emb_ivfflat_online_fraud
        ON public.case_memory_embeddings
        USING ivfflat (embedding vector_cosine_ops) WITH (lists = 32)
        WHERE collection_name = 'cipher_online_fraud_memory'
          AND access_scope = 'CIPHER_INTERNAL'
          AND is_holdout = FALSE
          AND is_negative_eval = FALSE;
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_cm_emb_ivfflat_cybercrime
        ON public.case_memory_embeddings
        USING ivfflat (embedding vector_cosine_ops) WITH (lists = 24)
        WHERE collection_name = 'cipher_cybercrime_memory'
          AND access_scope = 'CIPHER_INTERNAL'
          AND is_holdout = FALSE
          AND is_negative_eval = FALSE;
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_cm_emb_ivfflat_women_safety
        ON public.case_memory_embeddings
        USING ivfflat (embedding vector_cosine_ops) WITH (lists = 16)
        WHERE access_scope = 'RESTRICTED_WOMEN_SAFETY'
          AND is_holdout = FALSE
          AND is_negative_eval = FALSE;
        """
    )
    op.execute("ANALYZE public.case_memory_embeddings;")
    op.execute("ANALYZE public.case_memory_documents;")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP INDEX IF EXISTS public.ix_cm_emb_ivfflat_women_safety;")
    op.execute("DROP INDEX IF EXISTS public.ix_cm_emb_ivfflat_cybercrime;")
    op.execute("DROP INDEX IF EXISTS public.ix_cm_emb_ivfflat_online_fraud;")
    op.execute("DROP POLICY IF EXISTS cm_runs_backend_only ON public.case_memory_ingestion_runs;")
    op.execute("DROP POLICY IF EXISTS cm_emb_backend_read ON public.case_memory_embeddings;")
    op.execute("DROP POLICY IF EXISTS cm_docs_backend_read ON public.case_memory_documents;")
    for tbl in ("case_memory_documents", "case_memory_embeddings", "case_memory_ingestion_runs"):
        op.execute(f"ALTER TABLE public.{tbl} DISABLE ROW LEVEL SECURITY;")
