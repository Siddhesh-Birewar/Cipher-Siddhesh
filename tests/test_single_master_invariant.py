"""Regression tests enforcing CIPHER's single autonomous MASTER agent invariant."""

from __future__ import annotations

from app.developer_observatory.router import _MASTER_AGENT_META, _REGISTERED_CIPHER_TOOLS


def test_exactly_one_autonomous_master_agent() -> None:
    assert _MASTER_AGENT_META["id"] == "master"
    assert _MASTER_AGENT_META["node_type"] == "agent"
    assert _MASTER_AGENT_META["name"] == "MASTER"


def test_no_tool_is_labeled_as_an_autonomous_agent() -> None:
    assert len(_REGISTERED_CIPHER_TOOLS) == 11
    seen_ids: set[str] = set()
    for tool in _REGISTERED_CIPHER_TOOLS:
        assert tool["id"] not in seen_ids
        seen_ids.add(tool["id"])
        assert tool["id"] != "master"
        assert "agent" not in tool["id"].lower()
        assert "agent" not in tool["name"].lower()
        assert "agent" not in tool["role"].lower()
