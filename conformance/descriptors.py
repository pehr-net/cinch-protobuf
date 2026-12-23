#!/usr/bin/env python3
"""Write the descriptor sets this repository's programs read, with protoc, on the VM.

    descriptors.py PROTOC PROTOBUF_SRC OUT_DIR

- OUT_DIR/conformance.pb: conformance.proto and every message type the conformance suite
  sends (proto2, proto3, their editions forms, edition 2023), from protobuf's source.
- OUT_DIR/bench.pb: bench/*.proto, the messages the benches time.

Each is a FileDescriptorSet with its imports (`--include_imports`): data a program loads at
run time, never code. Run by every step that builds (steps/env.sh, descriptors)."""
import pathlib
import subprocess
import sys

CONFORMANCE = ('conformance/conformance.proto', 'google/protobuf/test_messages_proto2.proto',
               'google/protobuf/test_messages_proto3.proto', 'editions/golden/test_messages_proto2_editions.proto',
               'editions/golden/test_messages_proto3_editions.proto',
               'conformance/test_protos/test_messages_edition2023.proto',
               'conformance/test_protos/test_messages_edition_unstable.proto')


def protoc(exe, includes, files, out):
    args = [exe, '--include_imports', '--experimental_editions', f'--descriptor_set_out={out}', *(f'-I{i}' for i in includes), *files]
    subprocess.run(args, check=True)


def main():
    exe, src, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    protoc(exe, (src / 'src', src), CONFORMANCE, out / 'conformance.pb')
    bench = sorted(pathlib.Path('bench').glob('*.proto'))
    if bench:
        protoc(exe, ('bench', src / 'src'), [p.name for p in bench], out / 'bench.pb')


if __name__ == '__main__':
    main()
