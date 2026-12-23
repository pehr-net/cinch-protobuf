# protobuf's source at its tag (refused unless the tag still names upstream.json's commit), the
# two sources its CMake build reads, the wheels as binaries, and routes/crates' crates,
# competitors/ among them; each skipped when already present (port.json, step "fetch", in the
# fetch sandbox).
set -e
. steps/env.sh
if [ ! -e "$PROTOBUF_SRC/.fetched" ]; then
  rm -rf "$PROTOBUF_SRC"
  git clone --quiet --depth 1 --branch "$PROTOBUF_TAG" --recurse-submodules --shallow-submodules \
    "$PROTOBUF_REPO" "$PROTOBUF_SRC"
  touch "$PROTOBUF_SRC/.fetched"
fi
git -C "$PROTOBUF_SRC" log -1 --format='protobuf %H %cs'
[ "$(git -C "$PROTOBUF_SRC" rev-parse HEAD)" = "$PROTOBUF_COMMIT" ] || {
  echo "$PROTOBUF_SRC is not upstream.json's commit $PROTOBUF_COMMIT: the tag moved, or the pin did; remove it to fetch again"; exit 1; }
for d in $DEPS; do
  name=${d%%=*} rest=${d#*=}; repo=${rest%@*} tag=${rest##*@}
  [ -e "$DEPS_SRC/$name/.fetched" ] || { rm -rf "$DEPS_SRC/$name"
    git clone --quiet --depth 1 --branch "$tag" "$repo" "$DEPS_SRC/$name" && touch "$DEPS_SRC/$name/.fetched"; }
done
if [ ! -e "$WHEELHOUSE/.fetched" ]; then
  python3 -m venv /tmp/pv && /tmp/pv/bin/pip download --quiet --only-binary=:all: --no-deps -d "$WHEELHOUSE" $WHEELS
  touch "$WHEELHOUSE/.fetched"
fi
ls "$WHEELHOUSE"
need_routes
cargo fetch --locked --quiet --manifest-path routes/crates/Cargo.toml
