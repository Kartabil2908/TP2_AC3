"""Statistics shared by the gem5 runners and the TP2 analyzer."""
import math
import re
from pathlib import Path
from typing import Dict, Optional

BEGIN_STATS = "---------- Begin Simulation Statistics ----------"
END_STATS = "---------- End Simulation Statistics ----------"


def parse_stats(path: Path) -> Dict[str, float]:
    text = path.read_text(encoding="utf-8", errors="replace")
    begin = r"^-{10} Begin Simulation Statistics[ \t]+-{10}[ \t]*\r?$"
    end = r"^-{10} End Simulation Statistics[ \t]+-{10}[ \t]*\r?$"
    blocks = re.findall(begin + r"(.*?)" + end, text, re.DOTALL | re.MULTILINE)
    if not blocks:
        raise RuntimeError(f"No complete statistics block found in {path}.")
    values = {}
    for line in blocks[-1].splitlines():
        fields = line.split()
        if len(fields) >= 2:
            try:
                value = float(fields[1])
            except ValueError:
                continue
            if math.isfinite(value):
                values[fields[0]] = value
    return values


def percent_change(baseline: float, measured: float) -> Optional[float]:
    return None if baseline == 0 else (measured - baseline) * 100.0 / baseline


def core_ipcs(stats):
    for prefix in ("switch_cpus", "cpu"):
        values = {key: value for key, value in stats.items()
                  if re.fullmatch(r"system\." + prefix + r"\d*\.ipc", key)}
        if values:
            return values
    raise RuntimeError("No CPU IPC statistics found")


def measurements(stats):
    ipcs = core_ipcs(stats)
    access_key = "system.l2.overallAccesses::total"
    if "simSeconds" not in stats or access_key not in stats:
        raise RuntimeError("Missing gem5 statistics: simSeconds or LLC accesses")
    accesses = stats[access_key]
    if accesses <= 0:
        raise RuntimeError("L2 access count is zero or negative")
    miss_key = "system.l2.overallMisses::total"
    if miss_key in stats:
        misses = stats[miss_key]
    elif stats.get("system.l2.overallHits::total") == accesses:
        # gem5's nozero flag can suppress the complete zero-miss vector.
        misses = 0.0
    else:
        raise RuntimeError("Missing gem5 statistics: " + miss_key)
    if not 0 <= misses <= accesses:
        raise RuntimeError("LLC misses must be between zero and the access count")
    seconds = stats["simSeconds"]
    if "simTicks" in stats and stats.get("simFreq", 0) > 0:
        seconds = stats["simTicks"] / stats["simFreq"]
    if seconds <= 0:
        raise RuntimeError("Measured simulated time must be positive")
    return {"sim_seconds": seconds, "ipc": sum(ipcs.values()) / len(ipcs),
            "l2_accesses": accesses, "l2_misses": misses, "l2_miss_rate": misses / accesses}
