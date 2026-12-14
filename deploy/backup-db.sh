#!/usr/bin/env bash
# Scheduled off-server database backup (global_test.md #9).
#
# Usage (Coolify scheduled command / cron, nightly):
#   bash deploy/backup-db.sh
# Postgres (production): DATABASE_URL or PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD.
# SQLite (dev fallback): used automatically when no Postgres env is set.
# Env: BACKUP_DIR (default backups/), BACKUP_RCLONE_REMOTE (e.g.
#      r2:backups/salon-bookkeeping — ships dumps off-server),
#      BACKUP_RETENTION_DAYS (default 14, local copies)
#
# Restore drill (Postgres):
#   createdb -h "$PGHOST" "${PGDATABASE}_test"
#   pg_restore -h "$PGHOST" -d "${PGDATABASE}_test" "$BACKUP_DIR/latest.dump"
#   psql -h "$PGHOST" -d "${PGDATABASE}_test" -c "SELECT count(*) FROM auth_user;"
set -euo pipefail
cd "$(dirname "$0")/.."

BACKUP_DIR="${BACKUP_DIR:-backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"

if [ -n "${DATABASE_URL:-}" ] || [ -n "${PGHOST:-}" ] || [ -n "${DB_HOST:-}" ]; then
  OUT="$BACKUP_DIR/backup-$STAMP.dump"
  pg_dump --format=custom --no-owner --file="$OUT"
  EXT="dump"
else
  OUT="$BACKUP_DIR/backup-$STAMP.sqlite3"
  sqlite3 db.sqlite3 ".backup '$OUT'"
  EXT="sqlite3"
fi

ln -sf "$(basename "$OUT")" "$BACKUP_DIR/latest.$EXT"
echo "backup written: $OUT ($(du -h "$OUT" | cut -f1))"

if [ -n "${BACKUP_RCLONE_REMOTE:-}" ]; then
  rclone copy "$OUT" "$BACKUP_RCLONE_REMOTE" --include "backup-*"
  echo "off-server copy: $BACKUP_RCLONE_REMOTE"
else
  echo "WARNING: BACKUP_RCLONE_REMOTE unset — backup is ON this server only." >&2
fi

find "$BACKUP_DIR" -name 'backup-*' -mtime +"$RETENTION_DAYS" -delete
