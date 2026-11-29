# gem5 TP2 experiment

This directory contains an overlay and an experiment runner for gem5
`v24.1.0.3`. The policy is an instrumentation prototype: it retains LRU
replacement and records cross-CPU-domain evictions plus later buffer tag
matches. `candidate_hits` are **not** LLC hits served by the buffer; the
prototype does not restore data or change access latency and therefore does
not validate the security effectiveness of TreasureCache.

## PARSEC stage

PARSEC x264 and freqmine have been downloaded and built for this project.
Use the dedicated [PARSEC workflow](../parsec/README.md), including its
native/output validation and real shared-process thread configuration.
The older generic workload runner below remains a SPEC preparation draft;
it does not replace this validated PARSEC workflow.

The current overlay also preserves cloned SE Process pointers across CPU
takeover and resolves futex wakeups to the active thread context. Rebuild
gem5 after applying this overlay update. The original microbenchmark binary
and its published evidence remain preserved separately.

## Requirements

- A clean gem5 checkout at tag `v24.1.0.3`, built for X86 with `O3CPU`.
- Linux or WSL with the gem5 build dependencies.
- A Linux x86-64 build of `tp2/benchmarks/matrix_stride.c`.
- Python 3.8 or newer for the overlay and runner.

The SPEC CPU and PARSEC workloads named in the TP2 document are not included.
SPEC CPU requires an authorized distribution and PARSEC must be obtained
separately; this runner only executes the in-repository matrix/stride
microbenchmark.

## Build and run

From the repository root in Linux/WSL:

```sh
python3 tp2/gem5/apply_gem5_overlay.py /path/to/gem5-v24.1.0.3
cd /path/to/gem5-v24.1.0.3
scons build/X86/gem5.opt -j"$(nproc)"
scons -C util/m5 build/x86/out/libm5.a -j2
cd /path/to/TP2_AC3
make -C tp2/benchmarks matrix_stride_gem5 \
  M5_INCLUDE=-I/path/to/gem5-v24.1.0.3/include \
  M5_LIB=/path/to/gem5-v24.1.0.3/util/m5/build/x86/out/libm5.a
python3 tp2/gem5/run_tp2_matrix.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --benchmark /path/to/TP2_AC3/tp2/benchmarks/matrix_stride_gem5 \
  --output-dir /path/to/results/tp2-matrix \
  --work-markers --warmup-insts 100000 --roi-insts 300000
```

For SPEC/PARSEC and all workloads in the TP2, copy
`tp2/gem5/workloads.example.json` to a private manifest with real executable paths,
licenses and input hashes, then run:

```sh
python3 tp2/gem5/run_tp2_workloads.py \
  --gem5-root /path/to/gem5-v24.1.0.3 \
  --gem5-bin /path/to/gem5-v24.1.0.3/build/X86/gem5.opt \
  --manifest /path/to/workloads.json \
  --output-dir /path/to/results/tp2-full

python3 tp2/gem5/analyze_tp2_runs.py \
  --runs-json /path/to/results/tp2-full/runs.json \
  --output-dir /path/to/results/tp2-analysis
```

The analyzer produces `summary.json`, `results.csv` and `results.md` only from
real gem5 `stats.txt` files. It refuses to run if the external executables or
policy pairs are absent. The end-to-end checklist is in
`tp2/documentacao/TP2_CHECKLIST.md`.

The matrix runner performs matched two-core SE runs with private L1 caches,
a shared 2 MiB L2, `O3CPU`, and 64-byte cache lines. CPU 0 and CPU 1 run
independent single-threaded processes with different strides. The new
`se_matrix_roi.py` configuration uses O3CPU throughout: both cores warm up
before counters reset, and CPU 0 delimits a fixed instruction-count ROI.
CPU 1 continues concurrently; both actual counts are saved in `roi.json`.
The runner records simulated seconds, each CPU's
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
powershell -NoProfile -ExecutionPolicy Bypass -File .\tp2\tests\run_matrix_stride_tests.ps1
python -m unittest discover -s tp2/tests -p "test_*.py"
```

## Reproducible microbenchmark experiments

WSL2 with Ubuntu 24.04 was verified operational on 2026-11-29. Do not treat the
older firmware-virtualization diagnosis as the current blocker. The original
gem5 checkout is preserved; the v24.1.0.3 experiment uses an isolated worktree:

```text
/home/gogota/arq3-gem5-test/gem5-tp2-v24.1.0.3
```

After building that checkout with the overlay, run from the project root:

```sh
bash tp2/gem5/reproduce_microbenchmarks.sh
```

`GEM5_ROOT` may select another verified v24.1.0.3 checkout with the overlay.
`OUTPUT_DIR` selects a new destination. The script compiles a static benchmark
with gem5 work markers, runs the local tests, and executes three repetitions
of three matrix cases plus a controlled collision diagnostic. Each case is
paired between LRU and Treasure-LRU instrumentation, for 24 runs by default:

| Case | Matrix per process | CPU0/CPU1 stride | Allocation per process |
|---|---|---|---|
| llc_resident | 64 x 1024 | 1 / 16 | 512 KiB |
| sequential | 256 x 2048 | 1 / 16 | 4 MiB |
| strided | 256 x 2048 | 16 / 1 | 4 MiB |

The additional `domain_collision` C workload uses 16 volatile load addresses per
core. `se_collision_roi.py` explicitly maps disjoint physical regions so all
32 distinct lines target LLC set 2016. Each core exceeds its L1 set's 8 ways,
and the two cores compete for the same 16-way LLC set without shrinking the
cache. This is an artificial conflict diagnostic, not a natural application
or a substitute for SPEC/PARSEC. All mapped addresses are saved in `roi.json`.

The diagnostic requires positive cross-core evictions, insertions, valid FIFO
overwrites and tag matches. Unknown-domain evictions remain separately counted;
none are inferred to be cross-core. A FIFO overwrite does not prove that the
buffer remains permanently full. The initial matrix experiment can therefore
remain informative even when it produces no cross-core evictions in its ROI.

The default warmup is at least 100,000 O3 instructions per core after both
initialization markers. The measured window is 300,000 CPU0 instructions.
These defaults can be changed with `WARMUP_INSTS`, `ROI_INSTS`, and
`REPETITIONS`. They are short fixed-window microbenchmark samples, not full
SPEC/PARSEC runs or full application runtimes.

The measured setup uses a 2 GHz clock, 32 KiB L1I and 64 KiB L1D per core,
8-way L1 caches, 2 MiB/16-way shared L2, 64-byte lines, disabled prefetchers,
and an 8 GiB DDR3_1600_8x8 address range. These parameters are identical within
each policy pair. There is no atomic fast-forward or CPU-model switch in this
matrix configuration.

The initializer uses `m5_work_begin`/`m5_work_end`. Statistics are reset only by
the simulator configuration, not separately by each process. The ROI must
end at its explicit instruction event; an early workload exit fails the run.
`--maxinsts` remains a legacy alias for warmup plus ROI; new commands should
use `--roi-insts` directly.

`runs.json` preserves each repetition, relative statistics paths, binary and
configuration hashes, and an explicit list of unavailable suites. The analyzer
generates per-repetition results plus means and sample standard deviations in
`summary.json`. `analysis/` preserves the three matrix cases, while
`runs_complete.json` and `analysis_complete/` consolidate all four scenarios.
`audit_tp2_results.py` verifies actual `config.json` hardware identity, correct
policy types, matching instruction windows and ROI time against raw stats.
A zero miss baseline produces an undefined percentage shown as
N/A, not a fabricated 0 percent. Time uses simTicks/simFreq where available.
The CSV distinguishes `miss_delta` (miss count) from `miss_rate_delta` (rate).

For figures, use a Python environment with Matplotlib and NumPy:

```sh
python3 tp2/gem5/plot_tp2_results.py \
  --summary /path/to/run/analysis_complete/summary.json \
  --output-dir /path/to/run/figures

python3 tp2/gem5/write_tp2_report.py --results /path/to/run
```

Plotting dependencies are pinned in `requirements-plots.txt`. They may be
installed in a dedicated virtual environment; they are not needed to compile
or execute gem5. The tested plotting environment was an isolated Windows
Python environment, reading the same portable JSON results.

The buffer maps requestor names through explicit CPU prefixes (`cpu0`
and `cpu1`; gem5 strips the System name from registered requestors). I-cache, D-cache and walkers
of one core share a domain instead of being misclassified as distinct domains.
Unknown requestors are counted separately and never treated as cross-domain
evictions. Standalone C++ tests cover this mapping, including the distinction
between cpu1 and cpu10. This convention still does not prove process isolation.

The overlay installer checks all destinations before writing. It can verify
an already-applied overlay and upgrade the original project overlay; unrelated
or unrecognized modifications are rejected. Use `--check` to verify without
writing, and rebuild gem5 after any overlay update.

SPEC CPU 2017 and PARSEC are still unavailable in the supplied project. Their
generic runner, inputs, thread behavior, and ROI must be validated on the real
applications before those proposed workloads can be marked complete.
