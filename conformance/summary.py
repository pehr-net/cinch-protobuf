#!/usr/bin/env python3
"""Summarise a conformance_test_runner log: its closing count, and the failing tests
grouped by level (Required, Recommended) and message syntax.

    summary.py RUNNER_LOG [REQUESTS [RESULT]]

With REQUESTS, the runner's --record_requests file, and a log made with --verbose, it also
prints the cases sent and the cases skipped, by the formats and the syntax each case's name
states. Prints the runner's own summary line, then one line per group, then every failing test
name; the names also go to failures.txt beside the log, the form the runner's
--failure_list reads. RESULT is where the counts go in the form cinch-ports' tally reads
(conformance/result.json), with the commit the cases ran on when PORT_COMMIT names it; it is not
written when the counts by name and the runner's own disagree."""
import collections
import json
import os
import pathlib
import re
import sys
import time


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


SUITE = "protobuf v37.1's conformance_test_runner, its binary cases; the cases in JSON or text format are skipped"


def section(name):
    """Which part of result.json a case counts in."""
    what = formats(name)
    if 'Json' in what:
        return 'JSON in or out'
    if 'TextFormat' in what:
        return 'text format in or out'
    return 'binary in, binary out' if what == 'Protobuf in, Protobuf out' else 'malformed binary refused'


def result(text, requests, failed):
    """The counts as conformance/result.json holds them, a section all skipped by that count alone."""
    sent = [line.split()[0] for line in requests.splitlines() if line.strip()]
    skipped = set(re.findall(r'^SKIPPED, test=(\S+)', text, re.M))
    ran = collections.Counter(section(n) for n in sent if n not in skipped)
    bad = collections.Counter(section(n) for n in sent if n in failed)
    left = collections.Counter(section(n) for n in sent if n in skipped)
    sections = {s: {**({'passed': ran[s] - bad[s], 'total': ran[s]} if ran[s] else {}), **({'skipped': left[s]} if left[s] else {})}
                for s in ('binary in, binary out', 'malformed binary refused', 'JSON in or out', 'text format in or out')}
    passed, total = sum(ran.values()) - sum(bad.values()), sum(ran.values())
    said = re.findall(r'^CONFORMANCE SUITE \w+: (\d+) successes, (\d+) skipped', text, re.M)
    if (passed, sum(left.values())) != (sum(int(a) for a, _ in said), sum(int(b) for _, b in said)):
        sys.exit(f'summary.py: {passed} passed and {sum(left.values())} skipped by name, but the runner says {said}: no result written')
    commit = os.environ.get('PORT_COMMIT')
    return {'suite': SUITE, 'passed': passed, 'total': total, 'date': time.strftime('%Y-%m-%d'),
            **({'port_commit': commit} if commit else {}), 'sections': sections}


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
        requests = pathlib.Path(sys.argv[2]).read_text(errors='replace')
        by_group(text, requests)
    for g, n in sorted(groups.items()):
        print(f'failing {g}: {n}')
    for t in failed:
        print(t)
    if len(sys.argv) > 3:
        pathlib.Path(sys.argv[3]).write_text(json.dumps(result(text, requests, set(failed)), indent=1) + '\n')


if __name__ == '__main__':
    main()
