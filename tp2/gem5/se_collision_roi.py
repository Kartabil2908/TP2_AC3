#!/usr/bin/env python3
"""Controlled physical-address collision; same hardware as the matrix runs."""
import argparse
import json
from pathlib import Path

import m5
from m5.params import NULL
from m5.objects import (
    AddrRange, Cache, DDR3_1600_8x8, L2XBar, LRURP, MemCtrl, Process,
    Root, SEWorkload, SrcClockDomain, System, SystemXBar, VoltageDomain, X86O3CPU,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", required=True)
    parser.add_argument("--warmup-insts", type=int, default=100000)
    parser.add_argument("--roi-insts", type=int, default=300000)
    parser.add_argument("--iterations", type=int, default=1000000)
    parser.add_argument("--treasure-lru", action="store_true")
    args = parser.parse_args()
    system = System()
    system.clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
    system.mem_mode = "timing"
    system.mem_ranges = [AddrRange("8GiB")]
    system.cache_line_size = 64
    system.exit_on_work_items = True
    system.cpu = [X86O3CPU(cpu_id=i) for i in range(2)]
    system.membus = SystemXBar()
    system.l2bus = L2XBar()
    system.l2 = Cache(size="2MiB", assoc=16, tag_latency=20, data_latency=20,
                      response_latency=20, mshrs=32, tgts_per_mshr=16,
                      replacement_policy=LRURP(), prefetcher=NULL)
    if args.treasure_lru:
        from m5.objects import TreasureLRURP
        system.l2.replacement_policy = TreasureLRURP(
            block_size=64, domain_prefixes=["cpu0", "cpu1"])
    system.l2.cpu_side = system.l2bus.mem_side_ports
    system.l2.mem_side = system.membus.cpu_side_ports
    system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())
    system.mem_ctrl.dram.range = system.mem_ranges[0]
    system.mem_ctrl.port = system.membus.mem_side_ports
    system.system_port = system.membus.cpu_side_ports
    system.workload = SEWorkload.init_compatible(args.benchmark)
    processes = []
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
                            system.membus.cpu_side_ports, system.membus.mem_side_ports)
        process = Process(pid=100 + i)
        process.executable = args.benchmark
        process.cwd = str(Path(args.benchmark).parent)
        process.cmd = [args.benchmark, str(args.iterations)]
        cpu.workload = process
        cpu.createThreads()
        processes.append(process)
    root = Root(full_system=False, system=system)
    m5.instantiate()

    virtual = 0x40000000
    size = 2 * 1024 * 1024
    mappings = []
    targets = []
    for i, process in enumerate(processes):
        physical = 0x10000000 + i * size
        if not process.map(virtual, physical, size, True):
            raise RuntimeError("Controlled physical mapping failed")
        lines = [physical + 0x1F800 + line * 0x20000 for line in range(16)]
        targets.extend(lines)
        mappings.append({"cpu": i, "virtual_base": virtual, "physical_base": physical,
                         "size": size, "target_physical_addresses": lines})
    sets = sorted({(address // 64) % 2048 for address in targets})
    if len(sets) != 1 or len(set(targets)) != 32:
        raise RuntimeError("Controlled addresses do not form the expected LLC-set collision")
    for _ in range(2):
        event = m5.simulate()
        if event.getCause() != "workbegin":
            raise RuntimeError("Missing initialization work marker: " + event.getCause())
    for i, cpu in enumerate(system.cpu):
        cpu.scheduleInstStop(0, args.warmup_insts, f"tp2_warmup_{i}")
    warmed = set()
    while len(warmed) < 2:
        event = m5.simulate()
        if event.getCause() not in ("tp2_warmup_0", "tp2_warmup_1"):
            raise RuntimeError("Workload ended during warmup: " + event.getCause())
        warmed.add(event.getCause())
    before = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
    start_tick = int(m5.curTick())
    m5.stats.reset()
    system.cpu[0].scheduleInstStop(0, args.roi_insts, "tp2_roi_complete")
    event = m5.simulate()
    after = [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]
    m5.stats.dump()
    metadata = {
        "completed": event.getCause() == "tp2_roi_complete", "exit_cause": event.getCause(),
        "control_cpu": 0, "initialization_markers": True,
        "warmup_insts_per_core_minimum": args.warmup_insts,
        "roi_insts_requested_cpu0": args.roi_insts,
        "roi_insts_actual": [end - begin for begin, end in zip(before, after)],
        "instructions_at_roi_start": before, "roi_start_tick": start_tick,
        "roi_end_tick": int(m5.curTick()), "cpu_clock": "2GHz",
        "l1i": "32KiB", "l1d": "64KiB", "l2": "2MiB", "l2_assoc": 16,
        "memory": "8GiB DDR3_1600_8x8",
        "domain_semantics": "CPU index from explicit requestor-name prefixes",
        "policy": "treasure_lru_instrumentation" if args.treasure_lru else "lru",
        "controlled_mappings": mappings, "llc_set_indices": sets,
        "scope": "artificial conflict diagnostic; not a natural application workload",
    }
    (Path(m5.options.outdir) / "roi.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print("TP2_ROI " + json.dumps(metadata), flush=True)
    if not metadata["completed"] or not args.roi_insts <= metadata["roi_insts_actual"][0] < args.roi_insts + 16:
        raise RuntimeError("The controlled workload did not complete its fixed ROI")


if __name__ in ("__main__", "__m5_main__"):
    main()
