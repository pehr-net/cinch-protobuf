# The test suite, built by Stage 3 and run (port.json, step "test"). First argument: the
# optimisation level, 2 by default; a second names another entry file to build and run instead.
set -o pipefail
. steps/env.sh
descriptors
stage3 "${2:-main.cinch}" "${1:-2}" --run 2>&1 | tail -40
