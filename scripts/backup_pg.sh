#!/usr/bin/env bash
set -euo pipefail

: "${PGHOST:=localhost}"
: "${PGPORT:=5432}"
: "${PGUSER:=medicall}"
: "${PGDATABASE:=medicall_queue}"

BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/medicall_${STAMP}.dump"

pg_dump --format=custom --no-owner --no-privileges \
  -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" \
  -f "$OUT_FILE"

shasum -a 256 "$OUT_FILE" > "${OUT_FILE}.sha256"
echo "Backup created: ${OUT_FILE}"
