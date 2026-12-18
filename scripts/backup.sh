#!/usr/bin/env bash
# Back up the Compose stack: one logical dump of PostgreSQL and one archive of the
# uploaded media volume. Run it from the repository root, on the host that runs the
# stack. Usage: scripts/backup.sh [output-directory]
set -euo pipefail

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="${1:-./backups}"
mkdir -p "$OUT"

docker compose exec -T db pg_dump \
  -U "${POSTGRES_USER:-bsocial}" \
  -d "${POSTGRES_DB:-bsocial}" \
  --no-owner --clean --if-exists > "$OUT/bsocial-$STAMP.sql"

docker compose exec -T api tar -czf - -C /app/var media > "$OUT/bsocial-media-$STAMP.tar.gz"

echo "database: $OUT/bsocial-$STAMP.sql"
echo "media:    $OUT/bsocial-media-$STAMP.tar.gz"
echo "Restore with: scripts/restore.sh $OUT/bsocial-$STAMP.sql $OUT/bsocial-media-$STAMP.tar.gz"
