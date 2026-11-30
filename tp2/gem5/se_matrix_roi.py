#!/usr/bin/env python3
"""Two-core classic-cache SE experiment with an explicitly delimited ROI."""
import argparse
import json
from pathlib import Path

import m5
from m5.params import NULL
from m5.objects import (
    AddrRange, Cache, DDR3_1600_8x8, L2XBar, LRURP, MemCtrl, Process,
    Root, SEWorkload, SrcClockDomain, System, SystemXBar, VoltageDomain,
    X86O3CPU,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", required=True)
    parser.add_argument("--rows", type=int, required=True)
    parser.add_argument("--columns", type=int, required=True)
    parser.add_argument("--stride", type=int, required=True)
    parser.add_argument("--interferer-stride", type=int, required=True)
    parser.add_argument("--repeats", type=int, required=True)
    parser.add_argument("--warmup-insts", type=int, required=True)
    parser.add_argument("--roi-insts", type=int, required=True)
    parser.add_argument("--l2-size", default="2MiB")
    parser.add_argument("--l2-assoc", type=int, default=16)
    parser.add_argument("--cacheline-size", type=int, default=64)
    parser.add_argument("--treasure-lru", action="store_true")
    parser.add_argument("--work-markers", action="store_true")
    args = parser.parse_args()

    system = System()
    system.clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
    system.mem_mode = "timing"
    system.mem_ranges = [AddrRange("8GiB")]
    system.cache_line_size = args.cacheline_size
    system.exit_on_work_items = args.work_markers
    system.cpu = [X86O3CPU(cpu_id=i) for i in range(2)]
    system.membus = SystemXBar()
    system.l2bus = L2XBar()
    system.l2 = Cache(
        size=args.l2_size, assoc=args.l2_assoc,
        tag_latency=20, data_latency=20, response_latency=20,
        mshrs=32, tgts_per_mshr=16, replacement_policy=LRURP(),
        prefetcher=NULL,
    )
    if args.treasure_lru:
        from m5.objects import TreasureLRURP
        system.l2.replacement_policy = TreasureLRURP(
            block_size=args.cacheline_size,
            domain_prefixes=["cpu0", "cpu1"])
    system.l2.cpu_side = system.l2bus.mem_side_ports
    system.l2.mem_side = system.membus.cpu_side_ports
    system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())
    system.mem_ctrl.dram.range = system.mem_ranges[0]
    system.mem_ctrl.port = system.membus.mem_side_ports
    system.system_port = system.membus.cpu_side_ports
    system.workload = SEWorkload.init_compatible(args.benchmark)

    for i, cpu in enumerate(system.cpu):
        l1i = Cache(size="32KiB", assoc=8, tag_latency=2, data_latency=2,
                    response_latency=2, mshrs=16, tgts_per_mshr=16,
                    replacement_policy=LRURP(), prefetcher=NULL)
        l1d = Cache(size="64KiB", assoc=8, tag_latency=2, data_latency=2,
                    response_latency=2, mshrs=16, tgts_per_mshr=16,
                    replacement_policy=LRURP(), prefetcher=NULL)
        cpu.addPrivateSplitL1Caches(l1i, l1d)
        cpu.createInterruptController()
        cpu.connectAllPorts(system.l2bus.cpu_side_ports,
                            system.membus.cpu_side_ports,
                            system.membus.mem_side_ports)
        process = Process(pid=100 + i)
        process.executable = args.benchmark
        process.cwd = str(Path(args.benchmark).parent)
        stride = args.stride if i == 0 else args.interferer_stride
        process.cmd = [args.benchmark, str(args.rows), str(args.columns),
                       str(stride), str(args.repeats)]
        cpu.workload = process
        cpu.createThreads()

    root = Root(full_system=False, system=system)
    m5.instantiate()

    if args.work_markers:
        for _ in range(2):
            event = m5.simulate()
            if event.getCause() != "workbegin":
                raise RuntimeError("Workload ended before both initialization markers: " + event.getCause())

    for i, cpu in enumerate(system.cpu):
        cpu.scheduleInstStop(0, args.warmup_insts, f"tp2_warmup_{i}")
    warmed = set()
    while len(warmed) < 2:
        event = m5.simulate()
        cause = event.getCause()
        if cause not in ("tp2_warmup_0", "tp2_warmup_1"):
            raise RuntimeError("Workload ended during warmup: " + cause)
        warmed.add(cause)

    before = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
    start_tick = int(m5.curTick())
    m5.stats.reset()
    system.cpu[0].scheduleInstStop(0, args.roi_insts, "tp2_roi_complete")
    event = m5.simulate()
    after = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
    m5.stats.dump()
    metadata = {
        "completed": event.getCause() == "tp2_roi_complete",
        "exit_cause": event.getCause(), "control_cpu": 0,
        "warmup_insts_per_core_minimum": args.warmup_insts,
        "initialization_markers": args.work_markers,
        "roi_insts_requested_cpu0": args.roi_insts,
        "roi_insts_actual": [end - begin for begin, end in zip(before, after)],
        "instructions_at_roi_start": before,
        "roi_start_tick": start_tick, "roi_end_tick": int(m5.curTick()),
        "cpu_clock": "2GHz", "l1i": "32KiB", "l1d": "64KiB",
        "l2": args.l2_size, "l2_assoc": args.l2_assoc,
        "memory": "8GiB DDR3_1600_8x8",
        "domain_semantics": "CPU index from explicit requestor-name prefixes",
        "policy": "treasure_lru_instrumentation" if args.treasure_lru else "lru",
    }
    (Path(m5.options.outdir) / "roi.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print("TP2_ROI " + json.dumps(metadata), flush=True)
    if not metadata["completed"]:
        raise RuntimeError("Workload terminated before completing the ROI: " + event.getCause())
    actual = metadata["roi_insts_actual"][0]
    if not args.roi_insts <= actual < args.roi_insts + 16:
        raise RuntimeError("CPU0 instruction count is outside the ROI tolerance")


if __name__ in ("__main__", "__m5_main__"):
    main()
