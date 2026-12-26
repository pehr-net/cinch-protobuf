# cinch-protobuf

Checks and re-encodes Protocol Buffers messages from a library written in
[Cinch](https://github.com/iand675/cinch) and called from Python or Rust as an ordinary
package. The package carries the compiled library, so calling it needs no Cinch compiler and
no protobuf runtime, and no code is generated for your messages.

Each function takes three byte strings: the message in the binary wire format, the description
of its type, and the type's full name. The description is the file `protoc` writes:

```bash
protoc --include_imports --descriptor_set_out=order.pb order.proto
```

## Python

```python
import cinch_protobuf

order = open("order.pb", "rb").read()
cinch_protobuf.validate(message, order, b"bench.Order")          # None, or raises when it is not one
same = cinch_protobuf.reencode(message, order, b"bench.Order")   # bytes
```

A refusal raises `cinch_protobuf.CinchError`, whose `code` says why.

## Rust

```rust
cinch_protobuf::validate(&message, &order, "bench.Order")?;
let same: Vec<u8> = cinch_protobuf::reencode(&message, &order, "bench.Order")?;
```

The same two functions with the same `code` in `Error`: `validate` gives `Result<(), Error>`,
`reencode` `Result<Vec<u8>, Error>`.

## What each does

- `validate` accepts what a protobuf parser accepts: tags, lengths and varints that end inside
  the input, groups that close, UTF-8 where the description asks for it, and at most 100
  messages and groups nested.
- `reencode` decodes the message and writes it again: fields in number order, repeated numbers
  packed or not as the description says, repeated occurrences of a singular field merged into
  one, and fields the description does not know kept, last. The bytes are not always the ones
  Google's libraries write: they write a map entry's key and value even when they are the
  defaults, and this leaves a default out. Both mean the same.

## Codes

| code | why the call was refused |
| --- | --- |
| 1 | the bytes are not a message of that type |
| 2 | the description holds no file, or is not a descriptor set |
| 3 | the description has no message of that name |

## Limits

The binary format only: no JSON and no text format. Every call reads the description again.
A description is taken as `protoc` wrote it: one damaged part way through may be read as far as
it goes. The built library is for Linux on x86-64.

A long message takes no more stack than a short one: tested to 16 MiB on a stack of 2 MiB, a Rust
thread's. A type description with 60,000 fields in one message and 60,000 values in one enum is read on
that stack too; larger ones are not measured yet.

**Known faults: small inputs that cost far too much** (found by reading on 2026-12-26; the figures are calculated, nothing was timed).

- **A hostile description runs the process out of memory.** Every message and enum is kept with its full name. In 1 MB, a package
  name of 500 KB and 250,000 empty messages ask for more than 100 GB, and when memory runs out the calling program ends. So take
  descriptions only from a source you trust.
- **A hostile message can be slow, even with a description you trust, if its type declares very many fields.** A field whose number is
  above the largest declared below 4096, known or not, is looked for among all the declared fields, one after the other: 1 MB of such
  fields against a type with 60,000 takes some 15 billion steps. Encoding a message whose fields came out of order looks through all its
  values again for each declared field. For types of a few dozen fields the cost is small.

Not affiliated with or endorsed by Google or the Protocol Buffers project.
