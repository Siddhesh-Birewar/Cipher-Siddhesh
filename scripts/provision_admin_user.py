"""Provision or update a CIPHER Administrator account in Supabase Auth.

Sets server-controlled `app_metadata` claims required by `app/admin_dashboard/authz.py`:
- cipher_role
- cipher_domains
- cipher_sensitive_clearance
- display_name (optional)

Never prints credentials, API keys, or passwords.

Example:
    python scripts/provision_admin_user.py --email admin@example.com --role district_admin --all-domains --sensitive-clearance
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ALL_DOMAINS = ["CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"]
VALID_ROLES = [
    "admin",
    "district_admin",
    "cybercrime_admin",
    "online_fraud_admin",
    "women_safety_admin",
    "child_safety_admin",
    "supervisor",
    "intake_officer",
    "restricted_specialist",
    "auditor",
]


def _load_env(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _supabase_request(
    base_url: str,
    service_key: str,
    method: str,
    path: str,
    body: dict | None = None,
) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        f"{base_url}{path}",
        data=data,
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Supabase Admin API {method} {path} failed ({exc.code}): {detail}") from exc


def _find_user_by_email(base_url: str, service_key: str, email: str) -> dict | None:
    target = email.strip().lower()
    page = 1
    while True:
        res = _supabase_request(base_url, service_key, "GET", f"/auth/v1/admin/users?page={page}&per_page=100")
        users = res.get("users", [])
        if not users:
            return None
        for u in users:
            if str(u.get("email") or "").strip().lower() == target:
                return u
        if len(users) < 100:
            return None
        page += 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or update a CIPHER Supabase Admin user.")
    parser.add_argument("--email", required=True, help="Administrator email address.")
    parser.add_argument("--role", default="district_admin", choices=VALID_ROLES, help="CIPHER admin role.")
    parser.add_argument("--domains", nargs="*", default=None, help="Explicit allowed domains.")
    parser.add_argument("--all-domains", action="store_true", help="Grant all 4 CIPHER domains.")
    parser.add_argument(
        "--sensitive-clearance",
        action="store_true",
        help="Grant sensitive/restricted-domain clearance (required for WOMEN_SAFETY / CHILD_SAFETY).",
    )
    parser.add_argument("--display-name", default=None, help="Display name for the operator.")
    parser.add_argument("--update-existing", action="store_true", help="Update app_metadata if email exists.")
    parser.add_argument("--password-stdin", action="store_true", help="Read password from stdin instead of prompt.")
    parser.add_argument(
        "--env-file",
        default=str(Path(__file__).resolve().parents[1] / ".env"),
        help="Path to backend .env file.",
    )
    args = parser.parse_args()

    env = _load_env(Path(args.env_file))
    base_url = (os.environ.get("SUPABASE_URL") or env.get("SUPABASE_URL") or "").rstrip("/")
    service_key = (
        os.environ.get("SUPABASE_SECRET_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or env.get("SUPABASE_SECRET_KEY")
        or env.get("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    )
    if not base_url or not service_key:
        print("ERROR: SUPABASE_URL and SUPABASE_SECRET_KEY must be set in .env or environment.", file=sys.stderr)
        return 1

    email = args.email.strip().lower()
    if args.all_domains or (args.domains is None and args.role in {"admin", "district_admin"}):
        domains = list(ALL_DOMAINS)
    elif args.domains:
        invalid = [d.upper() for d in args.domains if d.upper() not in ALL_DOMAINS]
        if invalid:
            print(f"ERROR: Invalid domain(s): {invalid}. Allowed: {ALL_DOMAINS}", file=sys.stderr)
            return 1
        domains = [d for d in ALL_DOMAINS if d in {x.upper() for x in args.domains}]
    else:
        role_map = {
            "cybercrime_admin": ["CYBERCRIME"],
            "online_fraud_admin": ["ONLINE_FRAUD"],
            "women_safety_admin": ["WOMEN_SAFETY"],
            "child_safety_admin": ["CHILD_SAFETY"],
        }
        domains = role_map.get(args.role, ["CYBERCRIME", "ONLINE_FRAUD"])

    app_metadata: dict = {
        "cipher_role": args.role,
        "cipher_domains": domains,
        "cipher_sensitive_clearance": bool(args.sensitive_clearance),
    }
    if args.display_name:
        app_metadata["display_name"] = args.display_name.strip()

    existing = _find_user_by_email(base_url, service_key, email)
    if existing:
        if not args.update_existing:
            print(
                f"ERROR: User '{email}' already exists (id={existing['id']}). "
                "Re-run with --update-existing to update app_metadata.",
                file=sys.stderr,
            )
            return 1
        merged_meta = dict(existing.get("app_metadata") or {})
        merged_meta.update(app_metadata)
        updated = _supabase_request(
            base_url,
            service_key,
            "PUT",
            f"/auth/v1/admin/users/{existing['id']}",
            {"app_metadata": merged_meta, "email_confirm": True},
        )
        print("UPDATED_ADMIN_USER")
        print(
            json.dumps(
                {
                    "id": updated.get("id"),
                    "email": updated.get("email"),
                    "email_confirmed": bool(updated.get("email_confirmed_at") or updated.get("confirmed_at")),
                    "app_metadata": updated.get("app_metadata"),
                },
                indent=2,
            )
        )
        return 0

    if args.password_stdin:
        password = sys.stdin.read().strip()
    else:
        password = getpass.getpass(f"Enter password for new admin user {email}: ")
    if len(password) < 8:
        print("ERROR: Password must be at least 8 characters.", file=sys.stderr)
        return 1

    user_metadata = {"full_name": args.display_name.strip()} if args.display_name else {}
    created = _supabase_request(
        base_url,
        service_key,
        "POST",
        "/auth/v1/admin/users",
        {
            "email": email,
            "password": password,
            "email_confirm": True,
            "app_metadata": app_metadata,
            "user_metadata": user_metadata,
        },
    )
    print("CREATED_ADMIN_USER")
    print(
        json.dumps(
            {
                "id": created.get("id"),
                "email": created.get("email"),
                "email_confirmed": bool(created.get("email_confirmed_at") or created.get("confirmed_at")),
                "app_metadata": created.get("app_metadata"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
