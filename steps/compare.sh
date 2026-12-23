# This library against prost and upb in one Stage 3 process (README, "Speed"): compare.cinch
# built at --opt 2 with its routes bridged (competitors/ built into the bridge), then
# bench/compare.py, which writes the run's record to PORT_OUT for the driver to bring back into
# bench/results/ (port.json, step "compare"). Arguments go to compare.py: `--launches N` and
# `--rounds N` make a shorter trial, whose record stays preliminary.
set -eo pipefail
. steps/env.sh
descriptors
need_routes
stage3 compare.cinch 2 --route imports --crates routes/crates 2>&1 | tail -5
"$VENV/bin/python" -I bench/compare.py "$PROGRAMS/compare" "$VENV" --record "$PORT_OUT/record.json" \
  --machine "$PORT_MACHINE" ${PORT_HOST:+--host "$PORT_HOST"} --compiler-tree "$CINCH_STAGE3_TREE" \
  --patches "$CINCH_PATCHES" --port-commit "$PORT_COMMIT" --opt 2 --lto thin "$@"
