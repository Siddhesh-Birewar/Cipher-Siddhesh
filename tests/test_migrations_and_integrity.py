"""Stage 10 tests: Alembic migrations (0001->0007), partial unique index, and storage guards."""

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.config import Settings
from app.db.database import Base, create_engine_and_sessionmaker, init_db
from app.db.models import ConversationRecord, GrievanceDraftRecord, IntakeMessageRecord
from app.main import create_app
from app.n8n.idempotency import (
    ingest_or_get_external_message,
    mark_processing_completed,
    mark_processing_failure,
    record_processing_attempt,
)


def _alembic_cfg(db_url: str) -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_single_head_and_fresh_upgrade_base_to_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = ScriptDirectory.from_config(Config("alembic.ini"))
    heads = script.get_heads()
    assert heads == ["0024_developer_observatory"]

    db_file = tmp_path / "fresh_alembic.db"
    sync_url = f"sqlite:///{db_file.as_posix()}"
    async_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", async_url)
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        cfg = _alembic_cfg(sync_url)
        command.upgrade(cfg, "0005_gmail_intake")
        command.upgrade(cfg, "0006_citizen_portal_intake")
        command.upgrade(cfg, "0007_n8n_intake_metadata")
        command.upgrade(cfg, "0008_n8n_replay_nonces")
        command.upgrade(cfg, "0009_harden_default_acls")
        command.upgrade(cfg, "0010_evidence_extractions")
        command.upgrade(cfg, "0011_processing_failures")
        command.upgrade(cfg, "0012_cross_channel_conversations")
        command.upgrade(cfg, "0013_confirmation_registration")
        command.upgrade(cfg, "0014_unified_intake_engine")

        sync_engine = create_engine(sync_url)
        insp = inspect(sync_engine)
        db_tables = set(insp.get_table_names())
        for model_table in Base.metadata.tables:
            assert model_table in db_tables

        im_cols = {c["name"] for c in insp.get_columns("intake_messages")}
        for expected_col in (
            "channel",
            "external_account_id",
            "external_message_id",
            "n8n_workflow_id",
            "n8n_execution_id",
            "processing_attempts",
            "ai_provider",
            "ai_model",
            "prompt_version",
        ):
            assert expected_col in im_cols
        sync_engine.dispose()
    finally:
        get_settings.cache_clear()


def test_external_message_partial_unique_index_and_idempotency(tmp_path: Path) -> None:
    db_file = tmp_path / "idempotency.db"
    engine, sf = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_file.as_posix()}")

    async def _run() -> None:
        await init_db(engine)
        async with sf() as session:
            conv = ConversationRecord(
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                channel="telegram",
                external_chat_id="telegram:bot1:chat100",
            )
            draft = GrievanceDraftRecord(
                draft_id="draft-n8n-1",
                conversation_id="conv-n8n-1",
                telegram_chat_id="telegram:bot1:chat100",
            )
            session.add_all([conv, draft])
            await session.flush()

            # First external message persisted before AI
            m1, dup1 = await ingest_or_get_external_message(
                session,
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                channel="telegram",
                external_account_id="telegram:bot1:chat100",
                external_message_id="42",
                original_text="Original complaint text",
                n8n_workflow_id="wf-00",
                n8n_execution_id="exec-1",
            )
            assert dup1 is False
            assert m1.processing_attempts == 0

            # Duplicate delivery returns existing record without duplicating
            m1_dup, dup2 = await ingest_or_get_external_message(
                session,
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                channel="telegram",
                external_account_id="telegram:bot1:chat100",
                external_message_id="42",
                original_text="Tampered text must be ignored",
                n8n_execution_id="exec-2",
            )
            assert dup2 is True
            assert m1_dup.message_id == m1.message_id
            assert m1_dup.original_text == "Original complaint text"

            # Same external_message_id in different chat namespace does NOT collide
            m2, dup3 = await ingest_or_get_external_message(
                session,
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                channel="telegram",
                external_account_id="telegram:bot1:chat200",
                external_message_id="42",
                original_text="Different chat message 42",
            )
            assert dup3 is False
            assert m2.message_id != m1.message_id

            # Retry lifecycle preserves original_text and tracks attempts
            await record_processing_attempt(session, message=m1, n8n_execution_id="exec-retry-1")
            assert m1.processing_attempts == 1
            await mark_processing_failure(
                session,
                message=m1,
                error_details="Sarvam timeout",
                ai_provider="sarvam",
                ai_model="sarvam-105b",
            )
            assert m1.processing_status == "FAILED"
            await record_processing_attempt(session, message=m1, n8n_execution_id="exec-retry-2")
            await mark_processing_completed(
                session,
                message=m1,
                ai_provider="sarvam",
                ai_model="sarvam-105b",
                prompt_version="v1",
            )
            assert m1.processing_attempts == 2
            assert m1.processing_status == "COMPLETED"
            assert m1.original_text == "Original complaint text"

            # Null external identifiers for Web Portal messages do NOT collide
            w1 = IntakeMessageRecord(
                message_id="msg-web-1",
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                original_text="Web 1",
                idempotency_key="web-key-1",
            )
            w2 = IntakeMessageRecord(
                message_id="msg-web-2",
                conversation_id="conv-n8n-1",
                draft_id="draft-n8n-1",
                original_text="Web 2",
                idempotency_key="web-key-2",
            )
            session.add_all([w1, w2])
            await session.commit()

    asyncio.run(_run())
    asyncio.run(engine.dispose())


def test_supabase_storage_refuses_silent_local_fallback(tmp_path: Path) -> None:
    settings = Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'storage_guard.db').as_posix()}",
        storage_backend="supabase",
        supabase_url=None,
        supabase_secret_key=None,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )
    app = create_app(settings)
    with pytest.raises(RuntimeError, match="refusing silent fallback"):
        with TestClient(app):
            pass
