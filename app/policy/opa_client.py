"""Private authenticated HTTP client for OPA v1 deterministic policy decisions."""

from __future__ import annotations

from typing import Any

import httpx


class OPAEvaluationError(RuntimeError):
    """Raised when OPA is unreachable, times out, or returns a malformed response."""


class OPAClient:
    """Private backend client for OPA (`data.cipher.runtime.decision`)."""

    def __init__(self, *, base_url: str = "http://127.0.0.1:8181", timeout_seconds: float = 3.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(f"{self._base_url}/health")
                return resp.status_code == 200
        except Exception:
            return False

    async def evaluate_runtime_decision(self, opa_input: dict[str, Any]) -> dict[str, Any]:
        """Evaluate `data.cipher.runtime.decision` with fail-closed validation."""
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/v1/data/cipher/runtime/decision",
                    json={"input": opa_input},
                )
        except httpx.TimeoutException as exc:
            raise OPAEvaluationError("OPA evaluation timed out") from exc
        except Exception as exc:
            raise OPAEvaluationError(f"OPA unavailable: {type(exc).__name__}") from exc

        if resp.status_code != 200:
            raise OPAEvaluationError(f"OPA returned HTTP {resp.status_code}")

        try:
            body = resp.json()
        except Exception as exc:
            raise OPAEvaluationError("OPA returned non-JSON response") from exc

        result = body.get("result") if isinstance(body, dict) else None
        if not isinstance(result, dict) or ("status" not in result and "outcome" not in result):
            raise OPAEvaluationError("OPA returned malformed decision payload")
        return result

    async def evaluate_authority_decision(self, authority_input: dict[str, Any]) -> dict[str, Any]:
        """Evaluate `data.cipher.authority.decision` (`master-authority-v1.0.0`) with fail-closed validation."""
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/v1/data/cipher/authority/decision",
                    json={"input": authority_input},
                )
        except httpx.TimeoutException as exc:
            raise OPAEvaluationError("OPA authority evaluation timed out") from exc
        except Exception as exc:
            raise OPAEvaluationError(f"OPA unavailable: {type(exc).__name__}") from exc

        if resp.status_code != 200:
            raise OPAEvaluationError(f"OPA returned HTTP {resp.status_code}")

        try:
            body = resp.json()
        except Exception as exc:
            raise OPAEvaluationError("OPA returned non-JSON response") from exc

        result = body.get("result") if isinstance(body, dict) else None
        if not isinstance(result, dict) or "outcome" not in result:
            raise OPAEvaluationError("OPA returned malformed authority decision payload")
        return result

    async def put_policy(self, policy_id: str, rego_source: str) -> dict[str, Any]:
        """Atomically upload/replace a named Rego policy module on OPA (`PUT /v1/policies/{id}`)."""
        pid = policy_id.strip().lstrip("/")
        if not pid:
            raise OPAEvaluationError("OPA policy_id is required")
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.put(
                    f"{self._base_url}/v1/policies/{pid}",
                    content=rego_source.encode("utf-8"),
                    headers={"Content-Type": "text/plain"},
                )
        except httpx.TimeoutException as exc:
            raise OPAEvaluationError("OPA policy upload timed out") from exc
        except Exception as exc:
            raise OPAEvaluationError(f"OPA unavailable during policy upload: {type(exc).__name__}") from exc

        if resp.status_code not in (200, 201):
            detail = (resp.text or "").strip()[:400]
            raise OPAEvaluationError(f"OPA rejected policy '{pid}' (HTTP {resp.status_code}): {detail}")
        try:
            return resp.json()
        except Exception:
            return {"status": "ok", "policy_id": pid}

    async def delete_policy(self, policy_id: str) -> dict[str, Any]:
        """Remove a named Rego policy module from OPA (`DELETE /v1/policies/{id}`)."""
        pid = policy_id.strip().lstrip("/")
        if not pid:
            raise OPAEvaluationError("OPA policy_id is required")
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.delete(f"{self._base_url}/v1/policies/{pid}")
        except httpx.TimeoutException as exc:
            raise OPAEvaluationError("OPA policy delete timed out") from exc
        except Exception as exc:
            raise OPAEvaluationError(f"OPA unavailable during policy delete: {type(exc).__name__}") from exc

        if resp.status_code not in (200, 204, 404):
            detail = (resp.text or "").strip()[:400]
            raise OPAEvaluationError(f"OPA failed to delete policy '{pid}' (HTTP {resp.status_code}): {detail}")
        return {"deleted": resp.status_code in (200, 204), "policy_id": pid, "status_code": resp.status_code}

    async def query_data(self, data_path: str, opa_input: dict[str, Any]) -> dict[str, Any]:
        """Query an arbitrary OPA data path (`POST /v1/data/{path}`) for runtime verification."""
        clean_path = data_path.strip().strip("/")
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/v1/data/{clean_path}",
                    json={"input": opa_input},
                )
        except httpx.TimeoutException as exc:
            raise OPAEvaluationError("OPA verification query timed out") from exc
        except Exception as exc:
            raise OPAEvaluationError(f"OPA unavailable during verification query: {type(exc).__name__}") from exc

        if resp.status_code != 200:
            raise OPAEvaluationError(f"OPA query '{clean_path}' returned HTTP {resp.status_code}")
        try:
            body = resp.json()
        except Exception as exc:
            raise OPAEvaluationError("OPA returned non-JSON verification payload") from exc
        return body if isinstance(body, dict) else {}
