#!/usr/bin/env python3
"""PARSEC SE: one shared process, real clone threads, four O3 cores."""
import argparse
import json
from pathlib import Path
import m5
from m5.params import NULL
from m5.objects import (AddrRange, AtomicSimpleCPU, Cache, DDR3_1600_8x8, L2XBar, LRURP,
                        MemCtrl, Process, Root, SEWorkload, SrcClockDomain,
                        System, SystemXBar, VoltageDomain, X86O3CPU)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workload-json", required=True)
    parser.add_argument("--treasure-lru", action="store_true")
    parser.add_argument("--validate-complete", action="store_true",
                        help="Atomic functional validation only, excluded from timing tables")
    parser.add_argument("--fast-forward-workers", action="store_true",
                        help="Atomic serial preparation, then switch all cores and warm up O3")
    parser.add_argument("--validate-thread-switch", action="store_true")
    args = parser.parse_args()
    settings = json.loads(Path(args.workload_json).read_text())
    count = settings.get("cores", 4)
    system = System()
    system.clk_domain = SrcClockDomain(clock="2GHz", voltage_domain=VoltageDomain())
    fast_forward = (args.fast_forward_workers or args.validate_thread_switch) and not args.validate_complete
    system.mem_mode = "atomic" if args.validate_complete or fast_forward else "timing"
    system.mem_ranges = [AddrRange("8GiB")]
    system.cache_line_size = 64
    system.exit_on_work_items = True
    cpu_type = AtomicSimpleCPU if args.validate_complete or fast_forward else X86O3CPU
    system.cpu = [cpu_type(cpu_id=i) for i in range(count)]
    if args.validate_complete:
        for cpu in system.cpu:
            cpu.width = 16
    system.membus = SystemXBar()
    system.l2bus = L2XBar()
    system.l2 = Cache(size="2MiB", assoc=16, tag_latency=20,
                      data_latency=20, response_latency=20, mshrs=32,
                      tgts_per_mshr=16, replacement_policy=LRURP(), prefetcher=NULL)
    if args.treasure_lru:
        from m5.objects import TreasureLRURP
        system.l2.replacement_policy = TreasureLRURP(
            block_size=64, domain_prefixes=[f"cpu{i}|switch_cpus{i}" if fast_forward else f"cpu{i}" for i in range(count)])
    system.l2.cpu_side = system.l2bus.mem_side_ports
    system.l2.mem_side = system.membus.cpu_side_ports
    system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())
    system.mem_ctrl.dram.range = system.mem_ranges[0]
    system.mem_ctrl.port = system.membus.mem_side_ports
    system.system_port = system.membus.cpu_side_ports
    system.workload = SEWorkload.init_compatible(settings["executable"])
    # All cores initially reference the SAME Process. gem5 activates its main
    # context once and uses the remaining contexts for actual clone() threads.
    process = Process(pid=100)
    process.executable = settings["executable"]
    process.cmd = [settings["executable"]] + settings["arguments"]
    process.cwd = settings["cwd"]
    process.env = settings["environment"]
    for cpu in system.cpu:
        cpu.addPrivateSplitL1Caches(
            Cache(size="32KiB", assoc=8, tag_latency=2, data_latency=2,
                  response_latency=2, mshrs=16, tgts_per_mshr=16,
                  replacement_policy=LRURP(), prefetcher=NULL),
            Cache(size="64KiB", assoc=8, tag_latency=2, data_latency=2,
                  response_latency=2, mshrs=16, tgts_per_mshr=16,
                  replacement_policy=LRURP(), prefetcher=NULL))
        cpu.createInterruptController()
        cpu.connectAllPorts(system.l2bus.cpu_side_ports,
                            system.membus.cpu_side_ports,
                            system.membus.mem_side_ports)
        cpu.workload = process
        cpu.createThreads()
    if fast_forward:
        system.switch_cpus = [X86O3CPU(cpu_id=i, switched_out=True) for i in range(count)]
        for old, new in zip(system.cpu, system.switch_cpus):
            new.workload = process
            new.clk_domain = old.clk_domain
            new.isa = old.isa
            new.createThreads()
    root = Root(full_system=False, system=system)
    m5.instantiate()

    def simulate_stage(stage):
        limit = int(m5.curTick()) + settings.get("max_ticks", 10_000_000_000_000)
        while int(m5.curTick()) < limit:
            event = m5.simulate(min(10_000_000_000, limit-int(m5.curTick())))
            if event.getCause() != "simulate() limit reached":
                return event
            print("TP2_PROGRESS " + json.dumps({"stage": stage, "tick": int(m5.curTick()),
                  "instructions": [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]}), flush=True)
        return event

    begin = simulate_stage("initialization")
    if begin.getCause() != "workbegin":
        raise RuntimeError("PARSEC did not reach its ROI marker: " + begin.getCause())
    marker_tick = int(m5.curTick())
    if args.validate_complete:
        end = simulate_stage("complete_roi_validation")
        if end.getCause() != "workend":
            raise RuntimeError("Full PARSEC validation did not reach ROI end: " + end.getCause())
        event = simulate_stage("program_exit_validation")
        if "exiting with last active thread context" not in event.getCause() or event.getCode() != 0:
            raise RuntimeError("Full PARSEC validation did not exit normally: " + event.getCause())
        metadata = {"completed": True, "mode": "AtomicSimpleCPU functional validation only",
                    "exit_cause": event.getCause(), "exit_code": event.getCode(),
                    "retired_instructions_per_core": [int(cpu.getCurrentInstCount(0)) for cpu in system.cpu]}
        (Path(m5.options.outdir) / "validation.json").write_text(json.dumps(metadata, indent=2) + "\n")
        return
    control = settings.get("control_cpu", 1)
    active_cpus = system.cpu
    switch_tick = None
    if fast_forward:
        preparation_cpu = settings.get("preparation_cpu", control)
        system.cpu[preparation_cpu].scheduleInstStop(0, settings.get("preparation_worker_insts", 1000), "tp2_parsec_workers_ready")
        event = simulate_stage("atomic_preparation_until_worker")
        if event.getCause() != "tp2_parsec_workers_ready":
            raise RuntimeError("Worker did not start during fast-forward: " + event.getCause())
        m5.switchCpus(system, list(zip(system.cpu, system.switch_cpus)))
        active_cpus = system.switch_cpus
        switch_tick = int(m5.curTick())
    active_cpus[control].scheduleInstStop(0, settings["warmup_insts"], "tp2_parsec_warm")
    event = simulate_stage("worker_warmup")
    if event.getCause() != "tp2_parsec_warm":
        raise RuntimeError("PARSEC worker did not complete warmup: " + event.getCause())
    if args.validate_thread_switch:
        event = simulate_stage("thread_switch_program_completion")
        if event.getCause() != "workend":
            raise RuntimeError("Thread-switch validation did not reach workend: " + event.getCause())
        event = simulate_stage("thread_switch_program_exit")
        if "exiting with last active thread context" not in event.getCause() or event.getCode() != 0:
            raise RuntimeError("Thread-switch validation did not exit normally")
        metadata = {"completed": True, "mode": "Atomic/O3 thread transfer validation",
                    "exit_code": event.getCode(), "switch_tick": switch_tick}
        (Path(m5.options.outdir) / "validation.json").write_text(json.dumps(metadata, indent=2) + "\n")
        return
    before = [int(cpu.getCurrentInstCount(0)) for cpu in active_cpus]
    start = int(m5.curTick())
    m5.stats.reset()
    active_cpus[control].scheduleInstStop(0, settings["roi_insts"], "tp2_parsec_roi_complete")
    event = simulate_stage("measured_roi")
    after = [int(cpu.getCurrentInstCount(0)) for cpu in active_cpus]
    m5.stats.dump()
    metadata = {"completed": event.getCause() == "tp2_parsec_roi_complete",
                "exit_cause": event.getCause(), "control_cpu": control,
                "roi_marker_tick": marker_tick, "roi_start_tick": start,
                "roi_end_tick": int(m5.curTick()),
                "warmup_insts_control_cpu": settings["warmup_insts"],
                "roi_insts_requested": settings["roi_insts"],
                "roi_insts_actual": [b-a for a,b in zip(before,after)],
                "instructions_at_roi_start": before,
                "cores": count, "requested_workers": settings["threads"],
                "statistics_cpu_prefix": "switch_cpus" if fast_forward else "cpu",
                "atomic_preparation": fast_forward, "switch_to_o3_tick": switch_tick,
                "preparation_worker_insts": settings.get("preparation_worker_insts", 1000),
                "preparation_cpu": settings.get("preparation_cpu", control),
                "process_model": "one shared process with real clone threads",
                "sampling": "fixed instruction window on worker after original PARSEC ROI marker",
                "policy": "treasure_lru" if args.treasure_lru else "lru"}
    (Path(m5.options.outdir) / "roi.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print("TP2_PARSEC_ROI " + json.dumps(metadata), flush=True)
    if not metadata["completed"]:
        raise RuntimeError("PARSEC ROI incomplete: " + event.getCause())
    if not settings["roi_insts"] <= metadata["roi_insts_actual"][control] < settings["roi_insts"] + 16:
        raise RuntimeError("Unexpected worker instruction count")
    if sum(x > 0 for x in metadata["roi_insts_actual"]) < 2:
        raise RuntimeError("No concurrent multicore activity in measured window")


if __name__ in ("__main__", "__m5_main__"):
    main()
