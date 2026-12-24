"""Auditable governance CLI for approving CIPHER subcategory policies in `public.cipher_policy_master`.

Does NOT run automatically or perform silent bulk approvals. Requires explicit `--approved-by`
and an explicit target (`--policy-id`, `--domain --confirm-domain`, or `--dry-run`).

Examples:
    # Preview a single policy
    python scripts/approve_subcategory_policy.py --policy-id POL-SUB-CYBERCRIME-PHISHING --approved-by "Your Name" --dry-run

    # Approve one reviewed policy
    python scripts/approve_subcategory_policy.py --policy-id POL-SUB-CYBERCRIME-PHISHING --approved-by "Your Name"

    # Approve all pending policies in one domain after governance review
    python scripts/approve_subcategory_policy.py --domain CYBERCRIME --confirm-domain --approved-by "Your Name"
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import asyncpg

VALID_DOMAINS = ("CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY")


def _load_db_url(env_path: Path) -> str:
    env: dict[str, str] = {}
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    db_url = env.get("MASTER_DATABASE_URL_DIRECT") or env.get("MASTER_DATABASE_URL") or env.get("DATABASE_URL") or ""
    for prefix in ("postgresql+asyncpg://", "postgres+asyncpg://"):
        if db_url.startswith(prefix):
            db_url = "postgresql://" + db_url[len(prefix):]
    if not db_url:
        raise RuntimeError("No MASTER_DATABASE_URL_DIRECT / MASTER_DATABASE_URL / DATABASE_URL found in .env.")
    return db_url


async def _run(args: argparse.Namespace) -> int:
    db_url = _load_db_url(Path(args.env_file))
    conn = await asyncpg.connect(db_url)
    try:
        if args.policy_id:
            rows = await conn.fetch(
                """
                SELECT policy_id, category_code, subcategory_code, approval_status
                FROM public.cipher_policy_master
                WHERE policy_id = $1
                """,
                args.policy_id,
            )
        elif args.domain:
            if not args.confirm_domain and not args.dry_run:
                print("ERROR: --confirm-domain is required when approving an entire domain.", file=sys.stderr)
                return 1
            rows = await conn.fetch(
                """
                SELECT policy_id, category_code, subcategory_code, approval_status
                FROM public.cipher_policy_master
                WHERE UPPER(category_code) = $1 AND approval_status = 'PENDING_APPROVAL'
                ORDER BY subcategory_code
                """,
                args.domain.upper(),
            )
        else:
            print("ERROR: Specify either --policy-id or --domain.", file=sys.stderr)
            return 1

        if not rows:
            print("No matching pending policy records found.")
            return 0

        print(f"Matched {len(rows)} policy record(s):")
        for r in rows:
            print(f"  - {r['policy_id']} ({r['category_code']} / {r['subcategory_code']}) [{r['approval_status']}]")

        if args.dry_run:
            print("DRY RUN: No database changes made.")
            return 0

        ids = [r["policy_id"] for r in rows]
        await conn.execute(
            """
            UPDATE public.cipher_policy_master
            SET approval_status = 'APPROVED',
                approved_by = $1
            WHERE policy_id = ANY($2::text[])
              AND approval_status = 'PENDING_APPROVAL'
            """,
            args.approved_by.strip(),
            ids,
        )
        print(f"Approved {len(ids)} policy record(s) with approved_by='{args.approved_by.strip()}'.")
        return 0
    finally:
        await conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditable approval CLI for CIPHER subcategory policies.")
    parser.add_argument("--policy-id", default=None, help="Exact policy_id to approve.")
    parser.add_argument("--domain", default=None, choices=VALID_DOMAINS, help="Domain to approve pending policies for.")
    parser.add_argument("--confirm-domain", action="store_true", help="Confirm domain-level approval.")
    parser.add_argument("--approved-by", required=True, help="Name/ID of the authorized approver.")
    parser.add_argument("--dry-run", action="store_true", help="Preview matching policies without modifying DB.")
    parser.add_argument(
        "--env-file",
        default=str(Path(__file__).resolve().parents[1] / ".env"),
        help="Path to backend .env file.",
    )
    args = parser.parse_args()
    if len(args.approved_by.strip()) < 2:
        print("ERROR: --approved-by must be a valid approver name or identifier.", file=sys.stderr)
        return 1
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
