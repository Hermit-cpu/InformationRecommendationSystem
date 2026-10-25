#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p backups
stamp="$(date +%Y%m%d-%H%M%S)"
out="backups/infosys-${stamp}.dump"
docker exec infosys-db pg_dump -U infosys -d infosys -Fc > "$out"
echo "backup written: $out"
