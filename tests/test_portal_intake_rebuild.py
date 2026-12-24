"""Comprehensive automated tests for the rebuilt CIPHER Citizen Web Portal Intake."""

import io
import wave
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings
from app.intake.voice import TranscriptionResult
from app.main import create_app


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


def _test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "portal_rebuild.db"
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


def _auth_citizen(client: TestClient, *, name: str | None, email: str) -> tuple[str, dict]:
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


def test_identity_prefill_incomplete_profile_and_ownership(tmp_path: Path) -> None:
    settings = _test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        # Unauthenticated access rejected
        assert client.get("/api/v1/citizen/profile").status_code == 401

        # Incomplete profile cannot start intake until updated via separate profile endpoint
        tok_inc, prof_inc = _auth_citizen(client, name=None, email="noname@gmail.com")
        assert prof_inc["profile_complete"] is False
        assert prof_inc["profile_issue"] is not None
        h_inc = {"Authorization": f"Bearer {tok_inc}"}
        assert (
            client.post(
                "/api/v1/intake/sessions",
                headers=h_inc,
                json={"processing_mode": "offline", "preferred_language": "English"},
            ).status_code
            == 400
        )

        # Fix profile separately -> now allowed
        fixed = client.patch(
            "/api/v1/citizen/profile",
            headers=h_inc,
            json={"full_name": "Aarav Sharma"},
        )
        assert fixed.status_code == 200
        assert fixed.json()["profile_complete"] is True

        sess = client.post(
            "/api/v1/intake/sessions",
            headers=h_inc,
            json={"processing_mode": "offline", "preferred_language": "English"},
        )
        assert sess.status_code == 200
        conv_id = sess.json()["conversation_id"]
        assert sess.json()["profile"]["full_name"] == "Aarav Sharma"
        assert sess.json()["profile"]["email"] == "noname@gmail.com"

        # Another citizen cannot access this session
        tok_other, _ = _auth_citizen(client, name="Other User", email="other@gmail.com")
        assert (
            client.get(
                f"/api/v1/intake/sessions/{conv_id}",
                headers={"Authorization": f"Bearer {tok_other}"},
            ).status_code
            == 403
        )


def test_upi_15000_one_time_question_engine_and_restart_persistence(tmp_path: Path) -> None:
    settings = _test_settings(tmp_path)
    app1 = create_app(settings)

    with TestClient(app1) as client:
        tok, _ = _auth_citizen(client, name="Priya Nair", email="priya.nair@gmail.com")
        headers = {"Authorization": f"Bearer {tok}"}

        sess = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_id = sess["conversation_id"]

        # Upload screenshot evidence first
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        up_res = client.post(
            f"/api/v1/intake/sessions/{conv_id}/evidence",
            headers=headers,
            files={"file": ("transaction-screenshot.png", png_bytes, "image/png")},
        )
        assert up_res.status_code == 200
        assert len(up_res.json()["evidence"]) == 1

        # Rejected executable signature
        bad_res = client.post(
            f"/api/v1/intake/sessions/{conv_id}/evidence",
            headers=headers,
            files={"file": ("malware.exe", b"MZ\x90\x00bad", "application/octet-stream")},
        )
        assert bad_res.status_code == 400

        # Mock Ollama Qwen3 8B:
        # Turn 1: Extracts narrative, amount, yesterday; proposes incident_time
        # Turn 2: Extracts incident_time="7 PM"; even if LLM tries to ask citizen_name or incident_time again,
        #         backend MUST suppress it and ask payment_platform or incident_location!
        app1.state.ai_runtime.ollama.chat_json = AsyncMock(
            side_effect=[
                {
                    "citizen_response": "I understand that you are reporting an unauthorized financial transaction involving Rs. 15,000. Could you share the approximate time of the transaction?",
                    "extracted_fields": {
                        "complaint_narrative": "Unauthorized UPI debit of Rs. 15,000 yesterday.",
                        "financial_loss_amount": "15000",
                        "financial_currency": "INR",
                        "incident_date": "yesterday",
                    },
                    "proposed_next_question_field": "incident_time",
                    "proposed_next_question_text": "Could you share the approximate time of the transaction?",
                    "detected_language": "English",
                    "uncertain_fields": [],
                },
                {
                    "citizen_response": "Thank you. What is your name?",
                    "extracted_fields": {
                        "incident_time": "Around 7 PM",
                    },
                    # LLM maliciously/erroneously tries to re-ask incident_time or ask citizen_name!
                    "proposed_next_question_field": "citizen_name",
                    "proposed_next_question_text": "What is your name?",
                    "detected_language": "English",
                    "uncertain_fields": [],
                },
                {
                    "citizen_response": "Got it, thanks.",
                    "extracted_fields": {},
                    "proposed_next_question_field": "incident_location",
                    "proposed_next_question_text": "Where were you?",
                    "detected_language": "English",
                    "uncertain_fields": [],
                },
            ]
        )

        t1 = client.post(
            f"/api/v1/intake/sessions/{conv_id}/messages",
            headers=headers,
            json={
                "message_text": "My bank account was debited by Rs. 15,000 through an unauthorized UPI transaction yesterday. I have attached a screenshot."
            },
        )
        assert t1.status_code == 200
        d1 = t1.json()
        assert d1["grievance_id"] is None  # Never auto-registered in draft stage
        assert d1["fields"]["financial_loss_amount"] == "15000"
        assert d1["current_question_key"] == "incident_time"

        # Turn 2: Citizen answers "Around 7 PM." -> backend suppresses citizen_name & moves to payment_platform
        t2 = client.post(
            f"/api/v1/intake/sessions/{conv_id}/messages",
            headers=headers,
            json={"message_text": "Around 7 PM."},
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert d2["fields"]["incident_time"] == "Around 7 PM"
        assert d2["current_question_key"] == "payment_platform"
        assert "What is your name" not in d2["messages"][-1]["original_text"]

        # Turn 3: Citizen says "I don't know" -> marked CITIZEN_DOES_NOT_KNOW, stored as UNKNOWN, never re-asked
        t3 = client.post(
            f"/api/v1/intake/sessions/{conv_id}/messages",
            headers=headers,
            json={"message_text": "I don't know"},
        )
        assert t3.status_code == 200
        d3 = t3.json()
        assert d3["fields"]["payment_platform"] == "UNKNOWN"
        assert d3["current_question_key"] != "payment_platform"

    # Simulate backend restart with a brand new app instance on the same SQLite DB
    app2 = create_app(settings)
    with TestClient(app2) as client2:
        headers = {"Authorization": f"Bearer {tok}"}
        reloaded = client2.get(f"/api/v1/intake/sessions/{conv_id}", headers=headers)
        assert reloaded.status_code == 200
        ledger_by_key = {e["field_key"]: e for e in reloaded.json()["question_ledger"]}
        assert ledger_by_key["incident_time"]["asked_count"] == 1
        assert ledger_by_key["incident_time"]["question_status"] == "ANSWERED"
        assert ledger_by_key["payment_platform"]["asked_count"] == 1
        assert ledger_by_key["payment_platform"]["question_status"] == "CITIZEN_DOES_NOT_KNOW"

        # Manual field edit
        edited = client2.patch(
            f"/api/v1/intake/sessions/{conv_id}/fields",
            headers=headers,
            json={"field_key": "payment_platform", "value": "HDFC Bank UPI"},
        )
        assert edited.status_code == 200
        assert edited.json()["fields"]["payment_platform"] == "HDFC Bank UPI"

        # Explicit confirmation registers ONCE, idempotently
        reg1 = client2.post(
            f"/api/v1/intake/sessions/{conv_id}/register",
            headers=headers,
            json={"confirmed": True},
        )
        assert reg1.status_code == 200
        gid = reg1.json()["grievance_id"]
        assert gid.startswith("CIPHER-")
        assert reg1.json()["already_registered"] is False

        reg2 = client2.post(
            f"/api/v1/intake/sessions/{conv_id}/register",
            headers=headers,
            json={"confirmed": True},
        )
        assert reg2.status_code == 200
        assert reg2.json()["grievance_id"] == gid
        assert reg2.json()["already_registered"] is True


def test_dual_ai_no_silent_fallback_and_voice_preservation(tmp_path: Path) -> None:
    settings = _test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        tok, _ = _auth_citizen(client, name="Rohan Verma", email="rohan@gmail.com")
        headers = {"Authorization": f"Bearer {tok}"}

        # Online mode without consent must be rejected
        no_consent = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "online", "online_consent_given": False},
        )
        assert no_consent.status_code == 400

        # Start in Offline mode
        sess = client.post(
            "/api/v1/intake/sessions",
            headers=headers,
            json={"processing_mode": "offline", "preferred_language": "English"},
        ).json()
        conv_id = sess["conversation_id"]

        # If Ollama fails in Offline mode -> 503, input preserved, NO silent switch to Sarvam!
        app.state.ai_runtime.ollama.chat_json = AsyncMock(side_effect=RuntimeError("Ollama down"))
        fail_resp = client.post(
            f"/api/v1/intake/sessions/{conv_id}/messages",
            headers=headers,
            json={"message_text": "My Instagram account was hacked yesterday."},
        )
        assert fail_resp.status_code == 503
        assert fail_resp.json()["detail"]["mode"] == "offline"
        assert fail_resp.json()["detail"]["preserved_message_id"].startswith("msg-")

        # Voice transcription in Offline mode preserves audio evidence & raw transcript
        app.state.ai_runtime.whisper.transcribe = AsyncMock(
            return_value=TranscriptionResult(
                transcript="Someone hacked my Instagram account in Mumbai.",
                detected_language="English",
                confidence=0.92,
                provider="faster-whisper-small-int8",
                available=True,
            )
        )
        stt_resp = client.post(
            f"/api/v1/intake/sessions/{conv_id}/voice/transcribe",
            headers=headers,
            files={"audio": ("clip.wav", _make_wav_bytes(), "audio/wav")},
        )
        assert stt_resp.status_code == 200
        assert stt_resp.json()["raw_transcript"] == "Someone hacked my Instagram account in Mumbai."
        assert stt_resp.json()["audio_evidence_id"].startswith("ev-")

        # Explicit switch to Online mode (with consent) invokes Sarvam LLM
        sw = client.post(
            f"/api/v1/intake/sessions/{conv_id}/mode",
            headers=headers,
            json={"processing_mode": "online", "online_consent_given": True},
        )
        assert sw.status_code == 200
        assert sw.json()["processing_mode"] == "online"

        mock_sarvam_resp = MagicMock()
        mock_sarvam_resp.status_code = 200
        mock_sarvam_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": '{"citizen_response":"Recorded your Instagram account hack in Mumbai.","extracted_fields":{"complaint_narrative":"Instagram account hacked in Mumbai","incident_location":"Mumbai","affected_account_or_service":"Instagram"},"proposed_next_question_field":"incident_date","proposed_next_question_text":"On which date did this happen?","detected_language":"English","uncertain_fields":[]}'
                    }
                }
            ]
        }
        app.state.sarvam_client._client.post = AsyncMock(return_value=mock_sarvam_resp)

        voice_submit = client.post(
            f"/api/v1/intake/sessions/{conv_id}/messages",
            headers=headers,
            json={
                "message_text": "Someone hacked my Instagram account in Mumbai.",
                "input_type": "voice",
                "raw_transcript": stt_resp.json()["raw_transcript"],
                "corrected_transcript": "Someone hacked my Instagram account in Mumbai.",
                "transcription_provider": stt_resp.json()["provider"],
                "stt_request_id": stt_resp.json()["request_id"],
                "audio_evidence_id": stt_resp.json()["audio_evidence_id"],
            },
        )
        assert voice_submit.status_code == 200
        assert voice_submit.json()["fields"]["incident_location"] == "Mumbai"
        assert voice_submit.json()["provider_status"]["last_provider"].startswith("Sarvam")
