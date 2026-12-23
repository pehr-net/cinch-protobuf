# compare.cinch built and run once (which writes gen/order.bin), then profile.cinch, this
# library alone, under callgrind; its output stays in PORT_CACHE, replaced by the next run, and
# the top of callgrind_annotate is printed (port.json, step "profile").
set -eo pipefail
. steps/env.sh
descriptors
need_routes
cg="$PORT_CACHE/callgrind.out"
stage3 compare.cinch 2 --route imports --crates routes/crates 2>&1 | tail -1
stage3 profile.cinch 2 2>&1 | tail -1
PYTHONPATH=$(ls -d "$VENV"/lib/python3*/site-packages) timeout 20 "$PROGRAMS/compare" > /dev/null || true
valgrind --tool=callgrind --callgrind-out-file="$cg" "$PROGRAMS/profile" 2>&1 | grep refs
callgrind_annotate --inclusive=no "$cg" 2>/dev/null | grep -E '^ *[0-9,]+ ' | head -40
