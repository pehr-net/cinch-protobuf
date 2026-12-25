# Making decode cheaper: a plan

Designed, not built. It ranks what to change in `decode`, with the figure each step rests on.

## Where a decode's instructions go

The bench's 3 KB order, decoded 200 times and dropped, by callgrind on plain Cinch
(`dd48b4847`, `--opt 2`, 2026-12-24): about 2.03 million instructions a decode.

| Part | Share |
| --- | --- |
| Freeing the decoded values (`cinch_drop_slow` and all it calls) | 29% |
| Reading tags and varints (`read-tag`, `read-varint` and all they call) | 26% |
| `parse` itself, without what it calls | 18% |
| The rest: reference counts, making cells, lookups, reversing lists | 27% |

prost decodes the same bytes in 237,344. If freeing cost nothing, this decode would still take
about 1.45 million, six times that. So allocation is the largest single part, but not most of
the gap, and the reading path comes first: it is cheaper to change and changes no type.

## a) The reading path

`read-tag`, `read-varint` and `parse` share a position kept in an 8-byte buffer. Each read loads
it, stores it and is asked afterwards whether it failed: about 1,040 varint reads a decode.

1. `load-le64` joins two 32-bit loads; `bytes/load-le64-at` does it in one, with one bounds check.
2. `parse` loads the position again after each read to learn whether it failed. One load can
   answer both questions.
3. `read-tag` can take a one-byte tag, the usual case, without the general varint path.

No type changes, and the claims on bounds, faults and termination are proved over the same
functions. The encoder's cursor went the same way: with three smaller changes to the encoder's
own code, its instructions fell by almost half.

## b) One cell a value instead of three

A decoded value is a `Cons`, a `Hit` and a `Val`, each its own allocation, each freed on its own.
A list that carries the value in its own cell needs one:

    data Hits
      | End
      | IntAt I64 I64 Hits            -- position, value, the rest
      | SpanAt I64 Bytes I64 I64 Hits
      | MsgAt I64 I64 Hits Hits       -- position, message type, its fields, the rest
      | RawAt Bytes I64 I64 Hits

Two of three cells go, and with them up to about two thirds of the freeing: an estimate, some
19% of a decode, and less than that where the freeing cost is per value and not per cell.
`Val` stays as what `field-last`, `field-values` and `field-fold` hand a caller. `Msg`'s `mhits`
changes type, so a caller that builds a `Msg` by hand changes with it; the library is
unpublished, so now is the time.

The proofs follow the shape: termination is by the list either way. The encoder's walk
(`ordered-size`, `ordered-write`) matches on one cell instead of three, so encode should gain too.

## c) A table instead of a list, only if a) and b) leave a reason

One buffer a decode, holding fixed-size rows (position, two words), a nested message being a run
of rows. Freeing is then one buffer whatever the message holds. It costs more: a message no
longer stands alone, a merge or a hand-built message needs a second form, and each row's meaning
is a convention the types do not check. It is not proposed yet.

## Order, and what decides

Do a), count, then b), count. After each: the test suite, the conformance suite, all eight proof
claims, and the counts beside prost and upb on plain Cinch and on the shared compiler. c) is
reconsidered only if freeing is still the largest part after b).
