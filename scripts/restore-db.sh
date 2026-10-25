#!/usr/bin/env bash
set -euo pipefail
if [ $# -lt 1 ]; then
  echo "usage: scripts/restore-db.sh <dump-file> [target-db]" >&2
  exit 2
fi
dump="$1"
target="${2:-infosys_restore_check}"
if [ ! -f "$dump" ]; then
  echo "dump not found: $dump" >&2
  exit 2
fi
docker exec infosys-db dropdb --if-exists -U infosys "$target"
docker exec infosys-db createdb -U infosys "$target"
docker exec -i infosys-db pg_restore -U infosys -d "$target" --no-owner < "$dump"
echo "restored $dump into $target"
