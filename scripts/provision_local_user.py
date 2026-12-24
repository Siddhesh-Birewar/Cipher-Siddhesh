"""Restricted development-only CLI for provisioning local admin/developer/officer users.

Refuses to run unless APP_ENV is 'development' or 'test' AND DATABASE_URL targets localhost.
Reads password from CIPHER_LOCAL_USER_PASSWORD env var or interactive getpass prompt.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


async def _run(args: argparse.Namespace) -> None:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.config import get_settings
    from app.local_auth.service import ALLOWED_ROLES, create_user

    settings = get_settings()
    if settings.app_env.strip().lower() not in {"development", "test"}:
        raise SystemExit("REFUSED: provision_local_user.py is allowed only in development/test.")
    host = (urlparse(settings.database_url).hostname or "").lower()
    if host not in {"127.0.0.1", "localhost"}:
        raise SystemExit(f"REFUSED: database host '{host}' is not localhost.")
    if args.role not in ALLOWED_ROLES:
        raise SystemExit(f"REFUSED: role must be one of {sorted(ALLOWED_ROLES)}.")

    password = os.environ.get("CIPHER_LOCAL_USER_PASSWORD") or ""
    if not password:
        password = getpass.getpass(f"Password for {args.email} ({args.role}): ")
    if len(password) < 8:
        raise SystemExit("REFUSED: password must be at least 8 characters.")

    engine = create_async_engine(settings.database_url, future=True)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    domains = [d.strip().upper() for d in (args.domains or "").split(",") if d.strip()]
    async with sf() as session:
        user = await create_user(
            session,
            email=args.email,
            full_name=args.name,
            password=password,
            role=args.role,
            allowed_domains=domains,
            department_code=args.department or None,
            jurisdiction_scope=args.jurisdiction or None,
            sensitive_clearance=bool(args.sensitive_clearance),
        )
        await session.commit()
    await engine.dispose()
    print(f"PROVISIONED user_id={user['user_id']} email={user['email']} role={user['role']}")


def main() -> None:
    p = argparse.ArgumentParser(description="Provision a local development CIPHER account.")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--role", required=True, choices=["citizen", "officer", "district_admin", "domain_admin", "cross_department_admin", "app_admin", "developer"])
    p.add_argument("--domains", default="")
    p.add_argument("--department", default="")
    p.add_argument("--jurisdiction", default="KA_BLR")
    p.add_argument("--sensitive-clearance", action="store_true")
    asyncio.run(_run(p.parse_args()))


if __name__ == "__main__":
    main()
