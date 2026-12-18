#!/usr/bin/env bash
# Restore a dump made by scripts/backup.sh into the running Compose stack.
# This overwrites the current database and media volume. Usage:
#   scripts/restore.sh backups/bsocial-20260101T000000Z.sql [backups/bsocial-media-....tar.gz]
set -euo pipefail

DUMP="${1:?path to the .sql dump is required}"
MEDIA="${2:-}"

echo "This replaces the database in the running stack. Ctrl-C within 5 seconds to stop."
sleep 5

docker compose exec -T db psql \
  -U "${POSTGRES_USER:-bsocial}" \
  -d "${POSTGRES_DB:-bsocial}" -v ON_ERROR_STOP=1 < "$DUMP"

if [ -n "$MEDIA" ]; then
  docker compose exec -T api tar -xzf - -C /app/var < "$MEDIA"
fi

docker compose restart api
echo "restored. Check http://localhost:${WEB_PORT:-8080}/api/v1/health/ready"
