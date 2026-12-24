"""Provider-aware LLM capability discovery for MASTER orchestration.

Allows MASTER to inspect thinking, tool-calling, and parallel tool-call support
through the active provider adapter rather than hard-coding model assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class ModelCapabilities:
    """Discovered or configured capabilities of the active LLM powering MASTER."""

    provider_name: str
    model_name: str
    supports_thinking: bool = False
    thinking_levels: tuple[str, ...] = ()
    supports_tools: bool = False
    supports_parallel_tool_calls: bool = False
    context_window: int = 4096
    discovery_source: str = "fallback"

    def to_metadata(self) -> dict[str, Any]:
        """Return safe non-secret capability metadata for observability."""
        return {
            "provider_name": self.provider_name,
            "model_name": self.model_name,
            "supports_thinking": self.supports_thinking,
            "thinking_levels": list(self.thinking_levels),
            "supports_tools": self.supports_tools,
            "supports_parallel_tool_calls": self.supports_parallel_tool_calls,
            "context_window": self.context_window,
            "discovery_source": self.discovery_source,
        }


async def discover_ollama_capabilities(
    *,
    base_url: str = "http://127.0.0.1:11434",
    model_name: str = "qwen3:8b",
    default_context_window: int = 4096,
    timeout_seconds: float = 5.0,
    http_client: httpx.AsyncClient | None = None,
) -> ModelCapabilities:
    """Inspect Ollama `/api/show` to verify actual thinking and tool-calling support.

    Never falsely reports thinking or tools as supported when the API is unreachable
    or omits those capabilities.
    """
    url = f"{base_url.rstrip('/')}/api/show"
    try:
        if http_client is not None:
            resp = await http_client.post(url, json={"model": model_name}, timeout=timeout_seconds)
        else:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.post(url, json={"model": model_name})
        if resp.status_code != 200:
            return ModelCapabilities(
                provider_name="ollama",
                model_name=model_name,
                context_window=default_context_window,
                discovery_source=f"ollama:/api/show:http_{resp.status_code}",
            )
        body = resp.json()
    except Exception as exc:
        return ModelCapabilities(
            provider_name="ollama",
            model_name=model_name,
            context_window=default_context_window,
            discovery_source=f"ollama:/api/show:error:{type(exc).__name__}",
        )

    raw_caps = body.get("capabilities") or []
    caps = {str(c).strip().lower() for c in raw_caps if isinstance(c, str)}

    supports_thinking = "thinking" in caps
    supports_tools = "tools" in caps
    # Ollama Qwen3 supports multiple tool calls in a single assistant turn when tools are enabled.
    supports_parallel = supports_tools and (
        "qwen3" in model_name.lower()
        or "qwen3" in str((body.get("details") or {}).get("family") or "").lower()
    )

    ctx_window = default_context_window
    model_info = body.get("model_info")
    if isinstance(model_info, dict):
        for k, v in model_info.items():
            if k.endswith(".context_length") and isinstance(v, int) and v > 0:
                ctx_window = min(v, max(default_context_window, 4096))
                break

    return ModelCapabilities(
        provider_name="ollama",
        model_name=model_name,
        supports_thinking=supports_thinking,
        thinking_levels=("boolean",) if supports_thinking else (),
        supports_tools=supports_tools,
        supports_parallel_tool_calls=supports_parallel,
        context_window=ctx_window,
        discovery_source="ollama:/api/show",
    )
