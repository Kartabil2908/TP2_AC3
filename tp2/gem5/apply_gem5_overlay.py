#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path


def replace_once(text: str, old: str, new: str, relative_path: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected one patch point in {relative_path}, found {count}."
        )
    return text.replace(old, new, 1)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} /path/to/gem5-v24.1.0.3", file=sys.stderr)
        return 2

    repo_root = Path(__file__).resolve().parent.parent
    gem5_root = Path(sys.argv[1]).resolve()
    if not (gem5_root / ".git").exists():
        raise RuntimeError(f"Not a gem5 Git checkout: {gem5_root}")

    head = subprocess.run(
        ["git", "-C", str(gem5_root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    release_commit = subprocess.run(
        ["git", "-C", str(gem5_root), "rev-parse", "--verify",
         "refs/tags/v24.1.0.3^{commit}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != release_commit:
        raise RuntimeError(
            "Expected a checkout at the gem5 v24.1.0.3 release tag."
        )
    status = subprocess.run(
        ["git", "-C", str(gem5_root), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if status:
        raise RuntimeError(
            "The gem5 checkout has local changes; use a clean checkout."
        )

    replacements = {
        "src/mem/cache/replacement_policies/base.hh": [
            (
                "    virtual void touch(const std::shared_ptr<ReplacementData>&\n"
                "        replacement_data) const = 0;\n",
                "    virtual void touch(const std::shared_ptr<ReplacementData>&\n"
                "        replacement_data) const = 0;\n\n"
                "    virtual void notifyMiss(const PacketPtr) {}\n",
            )
        ],
        "src/mem/cache/tags/base_set_assoc.hh": [
            (
                "            replacementPolicy->touch(blk->replacementData, pkt);\n"
                "        }\n",
                "            replacementPolicy->touch(blk->replacementData, pkt);\n"
                "        } else {\n"
                "            replacementPolicy->notifyMiss(pkt);\n"
                "        }\n",
            )
        ],
        "src/mem/cache/replacement_policies/ReplacementPolicies.py": [
            (
                "class LRURP(BaseReplacementPolicy):\n"
                '    type = "LRURP"\n'
                '    cxx_class = "gem5::replacement_policy::LRU"\n'
                '    cxx_header = "mem/cache/replacement_policies/lru_rp.hh"\n',
                "class LRURP(BaseReplacementPolicy):\n"
                '    type = "LRURP"\n'
                '    cxx_class = "gem5::replacement_policy::LRU"\n'
                '    cxx_header = "mem/cache/replacement_policies/lru_rp.hh"\n'
                "\n\n"
                "class TreasureLRURP(BaseReplacementPolicy):\n"
                '    type = "TreasureLRURP"\n'
                '    cxx_class = "gem5::replacement_policy::TreasureLRU"\n'
                '    cxx_header = "mem/cache/replacement_policies/treasure_lru_rp.hh"\n'
                '    block_size = Param.Unsigned(64, "Cache block size in bytes")\n',
            )
        ],
        "src/mem/cache/replacement_policies/SConscript": [
            (
                "    'LFURP', 'LRURP', 'BIPRP', 'MRURP', 'RandomRP', 'BRRIPRP', 'SHiPRP',\n",
                "    'LFURP', 'LRURP', 'TreasureLRURP', 'BIPRP', 'MRURP', 'RandomRP',\n"
                "    'BRRIPRP', 'SHiPRP',\n",
            ),
            (
                "Source('lru_rp.cc')\n",
                "Source('lru_rp.cc')\n"
                "Source('treasure_lru_rp.cc')\n",
            ),
        ],
        "configs/common/Options.py": [
            (
                '    parser.add_argument("--l2cache", action="store_true")\n',
                '    parser.add_argument("--l2cache", action="store_true")\n'
                "    parser.add_argument(\n"
                '        "--treasure-lru", action="store_true",\n'
                '        help="Use the instrumented Treasure-LRU policy for the shared L2",\n'
                "    )\n",
            )
        ],
        "configs/common/CacheConfig.py": [
            (
                "def config_cache(options, system):\n",
                "def config_cache(options, system):\n"
                "    if options.treasure_lru and not options.l2cache:\n"
                '        raise ValueError("--treasure-lru requires --l2cache")\n',
            ),
            (
                "        system.l2 = l2_cache_class(\n"
                "            clk_domain=system.cpu_clk_domain, **_get_cache_opts(\"l2\", options)\n"
                "        )\n",
                "        system.l2 = l2_cache_class(\n"
                "            clk_domain=system.cpu_clk_domain, **_get_cache_opts(\"l2\", options)\n"
                "        )\n"
                "        if options.treasure_lru:\n"
                "            system.l2.replacement_policy = TreasureLRURP(\n"
                "                block_size=options.cacheline_size\n"
                "            )\n",
            )
        ],
    }

    updated = {}
    for relative_path, edits in replacements.items():
        path = gem5_root / relative_path
        text = path.read_text(encoding="utf-8")
        for old, new in edits:
            text = replace_once(text, old, new, relative_path)
        updated[path] = text

    source_dir = repo_root / "gem5" / "src" / "mem" / "cache" / "replacement_policies"
    target_dir = gem5_root / "src" / "mem" / "cache" / "replacement_policies"
    for name in ("treasure_buffer.hh", "treasure_lru_rp.hh", "treasure_lru_rp.cc"):
        (target_dir / name).write_bytes((source_dir / name).read_bytes())

    for path, text in updated.items():
        path.write_text(text, encoding="utf-8")

    print("Treasure-LRU instrumentation overlay applied to gem5 v24.1.0.3.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
