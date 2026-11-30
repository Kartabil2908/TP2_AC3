#!/usr/bin/env python3
"""Single-core O3 SE runner with a fixed warm-up and measurement window."""
import argparse
import json
from pathlib import Path

import m5
from m5.params import NULL
from m5.objects import (
    AddrRange,
    Cache,
    DDR3_1600_8x8,
    L2XBar,
    LRURP,
    MemCtrl,
    Process,
    Root,
    SEWorkload,
    SrcClockDomain,
    System,
    SystemXBar,
    VoltageDomain,
    X86O3CPU,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workload-json", type=Path, required=True)
    parser.add_argument("--warmup-insts", type=int, required=True)
    parser.add_argument("--roi-insts", type=int, required=True)
    parser.add_argument("--l1i-size", default="32KiB")
    parser.add_argument("--l1d-size", default="64KiB")
    parser.add_argument("--l1-assoc", type=int, default=8)
    parser.add_argument("--l2-size", default="2MiB")
    parser.add_argument("--l2-assoc", type=int, default=16)
    parser.add_argument("--cacheline-size", type=int, default=64)
    parser.add_argument("--treasure-lru", action="store_true")
    args = parser.parse_args()
    if min(args.warmup_insts, args.roi_insts, args.l1_assoc, args.l2_assoc) <= 0:
        parser.error("instruction windows and cache associativities must be positive")
    if args.cacheline_size <= 0 or args.cacheline_size & (args.cacheline_size - 1):
        parser.error("--cacheline-size must be a positive power of two")

    workload = json.loads(args.workload_json.read_text(encoding="utf-8"))
    executable = str(Path(workload["executable"]).resolve())
    cwd = str(Path(workload["cwd"]).resolve())
    argv = workload["argv"]
    if not isinstance(argv, list) or not all(isinstance(item, str) for item in argv):
        parser.error("workload argv must be a list of strings")

    system = System()
    system.clk_domain = SrcClockDomain(
        clock="2GHz", voltage_domain=VoltageDomain()
    )
    system.mem_mode = "timing"
    system.mem_ranges = [AddrRange("8GiB")]
    system.cache_line_size = args.cacheline_size
    system.cpu = X86O3CPU(cpu_id=0)
    system.membus = SystemXBar()
    system.l2bus = L2XBar()
    system.l2 = Cache(
        size=args.l2_size,
        assoc=args.l2_assoc,
        tag_latency=20,
        data_latency=20,
        response_latency=20,
        mshrs=32,
        tgts_per_mshr=16,
        replacement_policy=LRURP(),
        prefetcher=NULL,
    )
    if args.treasure_lru:
        from m5.objects import TreasureLRURP

        system.l2.replacement_policy = TreasureLRURP(
            block_size=args.cacheline_size,
            domain_prefixes=["cpu"],
        )

    l1i = Cache(
        size=args.l1i_size,
        assoc=args.l1_assoc,
        tag_latency=2,
        data_latency=2,
        response_latency=2,
        mshrs=16,
        tgts_per_mshr=16,
        replacement_policy=LRURP(),
        prefetcher=NULL,
    )
    l1d = Cache(
        size=args.l1d_size,
        assoc=args.l1_assoc,
        tag_latency=2,
        data_latency=2,
        response_latency=2,
        mshrs=16,
        tgts_per_mshr=16,
        replacement_policy=LRURP(),
        prefetcher=NULL,
    )
    system.cpu.addPrivateSplitL1Caches(l1i, l1d)
    system.cpu.createInterruptController()
    system.cpu.connectAllPorts(
        system.l2bus.cpu_side_ports,
        system.membus.cpu_side_ports,
        system.membus.mem_side_ports,
    )
    system.l2.cpu_side = system.l2bus.mem_side_ports
    system.l2.mem_side = system.membus.cpu_side_ports
    system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())
    system.mem_ctrl.dram.range = system.mem_ranges[0]
    system.mem_ctrl.port = system.membus.mem_side_ports
    system.system_port = system.membus.cpu_side_ports
    system.workload = SEWorkload.init_compatible(executable)

    process = Process(pid=100)
    process.executable = executable
    process.cwd = cwd
    process.cmd = [executable] + argv
    system.cpu.workload = process
    system.cpu.createThreads()

    root = Root(full_system=False, system=system)
    m5.instantiate()

    system.cpu.scheduleInstStop(0, args.warmup_insts, "tp2_spec_warmup")
    event = m5.simulate()
    if event.getCause() != "tp2_spec_warmup":
        raise RuntimeError(
            "SPEC workload exited before completing warm-up: "
            + event.getCause()
        )

    before = int(system.cpu.getCurrentInstCount(0))
    start_tick = int(m5.curTick())
    m5.stats.reset()
    system.cpu.scheduleInstStop(0, args.roi_insts, "tp2_spec_roi_complete")
    event = m5.simulate()
    after = int(system.cpu.getCurrentInstCount(0))
    m5.stats.dump()

    actual = after - before
    metadata = {
        "completed": event.getCause() == "tp2_spec_roi_complete",
        "exit_cause": event.getCause(),
        "suite": "SPEC CPU 2017",
        "workload": workload["name"],
        "policy": "treasure_lru_instrumentation" if args.treasure_lru else "lru",
        "warmup_insts_requested": args.warmup_insts,
        "warmup_insts_actual": before,
        "roi_insts_requested": args.roi_insts,
        "roi_insts_actual": actual,
        "instructions_at_roi_start": before,
        "roi_start_tick": start_tick,
        "roi_end_tick": int(m5.curTick()),
        "cpu_clock": "2GHz",
        "cpu": "O3CPU",
        "cpu_count": 1,
        "l1i": args.l1i_size,
        "l1d": args.l1d_size,
        "l1_assoc": args.l1_assoc,
        "l2": args.l2_size,
        "l2_assoc": args.l2_assoc,
        "cacheline_size": args.cacheline_size,
        "memory": "8GiB DDR3_1600_8x8",
        "domain_semantics": "single CPU requestor prefix cpu; SPEC run is not a security test",
    }
    output_dir = Path(m5.options.outdir)
    (output_dir / "roi.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    print("TP2_SPEC_ROI " + json.dumps(metadata), flush=True)
    if not metadata["completed"]:
        raise RuntimeError(
            "SPEC workload terminated before completing its ROI: "
            + event.getCause()
        )
    if not args.roi_insts <= actual < args.roi_insts + 16:
        raise RuntimeError(
            "SPEC instruction count is outside the 15-instruction ROI tolerance"
        )


if __name__ in ("__main__", "__m5_main__"):
    main()
