#!/bin/bash
set -e

PORT="${PORT:-8000}"

echo "Running database migrations..."
alembic upgrade head

# Optional: create the first real admin on boot (no demo seed, no backdoor).
# Set BOOTSTRAP_ADMIN_USERNAME + BOOTSTRAP_ADMIN_PASSWORD (+ optional FULL_NAME/EMAIL)
# in the platform env vars once; it is idempotent and skips if the user exists.
if [ -n "${BOOTSTRAP_ADMIN_USERNAME:-}" ] && [ -n "${BOOTSTRAP_ADMIN_PASSWORD:-}" ]; then
  echo "Bootstrapping admin user (idempotent)..."
  python /app/bootstrap_admin.py || echo "WARNING: bootstrap admin failed; continuing startup"
fi

echo "Starting application on port ${PORT}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT}"
