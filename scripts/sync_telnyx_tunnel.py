"""Automatically sync Dograh's active Cloudflare Quick Tunnel URL to Telnyx Call Control App.

100% free, zero domain, zero card required. Reads TELNYX_API_KEY and TELNYX_CONNECTION_ID
from D:\\CIPHER - Agentic AI\\.env and never prints secrets.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ENV_PATH = Path(r"D:\CIPHER - Agentic AI\.env")
QUICKTUNNEL_API = "http://127.0.0.1:2000/quicktunnel"
WEBHOOK_PATH = "/api/v1/telephony/inbound/run"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip().strip('"')
    return env


def get_active_tunnel_url() -> str:
    with urllib.request.urlopen(QUICKTUNNEL_API, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
        host = (data.get("hostname") or "").strip()
        if not host:
            raise RuntimeError("cloudflared quicktunnel did not return a hostname.")
        return f"https://{host}"


def sync_telnyx() -> None:
    env = load_env()
    api_key = env.get("TELNYX_API_KEY", "").strip()
    connection_id = env.get("TELNYX_CONNECTION_ID", "").strip()
    if not api_key or not connection_id:
        raise RuntimeError("TELNYX_API_KEY or TELNYX_CONNECTION_ID missing from .env.")

    base_url = get_active_tunnel_url()
    target_webhook = f"{base_url}{WEBHOOK_PATH}"

    # Verify the tunnel actually routes to Dograh API before updating Telnyx
    with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=10) as hr:
        if hr.status != 200:
            raise RuntimeError(f"Tunnel health check failed with HTTP {hr.status}")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    app_url = f"https://api.telnyx.com/v2/call_control_applications/{connection_id}"

    # Read current webhook URL
    with urllib.request.urlopen(urllib.request.Request(app_url, headers=headers), timeout=15) as gr:
        current = json.loads(gr.read().decode("utf-8")).get("data", {})
        current_webhook = current.get("webhook_event_url")

    if current_webhook == target_webhook:
        print(f"ALREADY_SYNCED connection_id={connection_id} webhook={target_webhook}")
        return

    payload = json.dumps({"webhook_event_url": target_webhook}).encode("utf-8")
    req = urllib.request.Request(app_url, data=payload, headers=headers, method="PATCH")
    try:
        with urllib.request.urlopen(req, timeout=15) as pr:
            updated = json.loads(pr.read().decode("utf-8")).get("data", {})
            print(f"SYNCED connection_id={connection_id} old={current_webhook} new={updated.get('webhook_event_url')}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telnyx PATCH failed HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}") from e


if __name__ == "__main__":
    try:
        sync_telnyx()
    except Exception as exc:
        print(f"SYNC_ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
