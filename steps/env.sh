# Sourced by every step: where protobuf's source, its build and the Python runtime live in the
# places the runner gives (PORT_SRC, PORT_CACHE), and the pins that are not upstream.json's.
#
# Protocol Buffers itself, the authority: its repository, tag and commit are upstream.json's
# entry "protobuf" (which also records its licence), read here so they are written once.
read -r PROTOBUF_REPO PROTOBUF_TAG PROTOBUF_COMMIT < <(python3 -I -c '
import json; u = json.load(open("upstream.json"))["upstreams"]["protobuf"]; print(u["repo"], u["tag"], u["commit"])')
PROTOBUF_SRC="$PORT_SRC/protobuf-$PROTOBUF_TAG"
# The two sources protobuf's CMake build would otherwise download while building, at the
# versions its cmake/dependencies.cmake names; a protobuf bump re-reads them. abseil-cpp is
# Apache-2.0, jsoncpp MIT (the conformance runner links it).
DEPS="abseil-cpp=https://github.com/abseil/abseil-cpp.git@20250814.1 jsoncpp=https://github.com/open-source-parsers/jsoncpp.git@1.9.6"
DEPS_SRC="$PORT_SRC/protobuf-deps-$PROTOBUF_TAG"
# Built from them by the `tools` step: protoc and conformance_test_runner, a cache per lane.
PROTOBUF_BUILD="$PORT_CACHE/protobuf-build-$PROTOBUF_TAG"
PROTOC="$PROTOBUF_BUILD/protoc"
RUNNER="$PROTOBUF_BUILD/conformance_test_runner"
# Wheels from PyPI, downloaded as binaries only (nothing of theirs runs at download):
# protobuf, Google's Python runtime on upb, BSD-3-Clause, the library the benches compare
# against; cmake (Apache-2.0 wrapper, CMake BSD-3-Clause) and ninja (Apache-2.0), which build
# protobuf's C++ tools, since the machine's packages may carry neither.
WHEELS="protobuf==7.37.1 cmake==4.5.1 ninja==1.13.2"
WHEELHOUSE="$PORT_SRC/wheels"
VENV="$PORT_CACHE/venv"
# Stage 3's programs: the suite, the conformance testee, compare.cinch, profile.cinch.
PROGRAMS="$PORT_CACHE/programs"

# Build ENTRY with Stage 3 at OPT into PROGRAMS, with any further arguments (--run, the routes).
stage3() {
  local entry=$1 opt=$2; shift 2
  CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
    --out "$PROGRAMS" --opt "$opt" "$@" "$entry"
}

# The descriptor sets the programs read (conformance/descriptors.py), written by the protoc the
# `tools` step built into the tree's gen/: data, never code. Nothing until `tools` has run.
descriptors() {
  mkdir -p gen
  [ ! -x "$PROTOC" ] || "$VENV/bin/python" -I conformance/descriptors.py "$PROTOC" "$PROTOBUF_SRC" gen
}

# The routes' sources, shipped from cinch-bindings as project/ (port.json, sources).
need_routes() {
  [ -d project/route ] || { echo "no route sources under project/ (port.json, sources)" >&2; exit 1; }
}
