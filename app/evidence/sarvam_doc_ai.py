"""On-demand officer-triggered Sarvam Vision 1.5 Document AI service (deferred from intake)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

import httpx

DocumentAIAction = Literal["Digitise", "Extract"]
InitialEvidenceState = "STORED_PENDING_REVIEW"


@dataclass(slots=True)
class OfficerDocumentAIRequest:
    evidence_id: str
    officer_id: str
    officer_role: str
    action: DocumentAIAction
    purpose: str
    language_code: str = "en-IN"


@dataclass(slots=True)
class OfficerDocumentAIResult:
    evidence_id: str
    sarvam_job_id: str
    action: DocumentAIAction
    status: str
    engine: str = "sarvam-vision-1.5"
    extracted_text: str = ""
    structured_fields: dict[str, Any] = field(default_factory=dict)
    page_metadata: list[dict[str, Any]] = field(default_factory=list)
    extracted_text_untrusted: bool = True
    officer_id: str = ""
    completed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SarvamDocumentAIClient:
    """Explicit officer-only Sarvam Vision 1.5 Document AI client (never invoked during intake)."""

    def __init__(self, *, api_key: str | None, base_url: str = "https://api.sarvam.ai", http_client: httpx.AsyncClient | None = None) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._external = http_client is not None
        self._client = http_client or httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0))

    async def close(self) -> None:
        if not self._external:
            await self._client.aclose()

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise RuntimeError("Sarvam API key is not configured.")
        return {"api-subscription-key": self._api_key}

    async def get_capabilities(self) -> dict[str, Any]:
        """Query official Sarvam Document AI capabilities (`GET /doc-ai/v1/capabilities`)."""
        resp = await self._client.get(f"{self._base_url}/doc-ai/v1/capabilities", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    async def process_on_officer_request(
        self,
        req: OfficerDocumentAIRequest,
        *,
        file_bytes: bytes,
        filename: str,
        mime_type: str,
    ) -> OfficerDocumentAIResult:
        """Submit, poll, and fetch Sarvam Vision 1.5 Document AI result strictly on officer authorization."""
        if req.officer_role not in {"admin", "supervisor", "intake_officer", "restricted_specialist"}:
            raise PermissionError("Authorized CIPHER officer role required to trigger Sarvam Document AI.")
        if not file_bytes:
            raise ValueError("Cannot process empty evidence file.")

        # Submit Document AI job
        files = {"file": (filename, file_bytes, mime_type)}
        data = {"action": req.action.lower(), "language": req.language_code}
        submit = await self._client.post(
            f"{self._base_url}/doc-ai/v1/jobs",
            headers=self._headers(),
            files=files,
            data=data,
        )
        submit.raise_for_status()
        job_data = submit.json()
        job_id = str(job_data.get("job_id") or f"docai-{uuid.uuid4().hex[:12]}")

        # Poll job status
        status_resp = await self._client.get(
            f"{self._base_url}/doc-ai/v1/jobs/{job_id}",
            headers=self._headers(),
        )
        status_resp.raise_for_status()
        st_json = status_resp.json()

        return OfficerDocumentAIResult(
            evidence_id=req.evidence_id,
            sarvam_job_id=job_id,
            action=req.action,
            status=str(st_json.get("status") or "COMPLETED"),
            extracted_text=str(st_json.get("extracted_text") or ""),
            structured_fields=dict(st_json.get("structured_fields") or {}),
            page_metadata=list(st_json.get("page_metadata") or []),
            extracted_text_untrusted=True,
            officer_id=req.officer_id,
        )
