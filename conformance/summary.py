#!/usr/bin/env python3
"""Summarise a conformance_test_runner log: its closing count, and the failing tests
grouped by level (Required, Recommended) and message syntax.

    summary.py RUNNER_LOG

Prints the runner's own summary line, then one line per group, then every failing test
name; the names also go to failures.txt beside the log, the form the runner's
--failure_list reads."""
import collections
import pathlib
import re
import sys


def main():
    log = pathlib.Path(sys.argv[1])
    text = log.read_text(errors='replace')
    failed = sorted(set(re.findall(r'^ERROR, test=([^:,\s]+)', text, re.M)))
    (log.parent / 'failures.txt').write_text(''.join(f'{t}\n' for t in failed))
    for line in text.splitlines():
        if line.startswith('CONFORMANCE SUITE') or 'successes' in line:
            print(line.strip())
    groups = collections.Counter('.'.join(t.split('.')[:2]) for t in failed)
    for g, n in sorted(groups.items()):
        print(f'failing {g}: {n}')
    for t in failed:
        print(t)


if __name__ == '__main__':
    main()
