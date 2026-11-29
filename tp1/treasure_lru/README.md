# ChampSim Treasure-LRU module

This directory contains a replacement-policy module for ChampSim, targeting
revision `410cee62d9c429c043ea611325ce00e6c303be2a` (the revision recorded in
`../resultados/treasure-lru/evidencias.json`).

## Integrate with ChampSim

Copy this TP1 module's `treasure_lru/treasure_lru/` directory into the ChampSim
checkout's `replacement/` directory so the files are at
`replacement/treasure_lru/`. Select `treasure_lru` as the replacement policy
in the cache configuration and build that configuration using the normal
ChampSim workflow for the pinned revision.

For example, save this as `treasure_config.json` in the ChampSim checkout:

```json
{
  "LLC": {
    "replacement": "treasure_lru"
  }
}
```

Then run `./config.sh treasure_config.json` followed by `make`, as described in
the ChampSim README, from a Linux/WSL environment. The resulting executable can
be run with the usual `--warmup-instructions`, `--simulation-instructions`,
and trace arguments.

The module implements LRU replacement and records the filling CPU as a
simplified security-domain ID. On a valid cross-domain eviction, it places the
victim's block address and owner ID in a 16-entry FIFO buffer. A later
same-domain tag check is counted as a `candidate_hit`; it is **not** returned
as a cache hit and does not change ChampSim's latency, memory requests, or
program execution. These counters are instrumentation only, not evidence that
the side channel is mitigated.

The buffer is a shadow structure: refill removes matching buffered copies, and
the candidate lookup does not refresh FIFO order. Domain IDs are CPU indices,
not operating-system process IDs. Shared data, coherence, and actual buffer
service are not modeled.

## Run the standalone buffer tests

On Windows, with `g++` or `clang++` available in `PATH`:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tp1\tests\run_treasure_buffer_tests.ps1
```

The tests compile the same buffer header used by the ChampSim module. They do
not compile the full module; that requires the pinned ChampSim source tree and
its build dependencies. This module targets ChampSim, not gem5. A gem5 port
requires a separate implementation against gem5's cache/replacement APIs.
