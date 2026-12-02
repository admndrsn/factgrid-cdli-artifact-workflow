#!/usr/bin/env bash
set -euo pipefail

package_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
runner="$package_dir/factgrid_batch.py"

if [[ $# -eq 0 ]]; then
  exec python3 "$runner" --all-candidates --login --log "$package_dir/checks/full-preflight.jsonl"
elif [[ $# -eq 1 && "$1" == --write ]]; then
  exec python3 "$runner" --all-candidates --apply --interval "${AGREED_SECONDS:-6}" \
    --log "$package_dir/checks/full-apply.jsonl"
else
  printf 'Usage: bash "%s" [--write]\n' "$0" >&2
  exit 2
fi
