#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup.dump> [target_database]" >&2
  exit 1
fi

DUMP_FILE="$1"
TARGET_DB="${2:-${PGDATABASE:-medicall_queue}}"
: "${PGHOST:=localhost}"
: "${PGPORT:=5432}"
: "${PGUSER:=medicall}"

if [ -f "${DUMP_FILE}.sha256" ]; then
  shasum -a 256 -c "${DUMP_FILE}.sha256"
fi

pg_restore --clean --if-exists --no-owner --no-privileges \
  -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$TARGET_DB" \
  "$DUMP_FILE"

echo "Restore completed into database: ${TARGET_DB}"
