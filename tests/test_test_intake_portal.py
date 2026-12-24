"""Tests for the isolated /api/v1/test/intake portal endpoints and safety gates."""

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.test_intake.sarvam_client import SarvamClient


def test_test_intake_disabled_returns_403(tmp_path: Path) -> None:
    cfg = Settings(
        telegram_bot_token=None,
        test_intake_mode=False,
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'disabled.db'}",
    )
    app = create_app(settings=cfg)
    with TestClient(app) as client:
        resp = client.post("/api/v1/test/intake/sessions", json={})
        assert resp.status_code == 403


def test_test_intake_full_isolated_flow_mocked_sarvam(tmp_path: Path) -> None:
    def sarvam_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/speech-to-text"):
            return httpx.Response(
                200,
                json={
                    "request_id": "stt-mock-1",
                    "transcript": "माझ्या बँक खात्यातून पैसे काढले गेले आहेत.",
                    "language_code": "mr-IN",
                },
            )
        if "/chat/completions" in url:
            return httpx.Response(
                200,
                json={
                    "id": "llm-mock-1",
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "citizen_response": "मला समजले.",
                                        "conversation_language": "mr-IN",
                                        "extracted_fields": {
                                            "complaint_description": "Unauthorized bank account withdrawal",
                                            "incident_location": "Pune",
                                        },
                                        "classification_proposal": {"status": "NOT_ASSESSED"},
                                        "missing_fields": ["incident_date"],
                                        "next_question": "ही घटना कोणत्या दिवशी घडली?",
                                        "completeness_status": "PARTIAL",
                                        "field_provenance": {"complaint_description": "Extracted by AI"},
                                        "review_required": True,
                                    }
                                )
                            }
                        }
                    ],
                    "usage": {"total_tokens": 120},
                },
            )
        return httpx.Response(404)

    cfg = Settings(
        telegram_bot_token=None,
        test_intake_mode=True,
        sarvam_stt_api_key="sk_test_stt",
        sarvam_llm_api_key="sk_test_llm",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'portal.db'}",
    )
    app = create_app(settings=cfg)
    mock_http = httpx.Client()
    mock_http.close()

    with TestClient(app) as client:
        # Inject mocked SarvamClient
        app.state.sarvam_client = SarvamClient(
            stt_api_key="sk_test_stt",
            llm_api_key="sk_test_llm",
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(sarvam_handler)),
        )

        # 1. Create session
        s_resp = client.post(
            "/api/v1/test/intake/sessions",
            json={"selected_language": "Marathi", "selected_language_code": "mr-IN"},
        )
        assert s_resp.status_code == 200
        sid = s_resp.json()["session_id"]

        # 2. Transcribe audio -> STT
        t_resp = client.post(
            "/api/v1/test/intake/transcribe",
            data={"session_id": sid, "language_code": "unknown"},
            files={"file": ("voice.wav", b"RIFF....WAVE", "audio/wav")},
        )
        assert t_resp.status_code == 200
        assert t_resp.json()["result"]["language_code"] == "mr-IN"

        # 3. Send transcript -> Sarvam LLM
        m_resp = client.post(
            f"/api/v1/test/intake/sessions/{sid}/messages",
            json={"text": t_resp.json()["result"]["transcript"], "source": "voice_transcript"},
        )
        assert m_resp.status_code == 200
        m_data = m_resp.json()
        assert m_data["extracted_fields"]["incident_location"] == "Pune"
        assert m_data["last_llm_diag"]["json_valid"] is True

        # 4. Upload attachment
        a_resp = client.post(
            f"/api/v1/test/intake/sessions/{sid}/attachments",
            files={"file": ("evidence.pdf", b"%PDF-1.4\ntest", "application/pdf")},
        )
        assert a_resp.status_code == 200
        assert len(a_resp.json()["attachments"]) == 1

        # 5. Save isolated test draft (TEST-CIPHER-00001)
        d_resp = client.post(f"/api/v1/test/intake/sessions/{sid}/save-draft")
        assert d_resp.status_code == 200
        assert d_resp.json()["test_reference_id"].startswith("TEST-CIPHER-")
        assert d_resp.json()["stage"] == "saved"

        # 6. Reset session
        del_resp = client.delete(f"/api/v1/test/intake/sessions/{sid}")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True
