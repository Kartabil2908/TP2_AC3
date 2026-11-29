#!/usr/bin/env bash
set -euo pipefail

GEM5_TAG="${GEM5_TAG:-v24.1.0.3}"
GEM5_DIR="${GEM5_DIR:-$HOME/gem5-v24.1.0.3}"
JOBS="${JOBS:-$(nproc)}"

sudo apt-get update
sudo apt-get install -y \
  build-essential git m4 scons zlib1g zlib1g-dev libprotobuf-dev \
  protobuf-compiler libprotoc-dev libgoogle-perftools-dev python3-dev \
  python3-pip python3-venv pkg-config

python3 -m pip install --break-system-packages pydantic 2>/dev/null || \
  python3 -m pip install pydantic

if [[ ! -d "$GEM5_DIR/.git" ]]; then
  git clone --branch "$GEM5_TAG" --depth 1 https://github.com/gem5/gem5.git "$GEM5_DIR"
fi

git -C "$GEM5_DIR" fetch --depth 1 origin tag "$GEM5_TAG"
git -C "$GEM5_DIR" switch --detach "$GEM5_TAG"
test -z "$(git -C "$GEM5_DIR" status --porcelain)" ||
  { echo "gem5 checkout is dirty; refusing to apply overlay" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/apply_gem5_overlay.py" "$GEM5_DIR"

cd "$GEM5_DIR"
scons build/X86/gem5.opt -j"$JOBS"

echo "gem5 binary: $GEM5_DIR/build/X86/gem5.opt"
