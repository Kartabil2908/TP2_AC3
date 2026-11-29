#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $# -ne 1 ]]; then
    echo "Usage: $0 /path/to/gem5-v24.1.0.3" >&2
    exit 2
fi

python3 "$repo_root/gem5/apply_gem5_overlay.py" "$1"
