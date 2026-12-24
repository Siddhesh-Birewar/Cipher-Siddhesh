"""End-to-end automated tests for CIPHER Web Portal Grievance Intake (Online Sarvam & Offline Ollama)."""

import io
import json
import wave
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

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
    db_file = tmp_path / "portal_e2e.db"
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


def test_capabilities_and_dual_intake_methods_e2e(tmp_path: Path) -> None:
    settings = _test_settings(tmp_path)
    app = create_app(settings)

    with TestClient(app) as client:
        # 1. Capabilities endpoint works without auth
        cap = client.get("/api/v1/intake/capabilities")
        assert cap.status_code == 200
        cap_json = cap.json()
        assert "online" in cap_json and "offline" in cap_json

        tok_a, _ = _auth_citizen(client, name="Aditi Kulkarni", email="aditi@example.com")
        tok_b, _ = _auth_citizen(client, name="Other Citizen", email="other@example.com")
        headers_a = {"Authorization": f"Bearer {tok_a}"}
        headers_b = {"Authorization": f"Bearer {tok_b}"}

        # 2. Online Sarvam + GUIDED mode
        online_resp = MagicMock()
        online_resp.status_code = 200
        online_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "citizen_response": "Thank you. When did this incident happen?",
                                "extracted_fields": {
                                    "complaint_narrative": "Someone hacked my Instagram account and changed my password.",
                                    "platform_name": "Instagram",
                                },
                                "primary_category": "CYBERCRIME",
                                "subcategory": "Account hacking and unauthorized account access",
                                "is_supported": True,
                                "proposed_urgency": "MEDIUM",
                                "proposed_next_question_field": "incident_date",
                                "proposed_next_question_text": "Approximately when did this incident occur?",
                                "detected_language": "English",
                                "uncertain_fields": [],
                            }
                        )
                    }
                }
            ]
        }
        app.state.sarvam_client._client.post = AsyncMock(return_value=online_resp)

        sess_online = client.post(
            "/api/v1/intake/sessions",
            headers=headers_a,
            json={
                "processing_mode": "online",
                "intake_mode": "GUIDED",
                "online_consent_given": True,
                "preferred_language": "English",
            },
        )
        assert sess_online.status_code == 200
        conv_online = sess_online.json()["conversation_id"]
        assert sess_online.json()["intake_mode"] == "GUIDED"

        msg1 = client.post(
            f"/api/v1/intake/sessions/{conv_online}/messages",
            headers=headers_a,
            json={"message_text": "Someone hacked my Instagram account and changed my password."},
        )
        assert msg1.status_code == 200
        assert app.state.sarvam_client._client.post.await_count == 1
        assert "hacked" in (msg1.json()["fields"]["complaint_narrative"] or "")

        # Switch intake method from GUIDED -> FREEFORM
        sw_method = client.post(
            f"/api/v1/intake/sessions/{conv_online}/intake-method",
            headers=headers_a,
            json={"intake_mode": "FREEFORM"},
        )
        assert sw_method.status_code == 200
        assert sw_method.json()["intake_mode"] == "FREEFORM"

        # Pause and resume
        paused = client.post(f"/api/v1/intake/sessions/{conv_online}/pause", headers=headers_a)
        assert paused.status_code == 200
        assert paused.json()["session_state"] == "PAUSED"

        resumed = client.post(f"/api/v1/intake/sessions/{conv_online}/resume", headers=headers_a)
        assert resumed.status_code == 200
        assert resumed.json()["session_state"] != "PAUSED"

        # Ownership isolation: Citizen B cannot access Citizen A's draft
        forbidden = client.get(f"/api/v1/intake/sessions/{conv_online}", headers=headers_b)
        assert forbidden.status_code in (403, 404)

        # 3. Offline Ollama qwen3:8b + FREEFORM mode -> ZERO Sarvam calls
        app.state.sarvam_client._client.post.reset_mock()
        app.state.ai_runtime.ollama.chat_json = AsyncMock(
            return_value={
                "citizen_response": "I have recorded your online fraud complaint. Please review and confirm.",
                "extracted_fields": {
                    "complaint_narrative": "₹12,500 was deducted via a fake UPI bank verification link in Kothrud, Pune yesterday.",
                    "incident_location": "Kothrud, Pune",
                    "incident_date": "yesterday",
                    "payment_platform": "Google Pay",
                    "financial_loss_amount": "12500",
                },
                "primary_category": "ONLINE_FRAUD",
                "subcategory": "UPI fraud",
                "is_supported": True,
                "proposed_urgency": "HIGH",
                "proposed_next_question_field": None,
                "proposed_next_question_text": None,
                "detected_language": "English",
                "uncertain_fields": [],
            }
        )

        sess_offline = client.post(
            "/api/v1/intake/sessions",
            headers=headers_a,
            json={
                "processing_mode": "offline",
                "intake_mode": "FREEFORM",
                "online_consent_given": False,
                "preferred_language": "English",
            },
        )
        assert sess_offline.status_code == 200
        conv_offline = sess_offline.json()["conversation_id"]

        msg_off = client.post(
            f"/api/v1/intake/sessions/{conv_offline}/messages",
            headers=headers_a,
            json={
                "message_text": "₹12,500 was deducted from my Google Pay UPI account via a fake verification link yesterday in Kothrud, Pune."
            },
        )
        assert msg_off.status_code == 200
        # Strict isolation check: Sarvam MUST NOT be called in Offline mode
        app.state.sarvam_client._client.post.assert_not_called()
        assert app.state.ai_runtime.ollama.chat_json.await_count == 1

        # Upload UTF-8 text evidence in Offline mode -> local extraction
        ev_up = client.post(
            f"/api/v1/intake/sessions/{conv_offline}/evidence",
            headers=headers_a,
            files={"file": ("site_note.txt", b"Observed suspicious UPI merchant ID and scam SMS at 7 AM.", "text/plain")},
        )
        assert ev_up.status_code == 200
        ev_list = ev_up.json()["evidence"]
        assert len(ev_list) == 1
        assert ev_list[0]["extraction_status"] == "SUCCEEDED"
        assert ev_list[0]["extraction_provider"] == "local:text_utf8"
        assert "scam SMS" in (ev_list[0]["extracted_text"] or "")

        # Evidence status polling endpoint
        ev_id = ev_list[0]["evidence_id"]
        ev_status = client.get(
            f"/api/v1/intake/sessions/{conv_offline}/evidence/{ev_id}/status",
            headers=headers_a,
        )
        assert ev_status.status_code == 200
        assert ev_status.json()["evidence_id"] == ev_id

        # Field edit endpoint
        patch_field = client.patch(
            f"/api/v1/intake/sessions/{conv_offline}/fields",
            headers=headers_a,
            json={"field_key": "incident_location", "value": "Paud Road, Kothrud, Pune"},
        )
        assert patch_field.status_code == 200
        assert patch_field.json()["fields"]["incident_location"] == "Paud Road, Kothrud, Pune"

        # Explicit confirmation required
        no_confirm = client.post(
            f"/api/v1/intake/sessions/{conv_offline}/register",
            headers=headers_a,
            json={"confirmed": False},
        )
        assert no_confirm.status_code == 400

        # Register atomically
        reg = client.post(
            f"/api/v1/intake/sessions/{conv_offline}/register",
            headers=headers_a,
            json={"confirmed": True},
        )
        assert reg.status_code == 200
        reg_json = reg.json()
        gid = reg_json["grievance_id"]
        assert gid.startswith("CIPHER-")
        assert reg_json["session"]["processing_mode"] == "offline"

        # Citizen Grievances & Updates reflect the registered grievance
        g_list = client.get("/api/v1/intake/grievances", headers=headers_a)
        assert g_list.status_code == 200
        assert any(g["grievance_id"] == gid for g in g_list.json()["grievances"])

        u_list = client.get("/api/v1/intake/updates", headers=headers_a)
        assert u_list.status_code == 200
        assert isinstance(u_list.json()["updates"], list)
