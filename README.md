# cinch-protobuf

Protocol Buffers' binary wire format in Cinch: a reader and a writer driven by message
descriptions given as data. A `.proto` is compiled once by `protoc --descriptor_set_out`
into a FileDescriptorSet, and the program reads that set at run time; nothing is generated,
no protoc plugin emits Cinch source. It is one of the Cinch Ports, the first of our three
Cinch projects (cinch-ports' README, "Three projects").

**Status: in development; nothing here is a release.** Built: the binary wire format, read and
written, and two functions callable from Rust and Python (`validate`, `reencode`). Tested: Google's
conformance suite for the binary format, this port's own suite, and 82 cases that give the same
answers from Rust and Python. Proved: every byte access in bounds, no trap on any input, and an end
to every loop; memory use and whole-message round trips are tested or argued, not proved. Not done:
JSON and text format, and speed: it takes about 8 times as long as prost to read and 12 times to write.

**An independent implementation, owned by Pehr Anderson, in deference to the upstream
authors.** It is not affiliated with or endorsed by Google, the Protocol Buffers project or
the Cinch project. Protocol Buffers' encoding specification, `protoc` and the conformance
suite are authoritative: where this library disagrees with them, the bug is ours.

**Long messages, 2026-12-25.** Decoding and encoding take the same stack however many fields a message
has. Tested from Rust and Python on a stack of 2 MiB, a Rust thread's: 16 MiB in each argument of
`validate` and `reencode`, a million bytes of the smallest possible fields, and from Python 8 MiB of
them. Stack is outside the claims proved below, so this rests on those tests.

**Tested limit:** on that stack a type description with 60,000 fields in one message and 60,000 values in one
enum is read and used (1.9 MB of it), and so is one with 60,000 messages, enums or extensions. Reading a description takes
time in step with its size: 60,000 fields, enums, or messages without fields each took 0.5 to 0.7 s, 60,000 messages with an
extension each 1.9 s, and 60,000 messages and enums, each named by a field, 3.2 s (CPU time of a shared machine, 2026-12-25).
A program reads its description once. Larger ones are not measured yet, and a hostile one is another matter:

**Known faults: small inputs that cost far too much** (found by reading on 2026-12-26; the figures are calculated, nothing was timed).

- **A hostile description runs the process out of memory.** Every message and enum is kept with its full name. In 1 MB, a package
  name of 500 KB and 250,000 empty messages ask for more than 100 GB, and when memory runs out the calling program ends. So take
  descriptions only from a source you trust.
- **A hostile message can be slow, even with a description you trust, if its type declares very many fields.** A field whose number is
  above the largest declared below 4096, known or not, is looked for among all the declared fields, one after the other: 1 MB of such
  fields against a type with 60,000 takes some 15 billion steps. Encoding a message whose fields came out of order looks through all its
  values again for each declared field. For types of a few dozen fields the cost is small.

## What works

| Part | State | Checked by |
| --- | --- | --- |
| Wire primitives: varints (up to ten bytes, overlong tags refused), zigzag, fixed32 and fixed64, length-delimited spans, UTF-8 validation | Written | `tests/wire.cinch` (10 tests) and the conformance suite |
| Descriptions as data: FileDescriptorSet to a pool of messages and enums, proto2, proto3 and editions (2023 and the unstable edition) with their features resolved per file, message, field and enum; extensions joined to the message they extend | Written | `tests/schema.cinch` (4 groups) on the conformance suite's own descriptor set |
| Decoding into a message: every scalar kind, strings checked as UTF-8 where the features say so, packed and unpacked repeated fields either way, nested messages, groups, oneofs, closed enums (an undeclared number goes to the unknown fields), unknown fields kept byte for byte, at most 100 messages and groups nested, a range outside the buffer refused | Written | Conformance suite, binary; `tests/message.cinch` (3 groups) for the nesting limit, the range, and a span outside its buffer encoded as empty |
| Encoding a message: presence and default rules, packed or not by the field's features, oneof last-member rule, merging of repeated occurrences of a singular message, unknown fields written back, a message member of a oneof starting empty when it is set again after another member | Written | Conformance suite, binary; `tests/message.cinch` for the oneof set again |
| A view: reading chosen fields straight from the bytes, building nothing | Written | The bench, which requires the same answer as prost and upb |
| JSON and text format | Not yet | The suite's JSON and text cases are answered "skipped" |

**Groups, by rule.** A group the description declares (proto2 `group`, or an editions field
with `message_encoding = DELIMITED`) is decoded and encoded as a message. A group in a field
the description does not know is skipped over, matched start to end, and kept with the other
unknown fields; an unmatched end group, or wire type 6 or 7, fails the parse.

## Proofs

`port.json`'s `proofs` states the parser proof set. Building `proofs/parser-check.cinch` with
Stage 3 checks the wire, view, schema and message modules whole, and `run.py prove` also
requires every program under `proofs/false/` to be refused.

| Property | Stated |
| --- | --- |
| Every byte access in bounds | Yes |
| No trap reachable from any input | Yes; running out of memory or stack is outside it |
| Termination on every input | Yes, by levels of nesting left, then fields left |
| Bounded resources | In part: recursion depth is proved, that messages and unknown groups share one limit of 100 is tested, and memory in proportion to the input is argued, not proved |
| Decode after encode is the identity | In part: proved for each scalar wire type's bytes (`proofs/round-trip-check.cinch`); that the loops apply those steps in order is tested, and so are whole messages |

The rest of the set is excluded, each with its reason in `port.json`. No lemma is assumed.

What the proofs rest on, and what the library can touch or be touched by, is `port.json`'s
`environment` (cinch-ports, "Environment"). A message keeps spans of its input, so a caller lending
memory must leave it unchanged for as long as the message is used.

## Conformance

The `conformance_test_runner` from protobuf v37.1, built on the VM, drives `testee.cinch`
over its pipe protocol, with `--enforce_recommended --maximum_edition 2023` and an empty
failure list, so every case it sends counts:

| Suite | Passed | Skipped | Failed |
| --- | --- | --- | --- |
| Binary and JSON (proto2, proto3, editions 2023 and unstable) | 2866 | 2924 | 0 |
| Text format | 0 | 909 | 0 |

The runner has two suites and always runs both. This library reads and writes the binary format
only, so the testee answers "skipped" to every case that hands it JSON or text format or asks for
one back, and to no other. By the formats each case's name states:

| Suite | Handed in | Asked back | Cases | Passed | Skipped |
| --- | --- | --- | --- | --- | --- |
| Binary and JSON | Binary | Binary | 2075 | 2075 | 0 |
| Binary and JSON | Malformed binary | A parse error | 791 | 791 | 0 |
| Binary and JSON | Binary | JSON | 1246 | 0 | 1246 |
| Binary and JSON | JSON | Binary, JSON or an error | 1678 | 0 | 1678 |
| Text format | Binary | Text format | 16 | 0 | 16 |
| Text format | Text format | Binary, text format or an error | 893 | 0 | 893 |

So every binary case the runner sends passes, in proto2, proto3 and editions alike, up to edition
2023 and the unstable one. The text format suite shows nothing about this library. The counts are from 2026-12-25,
Stage 3 `--opt 2` on plain Cinch (`conformance/result.json`); `--opt 0` gave the same totals on
2026-12-23, before the encoder was rewritten.

`run.py conformance` prints the runner's summary, with the cases sent and skipped by format and
syntax, and brings its full report (4.5 MB) back to `scratch/conformance/runner.txt`.

## Speed

One process times every library and requires the same answer from each, so the bench is also
a differential test (cinch-flatbuffers' README, "Working here", gives the pattern). Each call
is timed by portbench's clocks (wall, thread CPU and process CPU time,
`competitors/src/clocks.rs`). A record follows cinch-ports' method `portbench/1` (its
portbench/README.md, "Integrity"): 10 launches of the program, each of 21 rounds with one
warm-up:

```
run.py compare
```

`--launches N` and `--rounds N` make a shorter trial, whose record stays preliminary.

The message is `bench.Order` (`bench/bench.proto`): 64 items of three tags each, one tag not
ASCII, 128 packed signed codes (some negative, so ten-byte varints), a nested address, a
double and a bool. Three cases, each round running every library in turn:

- **decode/verified**: 5,000 reads, each summing the same fields. This library decodes into
  a message first, UTF-8 included, as prost and upb do ("What each library checks", below).
- **decode/trusted**: the same reads, this library's straight from the bytes through
  `protobuf/view`, checking only that each load is in bounds: a read of input already
  verified. prost and upb have no such read, so the case is this library's alone and has no
  ratio.
- **encode**: the order decoded once, then encoded 20,000 times. Every library writes the
  same bytes.

**What each library checks** was read in its source, prost 0.14.6 and protobuf v37.1, and is listed in
`bench/checks.json`. **The checks are not all equal:**

- **Reading:** all three check that lengths stay within the input, varints of at most ten bytes, field number 0, wire
  types, how groups end, nesting of at most 100 levels, and UTF-8 in every string. prost alone refuses a varint
  beyond 64 bits, and a known field that comes with another wire type, which this library and upb keep as an unknown
  field. This library and upb refuse a tag longer than five bytes, which prost reads. None of the three checks
  required fields while reading.
- **Unknown fields:** this library and upb keep them, and prost drops them. The timed message has none.
- **Writing:** prost checks nothing. This library checks that each string lies within the buffer that holds it, and the
  nesting depth. upb checks required fields, of which this message has none, and the depth. None checks UTF-8 again.

These differences can't be switched off in prost or upb, and the time they account for has not been measured.

The program calls prost and upb the way a Rust or Python program calls this library: through
cinch-bindings' `crates` and `pypi` routes (`bench/routes.cinch`, `routes/crates`). prost 0.14.6
is called by path (`<Order as prost::Message>::decode`, `encode_to_vec`), with structs derived
by prost's macros in `competitors/`. Python's `protobuf` (the upb backend, checked at start) is
called call by call: its message class built from the same descriptor set, then each field read
as a Python program reads it, so every field access is one crossing of the route. The route
builds upb's class inside each of its timed calls, a fraction of a millisecond, because Stage 3
refuses the binding that would keep it across calls.

The record of 2026-12-23T1527 also timed both libraries through hand-written C-ABI shims, as
variants: prost cost about the same either way, and upb's field-by-field read through the route
about three times the shim's, which looped inside Python.

The newest run, rendered from the newest record in `bench/results/` by
`uv run ../cinch-ports/portbench/render.py .` after `run.py compare`
(cinch-ports' portbench/README.md says what a record holds and how the intervals and tests
are computed):

It times this library as it stands, on upstream's Cinch without patches, with nothing else running on the
machine. Reading takes about 8 times prost's time and writing about 12 times.

The report lists what each library checks under every record. The three records of 2026-12-23 timed an older encoder
of this library, which didn't check string bounds yet.

<!-- portbench:begin -->
<!-- DO NOT CHANGE - Autogenerated by portbench render.py. Edit the records in bench/results/ (by a bench run) instead. -->

2026-12-25 on chatg: chatg, 12 cores (Intel(R) Core(TM) Ultra X7 358H, microcode 0x11a), a KVM guest on girdwood, kernel 7.0.0-56-generic, load 0.4, 0.7, 1.4 at the start; Cinch Stage 3 at upstream `dd48b4847` (2026-12-24), unpatched; `--opt 2`, LTO thin. Milliseconds, the median of 10 launches' medians, each over 20 rounds after a warm-up; the chart shows every round and each median's 95% interval. Every implementation gave the same answer. The full report, with every run so far: [bench/report/](bench/report/README.md).

![cinch-protobuf against prost: from 7.9x slower (decode/verified) to 12x slower (encode) (time per call, lower is faster): decode and encode a 3 KB Protocol Buffers message (bench.Order) · protobuf/compare/2026-12-25T1030-chatg](bench/report/2026-12-25T1030-chatg.svg)

Each round is a faint dot and each median a large one with its 95% interval; the axis is logarithmic.

**decode and encode a 3 KB Protocol Buffers message (bench.Order), `protobuf/compare/2026-12-25T1030-chatg`: time per call in milliseconds, and Cinch's time over each other's.** Cinch is faster than prost in 0 of 2 cases and slower in 2; faster than upb in 0 of 2 cases and slower in 2. A time is the median of 10 launches' medians, each over 20 rounds; a ratio is each launch's median of its rounds paired, then the median over launches, and below 1 Cinch is faster.

| case: what it times | cinch-protobuf, ms per call | prost, ms per call | Cinch / prost, time ratio, below 1 = Cinch faster | upb, ms per call | Cinch / upb, time ratio, below 1 = Cinch faster |
|---|---|---|---|---|---|
| decode the 3 KB order many times, checking the input (decode/verified) | 470 | 59.9 | 7.86 | 291 | 1.62 |
| decode it as many times, trusting the input (Cinch alone) (decode/trusted) | 585 |  |  |  |  |
| encode the order many times (encode) | 494 | 40.7 | 12.1 | 61.3 | 8.07 |

Every difference is significant at p < 0.05 (Wilcoxon's signed-rank test on the paired ratios, and the 95% interval lies beyond 1 by more than 5%, the spread between separate runs).

Not like for like: prost checks varints within 64 bits and a known field's wire type, which Cinch does not, and Cinch checks tags of at most five bytes, which prost does not (in decode/verified); Cinch checks string bounds and nesting depth, which prost does not (in encode); upb checks required fields, which Cinch does not, and Cinch checks string bounds, which upb does not (in encode).

What each checks of its input:

- `decode/verified`, cinch-protobuf: lengths, varints of at most ten bytes, field number 0, wire types, group ends, nesting depth, UTF-8, tags of at most five bytes (read in the source, protobuf/message.cinch, view.cinch and wire.cinch at 3e8e4fbd1: decode)
- `decode/verified`, prost: lengths, varints of at most ten bytes, field number 0, wire types, group ends, nesting depth, UTF-8, varints within 64 bits, a known field's wire type (read in the source, prost 0.14.6, src/message.rs (merge), src/encoding.rs and src/encoding/varint.rs)
- `decode/verified`, upb: lengths, varints of at most ten bytes, field number 0, wire types, group ends, nesting depth, UTF-8, tags of at most five bytes (read in the source, protobuf v37.1 (Python's protobuf 7.37.1), python/message.c (MergeFromString), upb/wire/decode.c, reader.c and internal/reader.h)
- `decode/trusted`, cinch-protobuf: lengths, varints of at most ten bytes, field number 0, wire types, group ends, nesting depth, tags of at most five bytes (read in the source, protobuf/view.cinch and wire.cinch at 3e8e4fbd1, as bench/order.cinch's view-answer calls them)
- `encode`, cinch-protobuf: string bounds, nesting depth (read in the source, protobuf/message.cinch at 3e8e4fbd1: encode)
- `encode`, prost: nothing (read in the source, prost 0.14.6, src/message.rs (encode_to_vec) and src/encoding.rs)
- `encode`, upb: required fields, nesting depth (read in the source, protobuf v37.1 (Python's protobuf 7.37.1), python/message.c (SerializeToString) and upb/wire/internal/encoder.c)
<!-- portbench:end -->

### Instructions per call

`run.py counts` runs each library alone on the same cases under callgrind. Each figure is the
difference between two runs over the 200 calls between them, so start-up is in none; two such
differences agreed to the instruction. Counts are not times: they leave out cache misses and
how many instructions the processor runs at once.

On upstream's Cinch, `dd48b4847`, unchanged:

| Case | cinch-protobuf | prost | upb, from Python | Cinch / prost | Cinch / upb |
| --- | --- | --- | --- | --- | --- |
| decode/verified | 2,268,485 | 237,352 | 1,106,876 | 9.56 | 2.05 |
| decode/trusted | 2,460,128 | | | | |
| encode | 575,645 | 54,437 | 70,050 | 10.57 | 8.22 |

With two of our patches, 0011 and the first form of 0074 (shared compiler key `d411d2552b5769e5`),
and this library as it was before its oneof fix, so not to be compared line by line with the
table above:

| Case | cinch-protobuf | prost | upb, from Python | Cinch / prost | Cinch / upb |
| --- | --- | --- | --- | --- | --- |
| decode/verified | 1,646,651 | 237,344 | 1,104,804 | 6.94 | 1.49 |
| decode/trusted | 1,179,449 | | | | |
| encode | 467,400 | 54,422 | 70,043 | 8.59 | 6.67 |

The first table is from 2026-12-25 and the second from 2026-12-24, both on a 12-core Intel VM, prost 0.14.6, protobuf 7.37.1, `--opt 2`. 0074 is being corrected for 32-bit
targets, and the second table is run again when it settles. The decode rows of both were counted before
the decoder's stack was bounded for long messages, so they don't describe the decoder timed above. upb's decode includes the
Python calls that read each field. On unchanged Cinch the trusted decode costs more than the
verified one, which has not been looked into.

### Where the time goes

By callgrind over `profile.cinch`, 200 of each workload, before the counts above and before the
encoder was rewritten: about a third in
freeing values as their counts reach zero, a fifth in reference count changes, 8% in varint
reads. A decoded message is a list of values, one cons cell and one boxed value per field
occurrence; prost decodes into a struct whose fields are already laid out. Narrowing that gap
means a decoded form that allocates per message rather than per value, not a compiler
flag; that work waits to be ranked against the other ports'. Friction 55 and 56 are the two things in
Cinch that stand in its way.

## Working here

- **Cinch never runs on the workstation.** `port.json` names the files that go to the machine
  set aside for Cinch and the steps run there, each a script of this repository's in `steps/`,
  run in the shipped tree inside a sandbox (build: no network; fetch: no private network, and
  it runs nothing it downloads). A porting driver, `run.py`, ships the tree and runs a step
  through the runner its user configures; each script reads the places it needs (`$PORT_SRC`,
  `$PORT_CACHE`, `$CINCH_PROJECT`, ...) from its environment, and `steps/env.sh` says where
  protobuf's source, its build and the venv live among them.

  ```
  run.py fetch              # protobuf v37.1, abseil, jsoncpp, wheels, crates: once
  run.py tools              # protoc, the conformance runner, the Python venv
  run.py test               # descriptors, then the test suite (main.cinch)
  run.py test -- 0          # the same, unoptimised
  run.py conformance        # the conformance suite against testee.cinch; its report into scratch/conformance/
  run.py compare            # the speed table (a timing step)
  run.py profile            # callgrind over profile.cinch
  run.py counts             # instructions per call beside prost and upb
  ```

- **The compiler of record is Stage 3 at upstream's `dd48b4847`, unchanged**, the `$CINCH_STAGE3` and
  `$CINCH_PROJECT` the runner gives: the tests, conformance, proofs and packages all ran on it.
- **Descriptions come from protoc, at run time.** `conformance/descriptors.py` runs protoc
  over the suite's protos and `bench/*.proto` into `gen/*.pb`; the programs read those
  files. A new message needs a `.proto`, never Cinch source written for it.
- **protobuf v37 has no submodules**: abseil and jsoncpp are fetched beside it, and CMake is given them
  as `FETCHCONTENT_SOURCE_DIR_*` with fetching disconnected.
- **Every pin carries its licence** (`upstream.json`, `steps/env.sh`, `competitors/Cargo.toml`).
- **Upstream changes are tracked in `upstream-ledger.json`**: `watch.py .` (cinch-ports) appends each
  new commit to what we follow, and `watch.py . --check` finds a credit or a decision missing.

## Friction met

Numbers are the friction log's (cinch-patch-series, friction.md), which holds each with its evidence.

- 13: `own` is a reserved word, so it cannot name a binding, and the error does not say so.
- 37: a name with a digit after a hyphen (`t-300`) is refused.
- 38: a `case` inside a `let` gets one of two layout messages, and neither names the binding.
  Extracting a helper is the way out.
- 39: Stage 3 resolves the standard library from a pinned, older copy, whose `data/string` has no
  `string/from-bytes-range`. A copy and then `string/from-bytes` works.
- 47 and 48: `compare.cinch` holds prost's and upb's messages through cinch-bindings' routes, where a
  continuation the program writes could not take a `Held` (47, not reproduced on Cinch at
  `078988572`), and a `let` of one can fail to compile (48).
- 55 and 56: the decoder has no growable array it can build cheaply, and returning two values
  allocates, so it keeps its position in a heap cell ("Where the time goes", above).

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
| `upstream.json`, `upstream-ledger.json` | The pins, and what upstream has that this library has not taken |
| `cinch-protobuf.cinch`, `package.toml`, `docs/package-readme.md` | What Rust and Python call, and the package's description; its cases are `conformance/routes/`, written by `conformance/route-cases.py` |
| `port.json`, `steps/` | What ships to the machine set aside for Cinch, and the steps run there |

## Licence

Apache-2.0 (`LICENSE`, `NOTICE`).

## Feature coverage

<!-- coverage:begin -->
Counted by feature, so roughly, against what Google's protobuf 7.37.1 for Python offers, and the Rust crate prost 0.14.6: 71 public features, of which 68 are planned here.

| | of all features | of the planned ones |
|---|---|---|
| Code | 57% (41 of 71) | 60% (41 of 68) |
| Tests | 46% (33 of 71) | 48% (33 of 68) |
| Proved in bounds | 56% (40 of 71) | 58% (40 of 68) |
| Proved never to trap | 56% (40 of 71) | 58% (40 of 68) |
| Proved to end | 56% (40 of 71) | 58% (40 of 68) |
| Proved right | 0% (0 of 71) | 0% (0 of 68) |

Code: we have it, for a program in Cinch; what Rust and Python can call is said elsewhere on this page. Tests: its answers were compared with the reference or an official test set. The three proofs of safety are counted apart: in bounds (every read and write by index stays inside its buffer), never to trap (running out of memory or stack is not counted as one), and always to end. All three hold of 56% (40 of 71), which is the one figure the results page gives. Proved right: that it gives the right answer is proved. A proof is of the port's own code: what that calls in the standard library is outside it, unless the claim says otherwise. A function with no read by index, or nothing that can trap, is ticked only where a claim covers it, and a type or a constant has nothing to prove and is not. Computed from the committed list and results, never typed in.

**Not written yet:** `Python: SerializeToString with deterministic order of maps`, `prost: encoded_len; Python: ByteSize`, `prost: encode_length_delimited, decode_length_delimited and merge_length_delimited; Python: proto.serialize_length_prefixed and parse_length_prefixed`, `prost: DecodeError, what was wrong and in which field`, `prost: Name, a type's full name and URL`, `Python: reading a field by its name`, `Python: an absent field gives its default`, `Python: ClearField and ClearExtension`, `Python: WhichOneof`, `Python: ListFields`, `Python: IsInitialized, required fields all present`, `Python: DiscardUnknownFields`, `Python: the other Find functions of DescriptorPool: files, enums, fields, extensions, oneofs`, `Python: descriptors: names of enum values, JSON names, defaults and options`, `Python: descriptors: services and methods`, `Python: descriptors: CopyToProto`, `JSON: writing (MessageToJson, MessageToDict)`, `JSON: reading (Parse, ParseDict)`, `JSON: the forms of the well-known types`, `Text format: writing (MessageToString, MessageToBytes)`, `Text format: reading (Parse, Merge)`, `Any: Pack, Unpack, Is and TypeName`, `Timestamp and Duration: conversions`, `FieldMask: union, intersection and merging by a mask`, `Struct and ListValue: as plain values`.

**Partly written, and counted as not written:**

- `MessageSet encoding`: its items are kept as unknown fields and written back, not read as the messages they hold
- `Descriptions: edition 2024 and later`: the defaults of 2023 are used, and no released edition after it has been tried

**Left out on purpose:**

- `prost: structs written by its build step; Python: generated modules`: nothing here writes source code: a description is read when the program runs
- `Python: CopyFrom and SetInParent`: a message here is a value, which nothing changes in place
- `Python: message_factory, reflection, symbol_database and proto_builder`: they make and keep Python classes; a message here needs none
<!-- coverage:end -->
