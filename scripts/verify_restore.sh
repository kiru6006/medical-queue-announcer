#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup.dump>" >&2
  exit 1
fi

DUMP_FILE="$1"
VERIFY_DB="medicall_restore_verify_$(date -u +%s)"
: "${PGHOST:=localhost}"
: "${PGPORT:=5432}"
: "${PGUSER:=medicall}"

createdb -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" "$VERIFY_DB"
trap 'dropdb --if-exists -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" "$VERIFY_DB"' EXIT

"$(dirname "$0")/restore_pg.sh" "$DUMP_FILE" "$VERIFY_DB"

psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$VERIFY_DB" -v ON_ERROR_STOP=1 -c "
  SELECT 'hospitals' AS tbl, count(*) FROM hospitals
  UNION ALL SELECT 'patients', count(*) FROM patients
  UNION ALL SELECT 'queue_entries', count(*) FROM queue_entries
  UNION ALL SELECT 'audit_events', count(*) FROM audit_events;
"

echo "Restore verification PASSED for ${DUMP_FILE}"
