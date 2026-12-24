"""Comprehensive tests for Historical Grievance Intelligence Pipeline & Dashboard API."""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai_runtime.model_manager import AIRuntimeManager
from app.ai_runtime.ollama_client import OllamaQwenClient
from app.classification.classifier import CrimeClassifier
from app.config import Settings
from app.db.database import create_engine_and_sessionmaker, init_db
from app.db.models import (
    AuditEventRecord,
    ConversationRecord,
    GrievanceAIAnalysisRecord,
    GrievanceRecord,
)
from app.grievance_intelligence.processor import HistoricalGrievanceProcessor, minimize_pii_for_llm
from app.main import create_app


def _mock_qwen_runtime(tmp_path: Path, *, fail_first: bool = False) -> tuple[AIRuntimeManager, httpx.AsyncClient]:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "qwen3:8b"
        if fail_first and calls["n"] == 1:
            return httpx.Response(500, text="temporary error")
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        {
                            "intent": "grievance_report",
                            "incident_summary": "UPI fraud reported in Pune.",
                            "incident_datetime": "2026-12-04 16:00",
                            "incident_location": "Pune",
                            "platform_or_service": "Google Pay",
                            "financial_loss_amount": "25000",
                            "provisional_group_id": "ONLINE_FINANCIAL_FRAUD",
                            "missing_fields": ["transaction_reference"],
                            "proposed_followup_question": "Do you have the UTR number?",
                        }
                    )
                }
            },
        )

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    cfg = Settings(telegram_bot_token=None, database_url=f"sqlite+aiosqlite:///{tmp_path / 'unused.db'}")
    mgr = AIRuntimeManager(cfg)
    mgr.ollama = OllamaQwenClient(http_client=http_client)
    return mgr, http_client


@pytest.mark.asyncio
async def test_historical_pipeline_dry_run_idempotency_retry_and_integrity(tmp_path: Path) -> None:
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'hist.db'}"
    engine, session_factory = create_engine_and_sessionmaker(db_url)
    await init_db(engine)

    # Seed 3 grievances: 1 normal cybercrime, 1 sensitive, 1 normal out-of-scope
    async with session_factory() as session:
        session.add(ConversationRecord(conversation_id="c1", channel="telegram", external_chat_id="1", state="SUBMITTED"))
        await session.flush()
        session.add_all([
            GrievanceRecord(
                grievance_id="CIPHER-TEST-001",
                conversation_id="c1",
                status="registered",
                citizen_name="Rahul Sharma",
                citizen_email="rahul@example.com",
                category="Online Financial Fraud",
                location="Pune",
                description="Someone cheated me of Rs 25000 via Google Pay. Contact rahul@example.com or 9876543210.",
                language="English",
                original_text="Someone cheated me of Rs 25000 via Google Pay.",
                normalized_text="Someone cheated me of Rs 25000 via Google Pay.",
                sensitivity_flag=False,
            ),
            GrievanceRecord(
                grievance_id="CIPHER-TEST-002",
                conversation_id="c1",
                status="registered",
                category="Restricted",
                location="Mumbai",
                description="Intimate image blackmail threat.",
                language="English",
                original_text="Intimate image blackmail threat.",
                normalized_text="Intimate image blackmail threat.",
                sensitivity_flag=True,
            ),
            GrievanceRecord(
                grievance_id="CIPHER-TEST-003",
                conversation_id="c1",
                status="registered",
                category="Road Damage",
                location="Pune",
                description="Severe road damage and potholes in Pune.",
                language="English",
                original_text="Severe road damage and potholes in Pune.",
                normalized_text="Severe road damage and potholes in Pune.",
                sensitivity_flag=False,
            ),
        ])
        await session.commit()

    # Verify PII minimization strips email & phone
    minimized = minimize_pii_for_llm("Contact rahul@example.com or 9876543210.")
    assert "rahul@example.com" not in minimized
    assert "9876543210" not in minimized

    mgr, http_client = _mock_qwen_runtime(tmp_path, fail_first=True)
    try:
        proc = HistoricalGrievanceProcessor(
            session_factory=session_factory,
            ai_runtime=mgr,
            classifier=CrimeClassifier(),
        )

        # 1. Dry-run: 3 total, 1 sensitive skipped, 2 eligible
        dry = await proc.dry_run()
        assert dry.total_records == 3
        assert dry.sensitive_restricted_records == 1
        assert dry.eligible_records == 2

        # 2. Pilot limit=1 (first call fails, creating FAILED record)
        rep1 = await proc.process_batch(limit=1)
        assert rep1.failed == 1

        # 3. Retry failed record -> succeeds
        rep_retry = await proc.process_batch(retry_failed_only=True)
        assert rep_retry.processed_success + rep_retry.review_required == 1

        # 4. Resume remaining eligible record
        rep2 = await proc.process_batch()
        assert rep2.processed_success + rep2.review_required == 1
        assert rep2.skipped >= 2  # TEST-001 already processed + TEST-002 sensitive

        # 5. Re-running without changes skips all (idempotency)
        rep3 = await proc.process_batch()
        assert rep3.processed_success == 0
        assert rep3.review_required == 0
        assert rep3.skipped == 3

        # 6. Verify source grievance records untouched & AI_SYSTEM audit logged
        async with session_factory() as session:
            g1 = await session.get(GrievanceRecord, "CIPHER-TEST-001")
            assert g1.status == "registered"
            assert g1.citizen_email == "rahul@example.com"
            audits = (await session.execute(select(AuditEventRecord).where(AuditEventRecord.actor_ref == "AI_SYSTEM"))).scalars().all()
            assert len(audits) >= 3
    finally:
        await http_client.aclose()
        await engine.dispose()


def test_dashboard_api_access_control_and_sensitive_isolation(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    db_path = tmp_path / "dash.db"
    settings = Settings(
        telegram_bot_token=None,
        database_url=f"sqlite+aiosqlite:///{db_path}",
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        # Spoofed X-CIPHER-Role without Bearer JWT -> 401
        r_spoof = client.get("/api/v1/dashboard/intelligence/summary", headers={"X-CIPHER-Role": "admin"})
        assert r_spoof.status_code == 401

        # Authenticated user with citizen role -> 403
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "u-cit-1",
                    "email": "cit@example.com",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "citizen"},
                }
            ),
        ):
            r_unauth = client.get(
                "/api/v1/dashboard/intelligence/summary",
                headers={"Authorization": "Bearer cit-jwt"},
            )
            assert r_unauth.status_code == 403

        # Verified intake_officer -> 200
        with patch(
            "app.failures.auth.fetch_supabase_user",
            new=AsyncMock(
                return_value={
                    "id": "op-dash-1",
                    "email": "officer@cipher.gov.in",
                    "email_confirmed_at": "2026-01-01T00:00:00Z",
                    "app_metadata": {"cipher_role": "intake_officer"},
                }
            ),
        ):
            r_ok = client.get(
                "/api/v1/dashboard/intelligence/summary",
                headers={"Authorization": "Bearer officer-jwt"},
            )
            assert r_ok.status_code == 200
            assert "not officer-confirmed" in r_ok.json()["note"].lower()
