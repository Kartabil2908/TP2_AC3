# gem5 TP2 experiment

This directory contains an overlay and an experiment runner for gem5
`v24.1.0.3`. The policy is an instrumentation prototype: it retains LRU
replacement and records cross-requestor evictions plus later buffer tag
matches. `candidate_hits` are **not** LLC hits served by the buffer; the
prototype does not restore data or change access latency and therefore does
not validate the security effectiveness of TreasureCache.

## Requirements

- A clean gem5 checkout at tag `v24.1.0.3`, built for X86 with `O3CPU`.
- Linux or WSL with the gem5 build dependencies.
- A Linux x86-64 build of `benchmarks/matrix_stride.c`.
- Python 3.8 or newer for the overlay and runner.

The SPEC CPU and PARSEC workloads named in the TP2 document are not included.
SPEC CPU requires an authorized distribution and PARSEC must be obtained
separately; this runner only executes the in-repository matrix/stride
microbenchmark.

## Build and run

From the repository root in Linux/WSL:

```sh
python3 gem5/apply_gem5_overlay.py /path/to/gem5-v24.1.0.3
cd /path/to/gem5-v24.1.0.3
scons build/X86/gem5.opt -j"$(nproc)"
cd /path/to/TP2_AC3
make -C benchmarks
python3 gem5/run_tp2_matrix.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --benchmark /path/to/TP2_AC3/benchmarks/matrix_stride \
  --output-dir /path/to/results/tp2-matrix
```

For SPEC/PARSEC and all workloads in the TP2, copy
`gem5/workloads.example.json` to a private manifest with real executable paths,
licenses and input hashes, then run:

```sh
python3 gem5/run_tp2_workloads.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --manifest /path/to/workloads.json \
  --output-dir /path/to/results/tp2-full

python3 gem5/analyze_tp2_runs.py \
  --runs-json /path/to/results/tp2-full/runs.json \
  --output-dir /path/to/results/tp2-analysis
```

The analyzer produces `summary.json`, `results.csv` and `results.md` only from
real gem5 `stats.txt` files. It refuses to run if the external executables or
policy pairs are absent. The end-to-end checklist is in
`gem5/TP2_CHECKLIST.md`.

The runner performs matched two-core SE runs with private L1 caches, a shared
2 MiB L2, `O3CPU`, and 64-byte cache lines. CPU 0 and CPU 1 run the same
benchmark with different strides. gem5 fast-forwards the configured warm-up
instruction count with its simple CPU model and resets statistics before the
O3CPU measurement phase. The switch is triggered when a CPU reaches that
instruction count. The runner records simulated seconds, each CPU's
IPC, L2 accesses/misses/miss rate, policy counters, and percentage changes in
`summary.json`; raw gem5 output and `stats.txt` remain in each run directory.
The output directory must not already exist. Matrix dimensions, repetitions,
cache parameters, and an optional instruction cap can be changed through
`--help`.

It does not execute SPEC/PARSEC or measure a serving buffer's latency impact.
These limitations must be resolved before reporting the TP2 evaluation as
complete.

## Local checks

From PowerShell with a C++17 compiler and a C11 compiler available:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tests\run_treasure_buffer_tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\tests\run_matrix_stride_tests.ps1
python -m unittest discover -s tests -p "test_gem5_runner.py"
```

The repository-side execution scripts are complete. Real gem5 experiments remain
blocked on this Windows host until WSL virtualization is enabled in firmware,
a Linux distribution is installed, and licensed SPEC/PARSEC workloads are
available. The WSL platform package was installed by the repository setup
attempt, but WSL2 cannot start while VM virtualization is disabled.
