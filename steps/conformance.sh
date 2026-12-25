# Build testee.cinch with Stage 3 and run protobuf's conformance_test_runner on it; the runner's
# full report is left in PORT_OUT for the driver to bring back into scratch/conformance/, and
# its summary printed with the cases sent and skipped by format, and its counts in
# conformance/result.json (port.json, step "conformance"). Argument: the optimisation level (2).
set -o pipefail
. steps/env.sh
descriptors
rm -f "$PROGRAMS/testee"
stage3 testee.cinch "${1:-2}" 2>&1 | tail -5
[ -x "$PROGRAMS/testee" ] || { echo "testee: build failed"; exit 1; }
mkdir -p "$PORT_OUT/report"
(cd gen && "$RUNNER" --verbose --record_requests "$PORT_OUT/requests.txt" --enforce_recommended --maximum_edition 2023 \
  --failure_list /dev/null --text_format_failure_list /dev/null \
  --output_dir "$PORT_OUT/report" "$PROGRAMS/testee" > "$PORT_OUT/runner.txt" 2>&1)
python3 -I conformance/summary.py "$PORT_OUT/runner.txt" "$PORT_OUT/requests.txt" "$PORT_OUT/result.json"
