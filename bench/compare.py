#!/usr/bin/env python3
"""Run compare.cinch's executable and report each library's median per workload.

The program times cinch-protobuf, prost and upb in its own process, each around one call per
workload and round (compare.cinch). This runs it, drops its first round as warm-up, and prints
every library's median time per workload and its ratio to the first library listed for that
workload (this library's). The libraries must give the same answer, or the run fails.
cinch-flatbuffers' bench/compare.py, adapted.

Reconnaissance: one machine, one message (bench.Order, about 3 KB).

Usage: compare.py COMPARE_EXE VENV
"""

import glob
import os
import statistics
import subprocess
import sys


def main():
    exe, venv = sys.argv[1], sys.argv[2]
    site = glob.glob(os.path.join(venv, 'lib', 'python3*', 'site-packages'))
    env = dict(os.environ, CINCH_PROTOBUF_SITE=site[0] if site else '')
    out = subprocess.run([exe], capture_output=True, text=True, check=False, env=env)
    if out.returncode:
        sys.exit(f"{exe} exited {out.returncode}: {out.stderr.strip()[-400:]}\n{out.stdout[-400:]}")
    times, answers, seen, first = {}, {}, set(), {}
    for line in out.stdout.splitlines():
        workload, name, ns, answer = line.split()
        answers.setdefault(workload, set()).add(int(answer))
        first.setdefault(workload, name)
        if (workload, name) in seen:  # the first round warms up
            times.setdefault(workload, {}).setdefault(name, []).append(int(ns) / 1e6)
        seen.add((workload, name))
    wrong = {w: a for w, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the libraries disagree: {wrong}\n{out.stdout}")
    print(f"{'workload':9} {'library':15} {'median ms':>10} {'ratio':>8}  answer")
    for workload, libraries in times.items():
        medians = {n: statistics.median(t) for n, t in libraries.items()}
        base = medians[first[workload]]
        for name, ms in medians.items():
            print(f"{workload:9} {name:15} {ms:10.2f} {ms / base:8.2f}  {next(iter(answers[workload]))}", flush=True)


if __name__ == "__main__":
    main()
