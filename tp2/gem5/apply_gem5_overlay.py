#!/usr/bin/env python3
import argparse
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
    parser = argparse.ArgumentParser(description="Apply or verify the version-pinned TP2 overlay.")
    parser.add_argument("gem5_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    gem5_root = args.gem5_root.resolve()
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
    replacements = {
        "src/sim/futex_map.cc": [
            ("#include <sim/futex_map.hh>\n", "#include <sim/futex_map.hh>\n#include \"sim/system.hh\"\n"),
            ("FutexKey::FutexKey(uint64_t addr_in, uint64_t tgid_in)\n",
             "// CPU switching replaces a ThreadContext while its context ID stays\n"
             "// stable. Futex waiters must wake the current CPU, not the old one.\n"
             "static ThreadContext *\nactiveFutexContext(ThreadContext *tc)\n{\n"
             "    return tc->getSystemPtr()->threads[tc->contextId()];\n}\n\n"
             "FutexKey::FutexKey(uint64_t addr_in, uint64_t tgid_in)\n"),
            ("        auto& tc = waiterList.front().tc;\n        tc->activate();\n",
             "        auto *tc = waiterList.front().tc;\n        activeFutexContext(tc)->activate();\n"),
            ("            waiter.tc->activate();\n", "            activeFutexContext(waiter.tc)->activate();\n"),
            ("        waiterList1.front().tc->activate();\n        waiterList1.pop_front();\n",
             "        auto *tc = waiterList1.front().tc;\n"
             "        activeFutexContext(tc)->activate();\n"
             "        waitingTcs.erase(tc);\n        waiterList1.pop_front();\n"),
            ("    return waitingTcs.find(tc) != waitingTcs.end();\n",
             "    if (waitingTcs.find(tc) != waitingTcs.end())\n        return true;\n"
             "    for (auto *waiter : waitingTcs) {\n"
             "        if (activeFutexContext(waiter) == tc)\n            return true;\n"
             "    }\n    return false;\n"),
        ],
        "src/cpu/thread_context.cc": [
            (
                "takeOverFrom(ThreadContext &ntc, ThreadContext &otc)\n{\n"
                "    assert(ntc.getProcessPtr() == otc.getProcessPtr());\n",
                "takeOverFrom(ThreadContext &ntc, ThreadContext &otc)\n{\n"
                "    // SE clone() can replace a context's original Process. Preserve\n"
                "    // that live process (shared VM, TLS and exit state) when switching.\n"
                "    if (!FullSystem)\n"
                "        ntc.setProcessPtr(otc.getProcessPtr());\n"
                "    assert(ntc.getProcessPtr() == otc.getProcessPtr());\n",
            )
        ],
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
                '    block_size = Param.Unsigned(64, "Cache block size in bytes")\n'
                '    system = Param.System(Parent.any, "System used to identify CPU domains")\n'
                '    domain_prefixes = VectorParam.String([], "CPU SimObject name prefixes")\n',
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
                "                block_size=options.cacheline_size,\n"
                '                domain_prefixes=[f"cpu{i}" for i in range(options.num_cpus)]\n'
                "            )\n",
            )
        ],
    }

    updated = {}
    originals = {}
    legacy = {}
    intermediate = {}
    for relative_path, edits in replacements.items():
        path = gem5_root / relative_path
        text = subprocess.run(["git", "-C", str(gem5_root), "show", "HEAD:" + relative_path],
                              check=True, capture_output=True, text=True).stdout
        originals[path] = text.encode("utf-8")
        for old, new in edits:
            text = replace_once(text, old, new, relative_path)
        updated[path] = text.encode("utf-8")
        old_overlay = text.replace(
            '    system = Param.System(Parent.any, "System used to identify CPU domains")\n'
            '    domain_prefixes = VectorParam.String([], "CPU SimObject name prefixes")\n', "")
        old_overlay = old_overlay.replace(
            "                block_size=options.cacheline_size,\n"
            '                domain_prefixes=[f"cpu{i}" for i in range(options.num_cpus)]\n',
            "                block_size=options.cacheline_size\n")
        legacy[path] = old_overlay.encode("utf-8")
        intermediate[path] = text.replace(
            'domain_prefixes=[f"cpu{i}"', 'domain_prefixes=[f"system.cpu{i}"').encode("utf-8")

    source_dir = repo_root / "gem5" / "src" / "mem" / "cache" / "replacement_policies"
    target_dir = gem5_root / "src" / "mem" / "cache" / "replacement_policies"
    for name in ("treasure_buffer.hh", "treasure_domain.hh", "treasure_lru_rp.hh", "treasure_lru_rp.cc"):
        target = target_dir / name
        updated[target] = (source_dir / name).read_bytes()
        project_path = "tp2/gem5/src/mem/cache/replacement_policies/" + name
        old_source = subprocess.run(["git", "-C", str(repo_root.parent), "show", "HEAD:" + project_path],
                                    capture_output=True)
        if old_source.returncode == 0:
            legacy[target] = old_source.stdout
        if name == "treasure_domain.hh":
            legacy[target] = (repo_root / "gem5/legacy/treasure_domain_v1.hh").read_bytes()

    allowed = {path.relative_to(gem5_root).as_posix() for path in updated}
    changed = subprocess.run(["git", "-C", str(gem5_root), "diff", "HEAD", "--name-only", "-z"],
                             check=True, capture_output=True).stdout
    untracked = subprocess.run(["git", "-C", str(gem5_root), "ls-files", "--others", "--exclude-standard", "-z"],
                               check=True, capture_output=True).stdout
    extras = {name.decode() for name in (changed + untracked).split(b"\0") if name} - allowed
    if extras:
        raise RuntimeError("Unrelated gem5 changes must be preserved: " + ", ".join(sorted(extras)))

    pending = []
    for path, content in updated.items():
        if path.exists():
            current = path.read_bytes()
            if current == content:
                continue
            known = [value.replace(b"\r\n", b"\n") for value in
                     (originals.get(path), legacy.get(path), intermediate.get(path)) if value is not None]
            if current.replace(b"\r\n", b"\n") not in known:
                raise RuntimeError("Refusing to overwrite unrecognized local content: " + str(path))
        elif path in originals:
            raise RuntimeError("Tracked gem5 file is missing: " + str(path))
        pending.append((path, content))

    if args.check and pending:
        raise RuntimeError("Overlay is missing or outdated; apply it and rebuild gem5")
    for path, content in pending:
        path.write_bytes(content)

    print("Treasure-LRU CPU-domain overlay verified for gem5 v24.1.0.3.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
