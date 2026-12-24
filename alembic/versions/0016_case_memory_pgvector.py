"""Additive pgvector Case Memory tables and HNSW indexes for CIPHER Phase 4.1.

Revision ID: 0016_case_memory_pgvector
Revises: 0015_citizen_portal_auth
Create Date: 2026-12-18 18:30:00.000000
"""

from alembic import op

revision = "0016_case_memory_pgvector"
down_revision = "0015_citizen_portal_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.case_memory_documents (
            document_id VARCHAR(128) PRIMARY KEY,
            collection_name VARCHAR(64) NOT NULL,
            record_ids JSONB NOT NULL,
            source_dataset VARCHAR(64) NOT NULL,
            source_type VARCHAR(64) NOT NULL,
            language VARCHAR(32) NOT NULL,
            original_language VARCHAR(32) NOT NULL,
            cipher_domain VARCHAR(64) NOT NULL,
            cipher_category VARCHAR(128) NULL,
            cipher_subcategory VARCHAR(128) NULL,
            original_domain_id VARCHAR(64) NULL,
            original_group_id VARCHAR(128) NULL,
            original_subgroup_id VARCHAR(128) NULL,
            workspace_id VARCHAR(64) NULL,
            context_tags JSONB NOT NULL DEFAULT '[]'::jsonb,
            sensitivity_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
            access_scope VARCHAR(64) NOT NULL DEFAULT 'CIPHER_INTERNAL',
            source_split VARCHAR(32) NULL,
            original_split VARCHAR(32) NULL,
            is_holdout BOOLEAN NOT NULL DEFAULT FALSE,
            is_auxiliary BOOLEAN NOT NULL DEFAULT FALSE,
            is_negative_eval BOOLEAN NOT NULL DEFAULT FALSE,
            source_label VARCHAR(32) NULL,
            domain_attributes_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            redactions_applied_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            sanitized_embedding_text TEXT NOT NULL,
            text_hash VARCHAR(64) NOT NULL,
            embedding_model VARCHAR(128) NOT NULL,
            embedding_version VARCHAR(128) NOT NULL,
            embedding_dimension INTEGER NOT NULL,
            ingestion_version VARCHAR(32) NOT NULL DEFAULT '4.1.0',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.case_memory_embeddings (
            document_id VARCHAR(128) PRIMARY KEY
                REFERENCES public.case_memory_documents(document_id) ON DELETE CASCADE,
            collection_name VARCHAR(64) NOT NULL,
            cipher_domain VARCHAR(64) NOT NULL,
            access_scope VARCHAR(64) NOT NULL DEFAULT 'CIPHER_INTERNAL',
            is_holdout BOOLEAN NOT NULL DEFAULT FALSE,
            is_negative_eval BOOLEAN NOT NULL DEFAULT FALSE,
            embedding_model VARCHAR(128) NOT NULL,
            embedding_version VARCHAR(128) NOT NULL,
            embedding_dimension INTEGER NOT NULL,
            normalized BOOLEAN NOT NULL DEFAULT TRUE,
            embedding vector(1024) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS public.case_memory_ingestion_runs (
            run_id VARCHAR(64) PRIMARY KEY,
            source_file TEXT NOT NULL,
            source_sha256 VARCHAR(64) NOT NULL,
            embedding_model VARCHAR(128) NOT NULL,
            embedding_version VARCHAR(128) NOT NULL,
            embedding_dimension INTEGER NOT NULL,
            ingestion_version VARCHAR(32) NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'RUNNING',
            processed_rows INTEGER NOT NULL DEFAULT 0,
            embedded_documents INTEGER NOT NULL DEFAULT 0,
            failed_documents INTEGER NOT NULL DEFAULT 0,
            skipped_documents INTEGER NOT NULL DEFAULT 0,
            checkpoint_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )

    for idx_sql in (
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_collection ON public.case_memory_documents (collection_name);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_domain ON public.case_memory_documents (cipher_domain);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_cat_sub ON public.case_memory_documents (cipher_category, cipher_subcategory);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_source ON public.case_memory_documents (source_dataset);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_lang ON public.case_memory_documents (language);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_splits ON public.case_memory_documents (source_split, original_split);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_access ON public.case_memory_documents (access_scope);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_hash ON public.case_memory_documents (text_hash);",
        "CREATE INDEX IF NOT EXISTS ix_cm_docs_model ON public.case_memory_documents (embedding_model, embedding_version);",
        "CREATE INDEX IF NOT EXISTS ix_cm_emb_filter ON public.case_memory_embeddings (collection_name, cipher_domain, access_scope, is_holdout, is_negative_eval);",
        "CREATE INDEX IF NOT EXISTS ix_cm_emb_hnsw_cos ON public.case_memory_embeddings USING hnsw (embedding vector_cosine_ops);",
    ):
        op.execute(idx_sql)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP TABLE IF EXISTS public.case_memory_embeddings;")
    op.execute("DROP TABLE IF EXISTS public.case_memory_documents;")
    op.execute("DROP TABLE IF EXISTS public.case_memory_ingestion_runs;")
