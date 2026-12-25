#!/usr/bin/env python3
"""Summarise a conformance_test_runner log: its closing count, and the failing tests
grouped by level (Required, Recommended) and message syntax.

    summary.py RUNNER_LOG [REQUESTS]

With REQUESTS, the runner's --record_requests file, and a log made with --verbose, it also
prints the cases sent and the cases skipped, by the formats and the syntax each case's name
states. Prints the runner's own summary line, then one line per group, then every failing test
name; the names also go to failures.txt beside the log, the form the runner's
--failure_list reads."""
import collections
import pathlib
import re
import sys


def formats(name):
    """What a case hands the testee and asks back, as its name says."""
    named = re.findall(r'(?:^|\.)(Protobuf|Json|TextFormat|Jspb)(Input|Output)(?=\.|$)', name)
    given = next((f for f, way in named if way == 'Input'), 'unnamed')
    asked = next((f for f, way in named if way == 'Output'), None)
    return f'{given} in, ' + (f'{asked} out' if asked else 'no output format named')


def by_group(text, requests):
    """One line per group of cases: sent and skipped."""
    sent = [line.split()[0] for line in requests.splitlines() if line.strip()]
    skipped = re.findall(r'^SKIPPED, test=(\S+)', text, re.M)
    print(f'cases sent {len(sent)}, skipped {len(skipped)}')
    for what, key in (('formats', formats), ('syntax', lambda n: n.split('.')[1])):
        a, b = collections.Counter(map(key, sent)), collections.Counter(map(key, skipped))
        for g in sorted(a | b):
            print(f'{what}: {g}: sent {a[g]}, skipped {b[g]}')


def main():
    log = pathlib.Path(sys.argv[1])
    text = log.read_text(errors='replace')
    failed = sorted(set(re.findall(r'^ERROR, test=([^:,\s]+)', text, re.M)))
    (log.parent / 'failures.txt').write_text(''.join(f'{t}\n' for t in failed))
    for line in text.splitlines():
        if line.startswith('CONFORMANCE SUITE'):
            print(line.strip())
    groups = collections.Counter('.'.join(t.split('.')[:2]) for t in failed)
    if len(sys.argv) > 2:
        by_group(text, pathlib.Path(sys.argv[2]).read_text(errors='replace'))
    for g, n in sorted(groups.items()):
        print(f'failing {g}: {n}')
    for t in failed:
        print(t)


if __name__ == '__main__':
    main()
