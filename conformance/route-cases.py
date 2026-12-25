#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["protobuf==7.37.1"]
# ///
"""Write the route cases of cinch-protobuf.cinch: conformance/routes/, its files and cases.json.

    uv run conformance/route-cases.py

Google's protobuf package for Python (upb), at the version the benches compare with, judges
every case: a message it parses must validate here and encode to the bytes it encodes; one it
refuses must be refused with code 1. Nothing here asks this library. A case this script and upb
disagree on stops it.

One difference from upb is on purpose. upb writes a map entry's key and value even when they are the
defaults; this library leaves a default out, as it does in any other message without field presence.
Both forms mean the same and this one is shorter. Those cases give their bytes by hand (`ours`), worked
out from that rule, and upb must read them as the same message.
"""
import hashlib
import json
from pathlib import Path

from google.protobuf import descriptor_pb2, descriptor_pool, message, message_factory
from google.protobuf.internal import api_implementation

OUT = Path(__file__).resolve().parent / 'routes'
F = descriptor_pb2.FieldDescriptorProto


def field(name, number, kind, label=F.LABEL_OPTIONAL, of=None, **more):
    return F(name=name, number=number, type=kind, label=label, type_name=of, **more)


def order_set():
    """bench/bench.proto's messages, as protoc describes them."""
    rep = F.LABEL_REPEATED
    f = descriptor_pb2.FileDescriptorProto(name='bench.proto', package='bench', syntax='proto3')
    f.message_type.add(name='Address').field.extend(field(n, i, F.TYPE_STRING) for i, n in enumerate(('street', 'city', 'zip'), 1))
    f.message_type.add(name='Item').field.extend([
        field('sku', 1, F.TYPE_STRING), field('quantity', 2, F.TYPE_INT32), field('price_micros', 3, F.TYPE_INT64),
        field('tags', 4, F.TYPE_STRING, rep)])
    f.message_type.add(name='Order').field.extend([
        field('id', 1, F.TYPE_UINT64), field('customer', 2, F.TYPE_STRING), field('items', 3, F.TYPE_MESSAGE, rep, '.bench.Item'),
        field('codes', 4, F.TYPE_INT32, rep), field('total', 5, F.TYPE_DOUBLE), field('paid', 6, F.TYPE_BOOL),
        field('ship_to', 7, F.TYPE_MESSAGE, of='.bench.Address')])
    return descriptor_pb2.FileDescriptorSet(file=[f])


def tree_set():
    """A proto2 file: a message nesting itself, a group, a oneof, a closed enum and zigzag numbers."""
    f = descriptor_pb2.FileDescriptorProto(name='tree.proto', package='routes')
    colour = f.enum_type.add(name='Colour')
    colour.value.add(name='RED', number=1)
    colour.value.add(name='BLUE', number=5)
    node = f.message_type.add(name='Node')
    node.nested_type.add(name='Pair').field.extend([field('left', 1, F.TYPE_SINT32), field('right', 2, F.TYPE_SINT64)])
    node.oneof_decl.add(name='label')
    node.field.extend([
        field('child', 1, F.TYPE_MESSAGE, of='.routes.Node'), field('pair', 2, F.TYPE_GROUP, of='.routes.Node.Pair'),
        field('colours', 3, F.TYPE_ENUM, F.LABEL_REPEATED, '.routes.Colour'),
        field('word', 4, F.TYPE_STRING, oneof_index=0), field('number', 5, F.TYPE_FIXED32, oneof_index=0)])
    return descriptor_pb2.FileDescriptorSet(file=[f])


def choice_set():
    """A proto3 file: a oneof of messages, and a map."""
    f = descriptor_pb2.FileDescriptorProto(name='choice.proto', package='routes', syntax='proto3')
    f.message_type.add(name='Point').field.extend([field('x', 1, F.TYPE_INT32), field('y', 2, F.TYPE_INT32)])
    choice = f.message_type.add(name='Choice')
    entry = choice.nested_type.add(name='CountsEntry')
    entry.options.map_entry = True
    entry.field.extend([field('key', 1, F.TYPE_STRING), field('value', 2, F.TYPE_INT32)])
    choice.oneof_decl.add(name='which')
    choice.field.extend([
        field('point', 1, F.TYPE_MESSAGE, of='.routes.Point', oneof_index=0), field('word', 2, F.TYPE_STRING, oneof_index=0),
        field('counts', 3, F.TYPE_MESSAGE, F.LABEL_REPEATED, '.routes.Choice.CountsEntry')])
    return descriptor_pb2.FileDescriptorSet(file=[f])


def wide_set(many):
    """A message with `many` fields, declared highest number first, a closed enum of as many values, and `Pick`,
    which holds one of each: what a schema reader that keeps stack for each declaration cannot hold. The fields are
    proto3 bools, a byte each and no presence, since upb holds a message in 64 KB."""
    wide = descriptor_pb2.FileDescriptorProto(name='wide.proto', package='routes', syntax='proto3')
    numbers = [n for n in range(1, many + 1001) if not 19000 <= n < 20000]   # those are protobuf's own
    wide.message_type.add(name='Wide').field.extend(field(f'f{n}', n, F.TYPE_BOOL) for n in reversed(numbers))
    f = descriptor_pb2.FileDescriptorProto(name='pick.proto', package='routes', dependency=['wide.proto'])
    f.enum_type.add(name='E').value.extend(descriptor_pb2.EnumValueDescriptorProto(name=f'V{i}', number=i) for i in range(many))
    f.message_type.add(name='Pick').field.extend([field('e', 1, F.TYPE_ENUM, of='.routes.E'), field('wide', 2, F.TYPE_MESSAGE, of='.routes.Wide')])
    return descriptor_pb2.FileDescriptorSet(file=[wide, f])


def types_set(many):
    """`many` empty messages, `many` enums of one value, and `Pick`, which holds the last of each."""
    f = descriptor_pb2.FileDescriptorProto(name='types.proto', package='routes', syntax='proto3')
    f.message_type.extend(descriptor_pb2.DescriptorProto(name=f'M{i}') for i in range(many))
    f.enum_type.extend(descriptor_pb2.EnumDescriptorProto(
        name=f'E{i}', value=[descriptor_pb2.EnumValueDescriptorProto(name=f'Z{i}', number=0)]) for i in range(many))
    f.message_type.add(name='Pick').field.extend([
        field('e', 1, F.TYPE_ENUM, of=f'.routes.E{many - 1}'), field('m', 2, F.TYPE_MESSAGE, of=f'.routes.M{many - 1}')])
    return descriptor_pb2.FileDescriptorSet(file=[f])


def extended_set(many):
    """`Base`, of one field, and `many` extensions of it, numbered from 20000."""
    f = descriptor_pb2.FileDescriptorProto(name='extended.proto', package='routes')
    base = f.message_type.add(name='Base')
    base.field.append(field('own', 1, F.TYPE_INT32))
    base.extension_range.add(start=20000, end=20000 + many)
    for i in range(many):
        x = field(f'x{i}', 20000 + i, F.TYPE_INT32)
        x.extendee = '.routes.Base'
        f.extension.append(x)
    return descriptor_pb2.FileDescriptorSet(file=[f])


NAMES = 'Bb', 'B', 'a', 'BA', 'A', 'Ba', 'AA'


def names_set():
    """Messages whose names begin alike, declared in no order, a nested `N` in each, extensions of them all in turn,
    and `Pick`, which holds one of each. Message i alone declares the numbers i + 1 (its own), 100 + i and 120 - i
    (extensions), so what is written back says which message each name led to."""
    f = descriptor_pb2.FileDescriptorProto(name='names.proto', package='routes')
    pick = f.message_type.add(name='Pick')
    for i, name in enumerate(NAMES):
        m = f.message_type.add(name=name)
        m.field.append(field('own', i + 1, F.TYPE_INT32))
        m.extension_range.add(start=100, end=121)
        m.nested_type.add(name='N').field.append(field('own', i + 11, F.TYPE_INT32))
        pick.field.extend([field(f'm{i}', i + 1, F.TYPE_MESSAGE, of=f'.routes.{name}'),
                           field(f'n{i}', i + 11, F.TYPE_MESSAGE, of=f'.routes.{name}.N')])
    for number in (lambda i: 120 - i, lambda i: 100 + i):
        for i, name in enumerate(NAMES):
            x = field(f'x{number(i)}', number(i), F.TYPE_INT32)
            x.extendee = f'.routes.{name}'
            f.extension.append(x)
    return descriptor_pb2.FileDescriptorSet(file=[f])


def varint(n):
    out = b''
    while n > 127:
        out, n = out + bytes([n & 127 | 128]), n >> 7
    return out + bytes([n])


def nested(depth):
    """`depth` Nodes, one inside the next, below the outermost."""
    b = b''
    for _ in range(depth):
        b = b'\x0a' + varint(len(b)) + b
    return b


class Cases:
    def __init__(self):
        self.cases = []
        self.pools = {}

    def describe(self, name, described):
        pool = descriptor_pool.DescriptorPool()
        for f in described.file:
            pool.Add(f)
        self.pools[name] = pool
        (OUT / name).write_bytes(described.SerializeToString(deterministic=True))

    def add(self, name, export, data, described, kind, answer):
        file = f'{name}.bin'
        (OUT / file).write_bytes(data)
        self.cases.append({'name': f'{export}/{name}', 'export': export, 'args': [{'file': file}, {'file': described}, {'hex': kind.encode().hex()}], **answer})

    def judged(self, name, data, described, kind, good, ours=None):
        """Both exports on `data`, which upb must parse exactly when `good`; `ours`, where the bytes differ from upb's."""
        m = message_factory.GetMessageClass(self.pools[described].FindMessageTypeByName(kind))()
        try:
            m.ParseFromString(data)
            out = m.SerializeToString(deterministic=True)
        except message.DecodeError:
            out = None
        if (out is not None) != good:
            raise SystemExit(f'{name}: upb {"parses" if out is not None else "refuses"} it')
        if ours is not None:
            if ours == out or type(m).FromString(ours) != m:
                raise SystemExit(f'{name}: the bytes given are upb\'s own, or another message')
            out = ours
        answers = {'validate': {'accepted': True}}
        if out is not None:
            answers['reencode'] = {'output_len': len(out), 'output_sha256': hashlib.sha256(out).hexdigest()}
        for export in ('validate', 'reencode'):
            self.add(name, export, data, described, kind, {'error': 1} if out is None else answers[export])


def main():
    if api_implementation.Type() != 'upb':
        raise SystemExit(f'protobuf runs on {api_implementation.Type()}, not upb')
    OUT.mkdir(exist_ok=True)
    for old in OUT.iterdir():
        if old.name != 'result.json':
            old.unlink()
    c = Cases()
    c.describe('order.pb', order_set())
    c.describe('tree.pb', tree_set())
    c.describe('choice.pb', choice_set())
    many_declared = 60_000
    c.describe('wide.pb', wide_set(many_declared))
    c.describe('types.pb', types_set(many_declared))
    c.describe('extended.pb', extended_set(many_declared))
    c.describe('names.pb', names_set())
    order, node = ('order.pb', 'bench.Order'), ('tree.pb', 'routes.Node')
    choice = 'choice.pb', 'routes.Choice'

    full = message_factory.GetMessageClass(c.pools['order.pb'].FindMessageTypeByName('bench.Order'))(
        id=2**63 + 7, customer='Zoë', codes=[1, -1, 300], total=12.5, paid=True,
        items=[{'sku': f'S{i}', 'quantity': i, 'price_micros': -i, 'tags': ['a', 'été']} for i in range(40)],
        ship_to={'street': '1 Main', 'city': 'Göteborg', 'zip': '411'}).SerializeToString(deterministic=True)
    c.judged('order', full, *order, good=True)
    c.judged('empty', b'', *order, good=True)
    c.judged('out-of-order', b'\x30\x01' + b'\x12\x02Al' + b'\x08\x05', *order, good=True)
    c.judged('numbers-unpacked', b'\x20\x01\x20\x96\x01', *order, good=True)
    c.judged('last-value-wins', b'\x08\x05\x08\x09', *order, good=True)
    c.judged('address-in-two-parts', b'\x3a\x03\x0a\x01A\x3a\x03\x12\x01B', *order, good=True)
    c.judged('default-written', b'\x08\x00\x30\x00', *order, good=True)
    c.judged('unknown-field-kept', b'\x92\x03\x02hi\x08\x05', *order, good=True)
    c.judged('group', b'\x13\x08\x03\x10\x04\x14', *node, good=True)
    c.judged('oneof-last-member', b'\x22\x01x\x2d\x07\x00\x00\x00', *node, good=True)
    c.judged('enum-undeclared', b'\x18\x05\x18\x09\x18\x01', *node, good=True)
    c.judged('nested-100', nested(100), *node, good=True)

    c.judged('oneof-message-in-two-parts', b'\x0a\x02\x08\x01\x0a\x02\x10\x02', *choice, good=True)
    c.judged('oneof-message-after-another-member', b'\x0a\x02\x08\x01\x12\x01x\x0a\x02\x10\x02', *choice, good=True)
    c.judged('map-entry', b'\x1a\x05\x0a\x01a\x10\x07', *choice, good=True)
    c.judged('map-value-default-written', b'\x1a\x05\x0a\x01a\x10\x00', *choice, good=True, ours=b'\x1a\x03\x0a\x01a')
    c.judged('map-value-absent', b'\x1a\x03\x0a\x01a', *choice, good=True, ours=b'\x1a\x03\x0a\x01a')
    c.judged('map-entry-empty', b'\x1a\x00', *choice, good=True, ours=b'\x1a\x00')

    many = 500_000   # fields of two bytes: what a decoder that keeps stack for each field cannot hold
    c.judged('many-smallest-fields', b'\x08\x01' * many, *order, good=True)
    c.judged('many-unknown-fields', b'\x78\x00' * many, *order, good=True)
    c.judged('many-smallest-messages', b'\x1a\x00' * many, *order, good=True)
    inner = b'\x78\x00' * many
    c.judged('many-fields-merged', (b'\x3a' + varint(len(inner)) + inner) * 2, *order, good=True)
    c.judged('many-parts-of-one-message', b'\x3a\x03\x0a\x01A' * 200_000, *order, good=True)
    last = varint((many_declared + 1000) << 3) + b'\x01'
    for name, value in (('last-of-many-declared', many_declared - 1), ('past-many-declared', many_declared)):
        c.judged(name, b'\x08' + varint(value) + b'\x12' + varint(len(last)) + last, 'wide.pb', 'routes.Pick', good=True)
    c.judged('last-of-many-types', b'\x08\x05\x12\x00', 'types.pb', 'routes.Pick', good=True)
    c.judged('last-of-many-extensions', varint((20000 + many_declared - 1) << 3) + b'\x07\x08\x01', 'extended.pb', 'routes.Base', good=True)
    # In each message known fields go first, by number (upb writes extensions last number first), then the rest as they came.
    sent, everything = [*range(120, 99, -1), *range(20, 0, -1)], lambda ns: b''.join(varint(n << 3) + b'\x01' for n in ns)
    known = {i + 1: [i + 1, 100 + i, 120 - i] for i in range(len(NAMES))} | {i + 11: [i + 11] for i in range(len(NAMES))}
    inside = lambda n, body: varint(n << 3 | 2) + varint(len(body)) + body
    c.judged('names-alike', b''.join(inside(n, everything(sent)) for n in known), 'names.pb', 'routes.Pick', good=True,
             ours=b''.join(inside(n, everything(ks + [x for x in sent if x not in ks])) for n, ks in known.items()))
    c.judged('many-fields-cut-short', b'\x08\x01' * many + b'\x08', *order, good=False)

    c.judged('nested-101', nested(101), *node, good=False)
    c.judged('cut-short', full[:-1], *order, good=False)
    c.judged('length-past-end', b'\x12\x05Al', *order, good=False)
    c.judged('not-utf8', b'\x12\x02\xc3\x28', *order, good=False)
    c.judged('varint-eleven-bytes', b'\x08' + b'\xff' * 10 + b'\x01', *order, good=False)
    c.judged('field-number-zero', b'\x00\x01', *order, good=False)
    c.judged('wire-type-seven', b'\x0f\x01', *order, good=False)
    c.judged('group-not-closed', b'\x13\x08\x03', *node, good=False)
    c.judged('group-closed-by-another', b'\x13\x08\x03\x1c', *node, good=False)

    (OUT / 'empty.pb').write_bytes(b'')
    (OUT / 'not-a-set.pb').write_bytes(b'\xff' * 12)
    for export in ('validate', 'reencode'):
        c.add('description-empty', export, b'\x08\x05', 'empty.pb', 'bench.Order', {'error': 2})
        c.add('description-not-a-set', export, b'\x08\x05', 'not-a-set.pb', 'bench.Order', {'error': 2})
        c.add('type-unknown', export, b'\x08\x05', 'order.pb', 'bench.Nobody', {'error': 3})
    note = ('DO NOT CHANGE - Autogenerated by conformance/route-cases.py. Edit it instead. Route cases for cinch-protobuf.cinch, '
            "run from Rust and Python alike by the kit's exports step (cinch-ports README, m11). The arguments are the message, "
            "its descriptor set and its type's name in hex; Google's Python package (upb) judged each answer, and an error is the code "
            "the module's header gives.")
    rows = ',\n'.join('  ' + json.dumps(x) for x in c.cases)
    (OUT / 'cases.json').write_text(f'{{\n "_": {json.dumps(note)},\n "cases": [\n{rows}\n ]\n}}\n')
    print(f'{len(c.cases)} cases')


if __name__ == '__main__':
    main()
