# Instructions per call of each library in each case of compare.cinch, counted by callgrind
# (port.json, step "counts"). counts.cinch, built at --opt 2 with compare.cinch's routes, runs
# each case at 200, 400 and 600 calls. A count is the difference between two runs over their 200
# calls, so start-up, Python's import and the one decode before encoding are in none. Two
# differences are printed, and a pair more than 1% apart is marked. Counts do not depend on the
# machine's load, so this needs no timing window; they are not times. Every library must give
# the same answer.
set -eo pipefail
. steps/env.sh
descriptors
need_routes
out="$PORT_CACHE/counts"; rm -rf "$out"; mkdir -p "$out"
rm -f "$PROGRAMS/counts"
stage3 counts.cinch 2 --route imports --crates routes/crates > "$out/build.log" 2>&1 || true
[ -x "$PROGRAMS/counts" ] || { tail -n 12 "$out/build.log"; echo "counts: build failed"; exit 1; }
tail -n 1 "$out/build.log"
echo "stage3 $CINCH_STAGE3"
export PYTHONPATH=$(ls -d "$VENV"/lib/python3*/site-packages) PYTHONHASHSEED=0
count() {  # CASE LIBRARY CALLS: "IR ANSWER"
  local at="$out/$2-$3"
  valgrind --tool=callgrind --callgrind-out-file=/dev/null "$PROGRAMS/counts" "$1" "$2" "$3" > "$at" 2> "$at.vg" \
    || { echo "counts $1 $2 $3 failed:" >&2; tail -n 5 "$at.vg" >&2; return 1; }
  echo "$(sed -n 's/.*I *refs: *//p' "$at.vg" | tr -d ,) $(cat "$at")"
}
for pair in decode/verified:cinch-protobuf decode/verified:prost decode/verified:upb decode/trusted:cinch-protobuf \
            encode:cinch-protobuf encode:prost encode:upb; do
  c=${pair%%:*} l=${pair#*:}
  a=$(count "$c" "$l" 200); b=$(count "$c" "$l" 400); d=$(count "$c" "$l" 600)
  echo "$c $l $a $b $d"
done | python3 -I bench/counts.py
rm -rf "$out"
