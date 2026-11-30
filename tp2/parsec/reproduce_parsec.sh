#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_DIR=$(cd -- "$SCRIPT_DIR/../.." && pwd)
PARSEC_ROOT=${PARSEC_ROOT:-$HOME/arq3-parsec}
GEM5_ROOT=${GEM5_ROOT:-$HOME/arq3-gem5-test/gem5-tp2-v24.1.0.3}
OUTPUT_DIR=${OUTPUT_DIR:-$PROJECT_DIR/tp2/resultados/parsec-$(date +%Y%m%d-%H%M%S)}
python3 "$SCRIPT_DIR/prepare_parsec.py" --root "$PARSEC_ROOT" --gem5-root "$GEM5_ROOT"
python3 "$SCRIPT_DIR/check_thread_switch.py" --gem5-root "$GEM5_ROOT" \
  --output-dir "$OUTPUT_DIR/thread_switch_validation"
python3 "$SCRIPT_DIR/validate_native.py" --root "$PARSEC_ROOT" --output-dir "$OUTPUT_DIR/native_validation"
python3 -m venv "$PARSEC_ROOT/validation-venv"
"$PARSEC_ROOT/validation-venv/bin/python" -m pip install -r "$SCRIPT_DIR/requirements-validation.txt"
"$PARSEC_ROOT/validation-venv/bin/python" "$SCRIPT_DIR/validate_gem5.py" --root "$PARSEC_ROOT" \
  --gem5-bin "$GEM5_ROOT/build/X86/gem5.opt" \
  --native-validation "$OUTPUT_DIR/native_validation" --output-dir "$OUTPUT_DIR/gem5_validation"
python3 "$PROJECT_DIR/tp2/gem5/run_tp2_parsec.py" --parsec-root "$PARSEC_ROOT" \
  --gem5-root "$GEM5_ROOT" --native-validation "$OUTPUT_DIR/native_validation" \
  --thread-switch-validation "$OUTPUT_DIR/thread_switch_validation" \
  --gem5-validation "$OUTPUT_DIR/gem5_validation" --output-dir "$OUTPUT_DIR/experiment" \
  --repetitions "${REPETITIONS:-3}" --jobs "${JOBS:-4}" \
  --warmup-insts "${WARMUP_INSTS:-100000}" --roi-insts "${ROI_INSTS:-300000}"
echo "Resultados PARSEC: $OUTPUT_DIR"
