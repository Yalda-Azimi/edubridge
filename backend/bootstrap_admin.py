"""Create the first real admin user (no demo seed, no backdoor).

Ways to run
-----------
Inside the Liara/Docker container console (recommended for deploy):
  python /app/bootstrap_admin.py

Locally (uses backend/.env / DATABASE_URL):
  cd backend && ./.venv/bin/python ../deploy/bootstrap_admin.py

Non-interactive (useful for CI/one-off console; do NOT commit secrets):
  BOOTSTRAP_ADMIN_USERNAME=yalda \\
  BOOTSTRAP_ADMIN_FULL_NAME="Yalda Azimi" \\
  BOOTSTRAP_ADMIN_PASSWORD="..." \\
  BOOTSTRAP_ADMIN_EMAIL="you@example.com" \\
  python /app/bootstrap_admin.py

Optional args: --username --full-name --email --password-env NAME
The password is read from BOOTSTRAP_ADMIN_PASSWORD or prompted securely.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import uuid

# Allow running from repo root, deploy/, or container /app
_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(_HERE, "..", "backend"), "/app", os.getcwd(), os.path.join(os.getcwd(), "backend")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.database import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models import Institute, Role, User
from app.services import notification_service


def _env(name: str) -> str:
    return (os.getenv(name) or "").strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the first real admin user.")
    parser.add_argument("--username", default=_env("BOOTSTRAP_ADMIN_USERNAME"))
    parser.add_argument("--full-name", default=_env("BOOTSTRAP_ADMIN_FULL_NAME"))
    parser.add_argument("--email", default=_env("BOOTSTRAP_ADMIN_EMAIL"))
    parser.add_argument("--password-env", default="BOOTSTRAP_ADMIN_PASSWORD",
                        help="Env var name holding the password (default: BOOTSTRAP_ADMIN_PASSWORD)")
    args = parser.parse_args(argv)

    username = (args.username or "").strip().lower()
    full_name = (args.full_name or "").strip()
    email = (args.email or "").strip().lower() or None
    password = _env(args.password_env)

    interactive = sys.stdin.isatty()
    if not username and interactive:
        username = input("Admin username (3-40): ").strip().lower()
    if not full_name and interactive:
        full_name = input("Full name: ").strip()
    if not password and interactive:
        password = getpass.getpass("Password (8+ chars, letters+numbers): ")
    if email is None and interactive and not args.email and not _env("BOOTSTRAP_ADMIN_EMAIL"):
        raw = input("Email (optional, blank to skip): ").strip().lower()
        email = raw or None

    if len(username) < 3 or len(username) > 40:
        print("username must be 3-40 characters", file=sys.stderr)
        return 2
    if not full_name:
        full_name = username
    pw_error = validate_password_strength(password)
    if pw_error:
        print(pw_error, file=sys.stderr)
        return 2

    db = SessionLocal()
    try:
        inst = db.query(Institute).first()
        if inst is None:
            inst = Institute(
                name="Institute",
                slug=f"inst-{uuid.uuid4().hex[:6]}",
                timezone="Asia/Tehran",
            )
            db.add(inst)
            db.flush()

        existing = db.query(User).filter(User.username == username).first()
        if existing:
            if existing.role == Role.ADMIN:
                print(f"admin '{username}' already exists (id={existing.id})")
                return 0
            print(f"username '{username}' already exists with role {existing.role}", file=sys.stderr)
            return 1

        user = User(
            institute_id=inst.id,
            username=username,
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role=Role.ADMIN,
            is_active=True,
            locale="fa",
        )
        db.add(user)
        db.flush()
        notification_service.get_or_create_preferences(db, user.id)
        db.commit()
        print(f"Created admin {username} ({user.id})")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
