#!/usr/bin/env bash
# Creates .env with a random database password. Never overwrites an existing one.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && { echo ".env already exists"; exit 0; }
printf 'DB_PASSWORD=%s\n' "$(python -c 'import secrets; print(secrets.token_urlsafe(24))')" > .env
echo "created .env"
