"""Generate an Argon2id password hash (and optional session secret) for CIPHER Developer Observatory.

Usage (interactive, hidden input):
    python scripts/generate_developer_password_hash.py

Usage (piped via stdin, never echoed or saved):
    echo "YourStrongPassword" | python scripts/generate_developer_password_hash.py --stdin

Generate a strong session-signing secret alongside the hash:
    python scripts/generate_developer_password_hash.py --generate-session-secret
"""

from __future__ import annotations

import argparse
import getpass
import secrets
import sys

from argon2 import PasswordHasher, Type


def generate_argon2id_hash(plaintext_password: str) -> str:
    """Hash a plaintext password using Argon2id with safe interactive parameters."""
    if not plaintext_password or len(plaintext_password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=2,
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )
    return hasher.hash(plaintext_password)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate CIPHER Developer Observatory Argon2id hash (prints to stdout only)."
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read password from stdin instead of prompting interactively.",
    )
    parser.add_argument(
        "--generate-session-secret",
        action="store_true",
        help="Also generate a random 32-byte URL-safe CIPHER_DEVELOPER_SESSION_SECRET.",
    )
    parser.add_argument(
        "--secret-only",
        action="store_true",
        help="Print only the generated hash line(s) suitable for piping.",
    )
    args = parser.parse_args()

    if args.stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Enter Developer Observatory password (hidden): ")
        confirm = getpass.getpass("Confirm Developer Observatory password (hidden): ")
        if password != confirm:
            print("Error: passwords do not match.", file=sys.stderr)
            return 1

    try:
        pw_hash = generate_argon2id_hash(password)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.secret_only:
        print(f"CIPHER_DEVELOPER_PASSWORD_HASH={pw_hash}")
        if args.generate_session_secret:
            print(f"CIPHER_DEVELOPER_SESSION_SECRET={secrets.token_urlsafe(32)}")
        return 0

    print("\nAdd these values to your local .env (NEVER commit them to Git):\n")
    print("CIPHER_DEVELOPER_USERNAME=<your-developer-username>")
    print(f"CIPHER_DEVELOPER_PASSWORD_HASH='{pw_hash}'")
    if args.generate_session_secret:
        print(f"CIPHER_DEVELOPER_SESSION_SECRET={secrets.token_urlsafe(32)}")
    print("CIPHER_DEVELOPER_SESSION_TTL_SECONDS=3600\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
