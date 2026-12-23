# cinch-protobuf

Protocol Buffers' binary wire format in Cinch: a reader and a writer driven by message
descriptions given as data. A `.proto` is compiled once by `protoc --descriptor_set_out`
into a FileDescriptorSet, and the program reads that set at run time; nothing is generated,
no protoc plugin emits Cinch source. It is one of the Cinch Ports, the first of our three
Cinch projects (cinch-arrow's README, "Three projects").

**An independent implementation, owned by Pehr Anderson, in deference to the upstream
authors.** It is not affiliated with or endorsed by Google, the Protocol Buffers project or
the Cinch project. Protocol Buffers' encoding specification, `protoc` and the conformance
suite are authoritative: where this library disagrees with them, the bug is ours.

## What works

| Part | State | Checked by |
| --- | --- | --- |
| Wire primitives: varints (up to ten bytes, overlong tags refused), zigzag, fixed32 and fixed64, length-delimited spans, UTF-8 validation | Written | `tests/wire.cinch` (9 tests) and the conformance suite |
| Descriptions as data: FileDescriptorSet to a pool of messages and enums, proto2, proto3 and editions (2023 and the unstable edition) with their features resolved per file, message, field and enum; extensions joined to the message they extend | Written | `tests/schema.cinch` (4 groups) on the conformance suite's own descriptor set |
| Decoding into a message: every scalar kind, strings checked as UTF-8 where the features say so, packed and unpacked repeated fields either way, nested messages, groups, oneofs, closed enums (an undeclared number goes to the unknown fields), unknown fields kept byte for byte, depth limit 100 | Written | Conformance suite, binary |
| Encoding a message: presence and default rules, packed or not by the field's features, oneof last-member rule, merging of repeated occurrences of a singular message, unknown fields written back | Written | Conformance suite, binary |
| A view: reading chosen fields straight from the bytes, building nothing | Written | The bench, which requires the same answer as prost and upb |
| JSON and text format | Not yet | The suite's JSON and text cases are answered "skipped" |

**Groups, by rule.** A group the description declares (proto2 `group`, or an editions field
with `message_encoding = DELIMITED`) is decoded and encoded as a message. A group in a field
the description does not know is skipped over, matched start to end, and kept with the other
unknown fields; an unmatched end group, or wire type 6 or 7, fails the parse.

## Conformance

The `conformance_test_runner` from protobuf v37.1, built on the VM, drives `testee.cinch`
over its pipe protocol, with `--enforce_recommended --maximum_edition 2023` and an empty
failure list, so every case it sends counts:

| Suite | Passed | Skipped | Failed |
| --- | --- | --- | --- |
| Binary (proto2, proto3, editions 2023 and unstable) | 2866 | 2924 | 0 |
| Text format | 0 | 909 | 0 |

The skipped cases are those whose input or output is JSON or text format (2026-12-23, Stage 3
`--opt 2` and `--opt 0` both). The runner's own report lands in `scratch/conformance/`.

## Speed

One process times every library on one clock and requires the same answer from each, so the
bench is also a differential test (cinch-flatbuffers' README, "Working here", gives the
pattern). The message is `bench.Order` (`bench/bench.proto`): 64 items of three tags each,
one tag not ASCII, 128 packed signed codes (some negative, so ten-byte varints), a nested
address, a double and a bool. Read: 20,000 passes, each summing the same fields. Write:
20,000 encodings of the same message. Median of 8 rounds, milliseconds:

| Workload | cinch-protobuf | prost | upb (Python) |
| --- | --- | --- | --- |
| Read, verified input (decode, then read) | 2435 | 488 | 636 |
| Read, trusted input (view over the bytes) | 1413 | | |
| Write | 2154 | 76 | 84 |

The same figures in words: a verified read takes 5.0 times prost's time and 3.8 times upb's;
a trusted read 2.9 times prost's; a write 28 times prost's. All three write the same bytes.

*Verified* is a decode that checks everything decoding checks (UTF-8 included) into a
message, then reads the answer from it, as prost and upb read. *Trusted* reads the answer
straight from the bytes through `protobuf/view`, checking only that each load is in bounds:
a read of input that has already been verified. prost and upb have no trusted read.

Machine and flags: VM `cincha.test`, 8 cores of an AMD Ryzen AI 5 340, 2026-12-23. Cinch:
Stage 3 at upstream main `e5cec2255` plus cinch-arrow's patch series (`infra/stage3.py
--patched` there), `cinch-project --opt 2`. prost 0.14.6 in a release build. Python 3.14.4
with `protobuf` 7.37.1 (the upb backend, checked at start), embedded in the same process
through pyo3 0.30.1, its message class built at run time from the same descriptor set.

Where the time goes (callgrind over `profile.cinch`, 200 of each workload): about a third in
freeing values as their counts reach zero, a fifth in reference count changes, 8% in varint
reads. A decoded message is a list of values, one cons cell and one boxed value per field
occurrence; prost decodes into a struct whose fields are already laid out. Narrowing that gap
means a decoded form that allocates per message rather than per value, which is the next
piece of work here, not a compiler flag.

## Working here

- **Cinch runs only on the VM.** `cincha.test`, which cinch-arrow's deploy-tool stack builds and
  owns, contains Cinch, its compiler, protoc, the conformance runner and the competitors.
  `infra/run.py` ships the files `infra/conf.py` names to the VM over ssh and runs each step
  there in the sandboxes cinch-arrow defines: builds with no network, fetches with the
  internet but no private networks.

  ```
  python3 infra/run.py --fetch          # protobuf v37.1, abseil, jsoncpp, wheels, crates: once
  python3 infra/run.py --tools          # protoc, the conformance runner, the Python venv
  python3 infra/run.py                  # descriptors, then the test suite (main.cinch)
  python3 infra/run.py --conformance    # the conformance suite against testee.cinch
  python3 infra/run.py --compare        # the speed table
  python3 infra/run.py --profile        # callgrind over profile.cinch
  python3 infra/run.py --opt-level 0    # any of the above, unoptimised
  ```

- **The compiler of record is Stage 3 at upstream plus cinch-arrow's patch series**, as
  cinch-arrow builds it on the VM (`STAGE3`, `STAGE3_PROJECT` in `infra/conf.py`).
- **Descriptions come from protoc, at run time.** `conformance/descriptors.py` runs protoc
  over the suite's protos and `bench/*.proto` into `gen/*.pb`; the programs read those
  files. A new message needs a `.proto`, never Cinch source written for it.
- **Every pin carries its licence** (`infra/conf.py`, `competitors/Cargo.toml`).

## Friction met

For cinch-arrow's friction log, which this repository does not edit; each is also in the
hand-over note to the session that started this work.

1. `own` is a reserved word, so it cannot name a binding, and the error does not say so.
2. A name with a digit after a hyphen (`t-300`) is not a name.
3. A `case` inside a `let` must indent past the `let`'s column, and the error names a missing
   `in`; extracting a helper is the way out.
4. A discarded `Result` must be bound to a name (`wrote <- file-write ...`); `_ <-` is refused.
5. `string-from-bytes-range` is not in scope on Stage 3; a copy then `string-from-bytes` works.
6. `length` returns `Int`, not `Nat` or `I64`, so a count for `I64` arithmetic needs its own fold.
7. `sort-by` takes a function returning `Ordering`, not `Bool`.
8. `perf` is refused on the VM (`perf_event_paranoid` 4); callgrind works.
9. protobuf v37 has no submodules; abseil and jsoncpp are fetched beside it and handed to
   CMake as `FETCHCONTENT_SOURCE_DIR_*` with fetching disconnected.

## Layout

| Path | What |
| --- | --- |
| `protobuf/wire.cinch` | Byte helpers (copied from cinch-flatbuffers), cursor, varints, fixed, zigzag, UTF-8 |
| `protobuf/view.cinch` | Tags, skipping, reading fields straight from the bytes |
| `protobuf/schema.cinch` | FileDescriptorSet to a pool, with features resolved |
| `protobuf/message.cinch` | Decoding to and encoding from a message |
| `testee.cinch` | The conformance testee |
| `main.cinch`, `tests/` | The test suite |
| `compare.cinch`, `bench/`, `competitors/`, `profile.cinch` | The speed table and its profile |
| `conformance/` | Descriptor sets and the runner's summary |
| `infra/` | Shipping to the VM and running there (`run.py`, `conf.py`) |

## Licence

Apache-2.0 (`LICENSE`, `NOTICE`).
