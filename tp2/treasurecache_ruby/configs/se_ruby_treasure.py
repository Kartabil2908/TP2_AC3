#!/usr/bin/env python3
"""gem5 Ruby MESI_Two_Level SE runner for TreasureCache functional validation."""
import argparse
import json
import sys
from pathlib import Path

import m5
from m5.objects import (
    AddrRange,
    Process,
    Root,
    SEWorkload,
    SrcClockDomain,
    System,
    VoltageDomain,
    X86O3CPU,
    X86TimingSimpleCPU,
)

GEM5_CONFIGS = Path(m5.util.addToPath if False else __file__).resolve()
for parent in Path(__file__).resolve().parents:
    if (parent / "configs" / "ruby" / "Ruby.py").exists():
        sys.path.insert(0, str(parent / "configs"))
        break
else:
    # Fallback to standard gem5-treasure-demo configs path if run from repo
    sys.path.insert(0, str(Path.home() / "gem5-treasure-demo" / "configs"))

from common import Options
from ruby import Ruby


def parse_args():
    parser = argparse.ArgumentParser(
        description="gem5 Ruby MESI_Two_Level SE runner for TreasureCache"
    )
    Options.addNoISAOptions(parser)
    Ruby.define_options(parser)

    parser.add_argument("--cpu-model", choices=["timing", "o3"], default="timing")
    parser.add_argument("--cpu0-cmd", required=True, help="Command for CPU 0")
    parser.add_argument("--cpu0-args", nargs="*", default=[])
    parser.add_argument("--cpu1-cmd", default="", help="Optional command for CPU 1")
    parser.add_argument("--cpu1-args", nargs="*", default=[])
    parser.add_argument("--treasure-enabled", type=int, default=1)
    parser.add_argument("--treasure-entries", type=int, default=256)
    parser.add_argument("--treasure-threshold", type=int, default=128)
    parser.add_argument("--treasure-hit-latency", type=int, default=2)
    parser.add_argument("--treasure-miss-latency", type=int, default=0)
    parser.add_argument("--treasure-seed", type=int, default=42)
    parser.add_argument("--map-collision", action="store_true")
    parser.add_argument("--work-roi", action="store_true",
                        help="Reset stats on workbegin and dump on workend")
    parser.add_argument("--roi-insts", type=int, default=0,
                        help="If >0 with --work-roi, stop CPU0 after N ROI insts")
    parser.add_argument("--warmup-insts", type=int, default=0)
    return parser.parse_args()


def main():
    args = parse_args()
    args.ruby = True
    if not hasattr(args, "num_l2caches") or args.num_l2caches is None:
        args.num_l2caches = 1
    if not hasattr(args, "num_dirs") or args.num_dirs is None:
        args.num_dirs = 1

    system = System()
    system.voltage_domain = VoltageDomain(voltage="1.0V")
    system.clk_domain = SrcClockDomain(
        clock=args.sys_clock, voltage_domain=system.voltage_domain
    )
    system.mem_mode = "timing"
    system.mem_ranges = [AddrRange(args.mem_size)]
    system.cache_line_size = args.cacheline_size
    if args.work_roi:
        system.exit_on_work_items = True

    cpu_cls = X86TimingSimpleCPU if args.cpu_model == "timing" else X86O3CPU
    system.cpu = [cpu_cls(cpu_id=i) for i in range(args.num_cpus)]

    cmds = [(args.cpu0_cmd, args.cpu0_args)]
    if args.num_cpus >= 2:
        c1 = args.cpu1_cmd if args.cpu1_cmd else args.cpu0_cmd
        a1 = args.cpu1_args if args.cpu1_cmd else args.cpu0_args
        cmds.append((c1, a1))

    processes = []
    for i, cpu in enumerate(system.cpu):
        exe, argv = cmds[i]
        proc = Process(pid=100 + i)
        proc.executable = exe
        proc.cwd = str(Path(exe).resolve().parent)
        proc.cmd = [exe] + list(argv)
        cpu.workload = proc
        cpu.createThreads()
        processes.append(proc)

    system.workload = SEWorkload.init_compatible(cmds[0][0])

    Ruby.create_system(args, False, system)
    assert args.num_cpus == len(system.ruby._cpu_ports)

    system.ruby.clk_domain = SrcClockDomain(
        clock=args.ruby_clock, voltage_domain=system.voltage_domain
    )

    for i, cpu in enumerate(system.cpu):
        cpu.createInterruptController()
        system.ruby._cpu_ports[i].connectCpuPorts(cpu)

    # Configure TreasureBuffer on L2 controller(s) if the SimObject supports it.
    for l2_idx in range(args.num_l2caches):
        l2_cntrl = getattr(system.ruby, f"l2_cntrl{l2_idx}")
        if hasattr(l2_cntrl, "treasure"):
            from m5.objects import RubyTreasureBuffer
            l2_cntrl.treasure = RubyTreasureBuffer(
                enabled=bool(args.treasure_enabled),
                num_entries=args.treasure_entries,
                num_domains=args.num_cpus,
                global_threshold=args.treasure_threshold,
                hit_latency=args.treasure_hit_latency,
                miss_latency=args.treasure_miss_latency,
                block_size=args.cacheline_size,
                seed=args.treasure_seed,
            )

    root = Root(full_system=False, system=system)
    m5.instantiate()

    if args.map_collision:
        virtual = 0x40000000
        size = 4 * 1024 * 1024
        for i, proc in enumerate(processes):
            physical = 0x10000000 + i * size
            if not proc.map(virtual, physical, size, True):
                raise RuntimeError(f"Physical collision mapping failed for CPU {i}")

    roi_info = {
        "cpu_model": args.cpu_model,
        "num_cpus": args.num_cpus,
        "l1d_size": args.l1d_size,
        "l1d_assoc": args.l1d_assoc,
        "l2_size": args.l2_size,
        "l2_assoc": args.l2_assoc,
        "treasure_enabled": bool(args.treasure_enabled),
        "treasure_entries": args.treasure_entries,
        "treasure_threshold": args.treasure_threshold,
        "treasure_hit_latency": args.treasure_hit_latency,
        "treasure_miss_latency": args.treasure_miss_latency,
        "treasure_seed": args.treasure_seed,
    }

    if args.work_roi:
        # Wait for all CPUs to signal workbegin
        begins = 0
        while begins < args.num_cpus:
            ev = m5.simulate()
            if ev.getCause() == "workbegin":
                begins += 1
            else:
                raise RuntimeError(f"Unexpected exit before workbegin: {ev.getCause()}")

        if args.warmup_insts > 0:
            for i, cpu in enumerate(system.cpu):
                cpu.scheduleInstStop(0, args.warmup_insts, f"warmup_{i}")
            warmed = set()
            while len(warmed) < args.num_cpus:
                ev = m5.simulate()
                if ev.getCause().startswith("warmup_"):
                    warmed.add(ev.getCause())
                else:
                    raise RuntimeError(f"Unexpected exit during warmup: {ev.getCause()}")

        before = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
        start_tick = int(m5.curTick())
        m5.stats.reset()

        if args.roi_insts > 0:
            system.cpu[0].scheduleInstStop(0, args.roi_insts, "roi_inst_done")
            ev = m5.simulate()
            roi_info["exit_cause"] = ev.getCause()
        else:
            ends = 0
            while ends < args.num_cpus:
                ev = m5.simulate()
                if ev.getCause() == "workend":
                    ends += 1
                else:
                    roi_info["exit_cause"] = ev.getCause()
                    break
            else:
                roi_info["exit_cause"] = "workend"

        after = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
        m5.stats.dump()
        roi_info["roi_insts"] = [e - b for b, e in zip(before, after)]
        roi_info["roi_start_tick"] = start_tick
        roi_info["roi_end_tick"] = int(m5.curTick())
        roi_info["roi_ticks"] = roi_info["roi_end_tick"] - start_tick
    else:
        ev = m5.simulate()
        roi_info["exit_cause"] = ev.getCause()
        roi_info["total_ticks"] = int(m5.curTick())

    (Path(m5.options.outdir) / "roi.json").write_text(
        json.dumps(roi_info, indent=2) + "\n"
    )
    print("TREASURE_RUN", json.dumps(roi_info), flush=True)


if __name__ in ("__main__", "__m5_main__"):
    main()
