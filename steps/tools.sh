# The venv (from the wheelhouse, offline), then protoc and conformance_test_runner built from
# protobuf's source with CMake and Ninja from that venv (port.json, step "tools").
set -eo pipefail
. steps/env.sh
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --no-index --find-links "$WHEELHOUSE" $WHEELS
export PATH="$VENV/bin:$PATH"
cmake -S "$PROTOBUF_SRC" -B "$PROTOBUF_BUILD" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -Dprotobuf_BUILD_TESTS=OFF -Dprotobuf_BUILD_CONFORMANCE=ON -Dprotobuf_BUILD_SHARED_LIBS=OFF \
  -Dprotobuf_FORCE_FETCH_DEPENDENCIES=ON -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
  -DFETCHCONTENT_SOURCE_DIR_ABSL="$DEPS_SRC/abseil-cpp" -DFETCHCONTENT_SOURCE_DIR_JSONCPP="$DEPS_SRC/jsoncpp" \
  2>&1 | { grep -iE -A5 'error|warn' || true; } | head -40
ninja -C "$PROTOBUF_BUILD" -j 6 protoc conformance_test_runner 2>&1 | tail -3
"$PROTOC" --version; ls -la "$RUNNER"
