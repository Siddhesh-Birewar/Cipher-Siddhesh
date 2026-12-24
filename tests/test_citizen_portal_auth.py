"""Comprehensive tests for CIPHER Citizen Portal Authentication, ALTCHA PoW, Validation, and RLS/Security."""

import base64
import datetime
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import altcha
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db.models import CitizenPortalProfileRecord
from app.main import create_app


def _build_auth_test_settings(tmp_path: Path, *, hmac_key: str | None = "test-altcha-hmac-secret-key-123456") -> Settings:
    db_file = tmp_path / "portal_auth_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        storage_backend="local",
        evidence_storage_dir=str(tmp_path / "evidence"),
        media_storage_dir=str(tmp_path / "media"),
        supabase_url="https://example-project.supabase.co",
        supabase_publishable_key="sb_publishable_test_key",
        supabase_secret_key="sb_secret_test_service_role_key",
        altcha_hmac_key=hmac_key,
        altcha_max_number=500,
        portal_base_url="http://127.0.0.1:8443",
        telegram_bot_token=None,
        gmail_enabled=False,
        ollama_chat_model="qwen3:8b",
        whisper_model="small",
    )


def _solve_challenge_payload(challenge_json: dict) -> str:
    sol = altcha.solve_challenge_v1(
        challenge_json["challenge"],
        challenge_json["salt"],
        challenge_json["algorithm"],
        challenge_json["maxnumber"],
    )
    assert sol is not None
    obj = {
        "algorithm": challenge_json["algorithm"],
        "challenge": challenge_json["challenge"],
        "number": sol.number,
        "salt": challenge_json["salt"],
        "signature": challenge_json["signature"],
    }
    return base64.b64encode(json.dumps(obj).encode("utf-8")).decode("utf-8")


def _base_india_payload(altcha_payload: str) -> dict:
    return {
        "full_name": "अदिती कुलकर्णी",
        "gender": "Female",
        "address": "42 Paud Road, Kothrud, Pune",
        "country_code": "IN",
        "state_code": "MH",
        "district_code": "Pune",
        "postal_code": "411038",
        "mobile_number": "9876501234",
        "secondary_phone": "02025432100",
        "email": "aditi.portal.test@example.com",
        "altcha_payload": altcha_payload,
    }


def test_geo_dataset_and_altcha_challenge_fail_closed_without_hmac(tmp_path: Path) -> None:
    settings_no_hmac = _build_auth_test_settings(tmp_path, hmac_key=None)
    with TestClient(create_app(settings_no_hmac)) as client:
        geo_resp = client.get("/api/v1/citizen/auth/geo")
        assert geo_resp.status_code == 200
        geo = geo_resp.json()
        assert geo["countries"][0]["code"] == "IN"
        assert len(geo["india_states"]) == 36

        ch_resp = client.get("/api/v1/citizen/auth/altcha/challenge")
        assert ch_resp.status_code == 503


def test_registration_success_replay_protection_and_activation(tmp_path: Path) -> None:
    settings = _build_auth_test_settings(tmp_path)
    fake_uuid = "11111111-2222-3333-4444-555555555555"

    with TestClient(create_app(settings)) as client:
        ch = client.get("/api/v1/citizen/auth/altcha/challenge").json()
        assert "signature" in ch
        assert "test-altcha-hmac" not in json.dumps(ch)
        solved = _solve_challenge_payload(ch)

        mock_invite_resp = httpx.Response(200, json={"id": fake_uuid, "email": "aditi.portal.test@example.com"})
        with patch("app.citizen.portal_auth.httpx.AsyncClient.post", new=AsyncMock(return_value=mock_invite_resp)) as mock_post:
            r1 = client.post("/api/v1/citizen/auth/register", json=_base_india_payload(solved))
            assert r1.status_code == 202
            assert r1.json()["status"] == "pending_activation"
            assert mock_post.await_count == 1

            # Replay same ALTCHA payload must be rejected before calling Supabase
            r_replay = client.post("/api/v1/citizen/auth/register", json=_base_india_payload(solved))
            assert r_replay.status_code == 400
            assert mock_post.await_count == 1

        # Unauthenticated profile access must fail with 401
        assert client.get("/api/v1/citizen/auth/profile").status_code == 401

        # Unconfirmed user cannot activate profile
        unconfirmed_user = {"id": fake_uuid, "email": "aditi.portal.test@example.com", "email_confirmed_at": None}
        with patch("app.citizen.portal_auth.fetch_supabase_user", new=AsyncMock(return_value=unconfirmed_user)):
            r_unconf = client.post("/api/v1/citizen/auth/activate-complete", headers={"Authorization": "Bearer tok"})
            assert r_unconf.status_code == 403

        # Confirmed user activates profile and can read/update only their own profile
        confirmed_user = {"id": fake_uuid, "email": "aditi.portal.test@example.com", "email_confirmed_at": "2026-12-16T05:00:00Z"}
        with patch("app.citizen.portal_auth.fetch_supabase_user", new=AsyncMock(return_value=confirmed_user)):
            r_act = client.post("/api/v1/citizen/auth/activate-complete", headers={"Authorization": "Bearer tok"})
            assert r_act.status_code == 200
            assert r_act.json()["profile"]["profile_status"] == "ACTIVE"
            assert r_act.json()["profile"]["mobile_number"] == "+919876501234"
            assert r_act.json()["profile"]["mobile_verified"] is False

            r_prof = client.get("/api/v1/citizen/auth/profile", headers={"Authorization": "Bearer tok"})
            assert r_prof.status_code == 200
            assert r_prof.json()["profile"]["full_name"] == "अदिती कुलकर्णी"

        # Different Citizen B cannot read Citizen A's profile (returns uninitialized empty profile)
        other_user = {"id": "99999999-8888-7777-6666-555555555555", "email": "other@example.com", "email_confirmed_at": "2026-12-16T05:00:00Z"}
        with patch("app.citizen.portal_auth.fetch_supabase_user", new=AsyncMock(return_value=other_user)):
            r_other = client.get("/api/v1/citizen/auth/profile", headers={"Authorization": "Bearer tok-b"})
            assert r_other.status_code == 200
            assert r_other.json()["profile"] is None
            assert r_other.json()["initialized"] is False


def test_registration_field_validation_india_and_international(tmp_path: Path) -> None:
    settings = _build_auth_test_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        # Invalid PIN, invalid gender, invalid district for Maharashtra
        ch1 = client.get("/api/v1/citizen/auth/altcha/challenge").json()
        bad = _base_india_payload(_solve_challenge_payload(ch1))
        bad["gender"] = "Other"
        bad["postal_code"] = "12345"
        bad["district_code"] = "Patna"
        bad["mobile_number"] = "123456"
        r_bad = client.post("/api/v1/citizen/auth/register", json=bad)
        assert r_bad.status_code == 422
        errs = r_bad.json()["detail"]["field_errors"]
        assert "gender" in errs
        assert "postal_code" in errs
        assert "district_code" in errs
        assert "mobile_number" in errs

        # International (US) registration without Indian state/district and with 5-digit ZIP
        ch2 = client.get("/api/v1/citizen/auth/altcha/challenge").json()
        intl = {
            "full_name": "Rohan Deshmukh",
            "gender": "Male",
            "address": "742 Evergreen Terrace, Suite 4B",
            "country_code": "US",
            "state_code": None,
            "district_code": None,
            "postal_code": "10001",
            "mobile_number": "+14155550199",
            "secondary_phone": None,
            "email": "rohan.us@example.com",
            "altcha_payload": _solve_challenge_payload(ch2),
        }
        mock_invite = httpx.Response(200, json={"id": "22222222-3333-4444-5555-666666666666", "email": "rohan.us@example.com"})
        with patch("app.citizen.portal_auth.httpx.AsyncClient.post", new=AsyncMock(return_value=mock_invite)):
            r_intl = client.post("/api/v1/citizen/auth/register", json=intl)
            assert r_intl.status_code == 202


def test_tampered_and_expired_altcha_rejected(tmp_path: Path) -> None:
    settings = _build_auth_test_settings(tmp_path)
    with TestClient(create_app(settings)) as client:
        # Tampered signature
        ch = client.get("/api/v1/citizen/auth/altcha/challenge").json()
        solved_raw = json.loads(base64.b64decode(_solve_challenge_payload(ch)).decode("utf-8"))
        solved_raw["signature"] = "0" * 64
        tampered = base64.b64encode(json.dumps(solved_raw).encode("utf-8")).decode("utf-8")

        with patch("app.citizen.portal_auth.httpx.AsyncClient.post", new=AsyncMock()) as mock_post:
            r_tamp = client.post("/api/v1/citizen/auth/register", json=_base_india_payload(tampered))
            assert r_tamp.status_code == 400
            assert mock_post.await_count == 0

        # Expired challenge
        past_exp = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=2)
        exp_ch = altcha.create_challenge_v1(
            altcha.ChallengeOptionsV1(hmac_key="test-altcha-hmac-secret-key-123456", max_number=100, expires=past_exp)
        )
        exp_payload = _solve_challenge_payload(
            {
                "algorithm": exp_ch.algorithm,
                "challenge": exp_ch.challenge,
                "maxnumber": exp_ch.max_number,
                "salt": exp_ch.salt,
                "signature": exp_ch.signature,
            }
        )
        r_exp = client.post("/api/v1/citizen/auth/register", json=_base_india_payload(exp_payload))
        assert r_exp.status_code == 400
