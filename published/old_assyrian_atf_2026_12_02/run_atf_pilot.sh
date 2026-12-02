#!/usr/bin/env bash
set -euo pipefail

package_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
runner="$package_dir/factgrid_batch.py"
log="$package_dir/checks/pilot-Q1359018-ids.jsonl"

case "${1:-}" in
  '')
    [[ $# -eq 0 ]] || exit 2
    exec python3 "$runner" --login --log "$log" Q1359018 Q499899
    ;;
  --write)
    [[ $# -eq 1 ]] || exit 2
    exec python3 "$runner" --apply --interval "${AGREED_SECONDS:-6}" --log "$log" Q1359018
    ;;
  -h|--help)
    printf 'Usage: bash "%s" [--write]\n' "$0"
    printf 'Default: authenticated preflight. --write applies Q1359018 with a 6-second delay by default.\n'
    ;;
  *)
    printf 'Usage: bash "%s" [--write]\n' "$0" >&2
    exit 2
    ;;
esac
