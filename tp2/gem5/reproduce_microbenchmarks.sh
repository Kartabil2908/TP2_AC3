#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_DIR=$(cd -- "$SCRIPT_DIR/../.." && pwd)
GEM5_ROOT=${GEM5_ROOT:-$HOME/arq3-gem5-test/gem5-tp2-v24.1.0.3}
OUTPUT_DIR=${OUTPUT_DIR:-$PROJECT_DIR/tp2/resultados/tp2-microbenchmarks-$(date +%Y%m%d-%H%M%S)}

test -x "$GEM5_ROOT/build/X86/gem5.opt" || {
  echo "Compile o gem5 com o overlay antes de executar este script: $GEM5_ROOT" >&2
  exit 1
}
python3 "$SCRIPT_DIR/apply_gem5_overlay.py" "$GEM5_ROOT" --check

python3 -B -m unittest discover -s "$PROJECT_DIR/tp2/tests" -p 'test_*.py' -v
test_binary=$(mktemp)
trap 'rm -f -- "$test_binary"' EXIT
g++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic -I"$PROJECT_DIR/tp2" \
  "$PROJECT_DIR/tp2/tests/gem5_treasure_buffer_test.cc" -o "$test_binary"
chmod u+x "$test_binary"
"$test_binary"

scons -C "$GEM5_ROOT/util/m5" build/x86/out/libm5.a -j2
make -C "$PROJECT_DIR/tp2/benchmarks" matrix_stride_gem5 domain_collision_gem5 \
  M5_INCLUDE="-I$GEM5_ROOT/include" \
  M5_LIB="$GEM5_ROOT/util/m5/build/x86/out/libm5.a"

python3 "$SCRIPT_DIR/run_tp2_matrix_suite.py" \
  --gem5-root "$GEM5_ROOT" --gem5-bin "$GEM5_ROOT/build/X86/gem5.opt" \
  --benchmark "$PROJECT_DIR/tp2/benchmarks/matrix_stride_gem5" \
  --output-dir "$OUTPUT_DIR" --repetitions "${REPETITIONS:-3}" \
  --warmup-insts "${WARMUP_INSTS:-100000}" --roi-insts "${ROI_INSTS:-300000}"
python3 "$SCRIPT_DIR/run_tp2_collision.py" \
  --gem5-root "$GEM5_ROOT" --gem5-bin "$GEM5_ROOT/build/X86/gem5.opt" \
  --benchmark "$PROJECT_DIR/tp2/benchmarks/domain_collision_gem5" \
  --output-dir "$OUTPUT_DIR/controlled_collision" --repetitions "${REPETITIONS:-3}" \
  --warmup-insts "${WARMUP_INSTS:-100000}" --roi-insts "${ROI_INSTS:-300000}"
python3 "$SCRIPT_DIR/combine_tp2_runs.py" --results "$OUTPUT_DIR"
python3 "$SCRIPT_DIR/capture_environment.py" --gem5-root "$GEM5_ROOT" \
  --output "$OUTPUT_DIR/environment_complete.json"
python3 "$SCRIPT_DIR/audit_tp2_results.py" --results "$OUTPUT_DIR" \
  --repetitions "${REPETITIONS:-3}"
echo "Resultados e evidencias: $OUTPUT_DIR"
