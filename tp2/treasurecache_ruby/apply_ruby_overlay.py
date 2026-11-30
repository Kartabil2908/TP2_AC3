#!/usr/bin/env python3
"""Apply the TreasureCache Ruby overlay onto a clean gem5 v24.1.0.3 tree."""
import argparse
import shutil
from pathlib import Path

OVERLAY_ROOT = Path(__file__).resolve().parent
FILES = [
    "src/mem/slicc/symbols/StateMachine.py",
    "src/mem/ruby/protocol/RubySlicc_Types.sm",
    "src/mem/ruby/SConscript",
    "src/mem/ruby/structures/SConscript",
    "src/mem/ruby/structures/RubyTreasureBuffer.py",
    "src/mem/ruby/structures/TreasureBuffer.hh",
    "src/mem/ruby/structures/TreasureBuffer.cc",
    "src/mem/ruby/protocol/MESI_Two_Level-msg.sm",
    "src/mem/ruby/protocol/MESI_Two_Level-dir.sm",
    "src/mem/ruby/protocol/MESI_Two_Level-L1cache.sm",
    "src/mem/ruby/protocol/MESI_Two_Level-L2cache.sm",
    "configs/ruby/MESI_Two_Level.py",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("gem5_root", type=Path)
    args = parser.parse_args()
    gem5_root = args.gem5_root.resolve()
    for rel in FILES:
        src = OVERLAY_ROOT / rel
        dst = gem5_root / rel
        if not src.exists():
            raise FileNotFoundError(f"Missing overlay file: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"Installed {rel}")


if __name__ == "__main__":
    main()
