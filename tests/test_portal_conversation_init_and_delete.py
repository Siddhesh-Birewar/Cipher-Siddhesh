"""Targeted tests for web portal conversation initialization and persistent deletion."""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db.models import (
    AuditEventRecord,
    ConversationRecord,
    EvidenceRecord,
    GrievanceConfirmationChallengeRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
    IntakeMessageRecord,
)
from app.main import create_app


def _test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "portal_init_delete.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        telegram_bot_token=None,
        gmail_enabled=False,
        gmail_token_encryption_key=Fernet.generate_key().decode("utf-8"),
        sarvam_stt_api_key="sk_test_sarvam_stt_123456",
        sarvam_llm_api_key="sk_test_sarvam_llm_123456",
        sarvam_llm_enabled=True,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )


def _auth_citizen(client: TestClient, *, name: str, email: str) -> tuple[str, dict]:
    resp = client.post(
        "/api/v1/citizen/auth/session",
        json={
            "full_name": name,
            "email": email,
            "email_verified": True,
            "preferred_language": "English",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    return data["session_token"], data["profile"]


def test_new_session_has_no_premature_intro_message(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path))
    with TestClient(app) as client:
        tok, _ = _auth_citizen(client, name="Asha Patil", email="asha.init@example.com")
        headers = {"Authorization": f"Bearer {tok}"}

        create_resp = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "offline", "preferred_language": "English"},
        )
        assert create_resp.status_code == 200
        sess = create_resp.json()
        assert sess["messages"] == []
        conv_id = sess["conversation_id"]

        get_resp = client.get(f"/api/v1/intake/sessions/{conv_id}", headers=headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["messages"] == []


def test_delete_unregistered_conversation_cleans_db_and_storage_keeps_audit(tmp_path: Path) -> None:
    settings = _test_settings(tmp_path)
    app = create_app(settings)
    with TestClient(app) as client:
        tok, prof = _auth_citizen(client, name="Rohan Verma", email="rohan.del@example.com")
        headers = {"Authorization": f"Bearer {tok}"}

        sess = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_id = sess["conversation_id"]
        draft_id = sess["draft_id"]

        # Create a real local storage object + EvidenceRecord attached to the unregistered conversation
        ev_key = f"web_portal/{conv_id}/note.txt"
        ev_file = Path(settings.evidence_storage_dir) / ev_key
        ev_file.parent.mkdir(parents=True, exist_ok=True)
        ev_file.write_bytes(b"temporary citizen draft evidence")

        async def _seed_evidence() -> None:
            async with app.state.session_factory() as db:
                db.add(
                    EvidenceRecord(
                        evidence_id="ev-del-test-1",
                        draft_id=draft_id,
                        conversation_id=conv_id,
                        original_filename="note.txt",
                        detected_mime_type="text/plain",
                        file_size=32,
                        sha256_hash="a" * 64,
                        storage_object_key=ev_key,
                        evidence_type="document",
                        uploaded_by_ref=prof["citizen_id"],
                    )
                )
                db.add(
                    IntakeMessageRecord(
                        message_id="msg-del-test-1",
                        conversation_id=conv_id,
                        draft_id=draft_id,
                        citizen_id=prof["citizen_id"],
                        role="citizen",
                        input_type="text",
                        processing_mode="offline",
                        original_text="Accidental test message",
                        selected_language="English",
                        processing_status="COMPLETED",
                    )
                )
                await db.commit()

        asyncio.run(_seed_evidence())

        listed = client.get("/api/v1/intake/sessions", headers=headers).json()["sessions"]
        target = next(s for s in listed if s["conversation_id"] == conv_id)
        assert target["evidence_count"] == 1

        del_resp = client.delete(f"/api/v1/intake/sessions/{conv_id}", headers=headers)
        assert del_resp.status_code == 200
        assert del_resp.json() == {
            "deleted": True,
            "conversation_id": conv_id,
            "deleted_evidence_count": 1,
        }

        # File removed from storage
        assert not ev_file.exists()

        # Cannot resume or delete again
        assert client.get(f"/api/v1/intake/sessions/{conv_id}", headers=headers).status_code == 404
        assert client.delete(f"/api/v1/intake/sessions/{conv_id}", headers=headers).status_code == 404

        # Verify DB rows cleaned and audit events preserved
        async def _verify_db() -> None:
            async with app.state.session_factory() as db:
                assert (
                    await db.execute(
                        select(ConversationRecord).where(ConversationRecord.conversation_id == conv_id)
                    )
                ).scalar_one_or_none() is None
                assert (
                    await db.execute(
                        select(GrievanceDraftRecord).where(GrievanceDraftRecord.conversation_id == conv_id)
                    )
                ).scalar_one_or_none() is None
                assert (
                    await db.execute(
                        select(IntakeMessageRecord).where(IntakeMessageRecord.conversation_id == conv_id)
                    )
                ).scalar_one_or_none() is None
                assert (
                    await db.execute(
                        select(EvidenceRecord).where(EvidenceRecord.conversation_id == conv_id)
                    )
                ).scalar_one_or_none() is None
                audits = (
                    await db.execute(
                        select(AuditEventRecord.event_type).where(
                            AuditEventRecord.conversation_id == conv_id
                        )
                    )
                ).scalars().all()
                assert "portal_intake_session_started" in audits
                assert "portal_intake_session_deleted" in audits

        asyncio.run(_verify_db())


def test_delete_conversation_auth_and_protection_rules(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path))
    with TestClient(app) as client:
        tok_a, prof_a = _auth_citizen(client, name="Citizen A", email="cit.a@example.com")
        tok_b, _ = _auth_citizen(client, name="Citizen B", email="cit.b@example.com")
        h_a = {"Authorization": f"Bearer {tok_a}"}
        h_b = {"Authorization": f"Bearer {tok_b}"}

        # 1. Cross-user deletion rejected (403)
        sess_a = client.post(
            "/api/v1/intake/sessions",
            headers=h_a,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_a = sess_a["conversation_id"]
        assert client.delete(f"/api/v1/intake/sessions/{conv_a}", headers=h_b).status_code == 403
        assert client.delete(f"/api/v1/intake/sessions/{conv_a}").status_code == 401

        # 2. Registered grievance cannot be deleted (409)
        sess_reg = client.post(
            "/api/v1/intake/sessions",
            headers=h_a,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_reg = sess_reg["conversation_id"]
        draft_reg = sess_reg["draft_id"]

        async def _seed_grievance() -> None:
            async with app.state.session_factory() as db:
                db.add(
                    GrievanceRecord(
                        grievance_id="GRV-PROT-001",
                        draft_id=draft_reg,
                        conversation_id=conv_reg,
                        status="registered",
                        citizen_name=prof_a.get("full_name") or "Citizen A",
                        citizen_email=prof_a.get("email") or "cit.a@example.com",
                        category="cybercrime",
                        location="Pune",
                        description="Official registered grievance",
                        language="English",
                        original_text="Official registered grievance",
                        normalized_text="Official registered grievance",
                        originating_channel="web_portal",
                    )
                )
                await db.commit()

        asyncio.run(_seed_grievance())

        reg_del = client.delete(f"/api/v1/intake/sessions/{conv_reg}", headers=h_a)
        assert reg_del.status_code == 409
        assert "registered grievance" in reg_del.json()["detail"].lower()

        # 3. Pending registration challenge blocks deletion (409)
        sess_pend = client.post(
            "/api/v1/intake/sessions",
            headers=h_a,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_pend = sess_pend["conversation_id"]
        draft_pend = sess_pend["draft_id"]

        async def _seed_pending() -> None:
            async with app.state.session_factory() as db:
                db.add(
                    GrievanceConfirmationChallengeRecord(
                        challenge_id="ch-pend-001",
                        draft_id=draft_pend,
                        conversation_id=conv_pend,
                        citizen_id=prof_a["citizen_id"],
                        channel="web_portal",
                        draft_version=1,
                        snapshot_digest="1" * 64,
                        challenge_hash="0" * 64,
                        status="PENDING",
                        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
                    )
                )
                await db.commit()

        asyncio.run(_seed_pending())

        pend_del = client.delete(f"/api/v1/intake/sessions/{conv_pend}", headers=h_a)
        assert pend_del.status_code == 409
        assert "in progress" in pend_del.json()["detail"].lower()
