#!/usr/bin/env python3
"""Run compare.cinch's executable, report each library's median per case, and write the record.

The program times cinch-protobuf, prost and upb in its own process, each around one call per
case and round (compare.cinch): prost and upb through cinch-bindings' routes, as a Rust or
Python program calls this library, and again through competitors/' hand-written C-ABI shims
(`prost-shim`, `upb-shim`, variants the tally leaves out), to show what the routes cost. This runs it, drops its first round as warm-up, and prints
every library's median time per case and its ratio to cinch-protobuf's. The libraries must give
the same answer, or the run fails. cinch-flatbuffers' bench/compare.py, adapted.

With --record, it also writes the run's record (private-runner's portbench/README.md): the
context and every measured round of every library. bench/record.py is a copy of private-runner's
portbench/record.py; private-runner's portbench/render.py makes the report and the README's speed
section from the record.

Usage: compare.py COMPARE_EXE VENV [--record PATH --machine NAME --compiler-tree DIR [--patches DIR]
                                    [--port-commit C] --opt N --lto KIND]
"""

import argparse
import glob
import os
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # python3 -I leaves the script's own directory off the path
import record  # noqa: E402 - bench/record.py, beside this file

OURS = "cinch-protobuf"
WARMUP = 1
# Which input each library's read trusts. prost and upb check everything decoding checks, as
# this library's decode does; its view reads the bytes checking only bounds, which prost and
# upb have no counterpart for, so decode/trusted is this library's alone.
INPUTS = {
    "decode/verified": {name: "verified" for name in (OURS, "prost", "upb", "prost-shim", "upb-shim")},
    "decode/trusted": {OURS: "trusted"},
}


def implementations():
    prost = record.crate_version(HERE.parent / "routes" / "crates" / "Cargo.lock", "prost")
    protobuf = record.dist_version("protobuf")
    return {
        OURS: {"role": "cinch", "package": OURS, "version": None},
        "prost": {"role": "rust", "package": "prost", "version": prost,
                  "via": "cinch-bindings' crates route: prost's decode and encode_to_vec by path, structs derived "
                         "with prost's macros (bench/routes.cinch)"},
        "upb": {"role": "python", "package": "protobuf", "version": protobuf,
                "via": "cinch-bindings' pypi route, call by call; the class built at run time from the descriptor "
                       "set (bench/routes.cinch)"},
        "prost-shim": {"role": "rust", "package": "prost", "version": prost, "variant": "shim",
                       "via": "competitors' hand-written C ABI (cmp_prost_*), the loop in Rust"},
        "upb-shim": {"role": "python", "package": "protobuf", "version": protobuf, "variant": "shim",
                     "via": "competitors' hand-written C ABI, CPython embedded by pyo3, the loop in Python"},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("exe")
    ap.add_argument("venv", help="the venv whose site-packages hold the Python runtime")
    ap.add_argument("--record", type=Path, help="write the run's record here")
    ap.add_argument("--machine", help="the VM's name")
    ap.add_argument("--compiler-tree", help="the Stage 3 tree compare.cinch was built with")
    ap.add_argument("--patches", help="the directory of patches that tree was built with")
    ap.add_argument("--port-commit", help="the port's commit, as the workstation read it")
    ap.add_argument("--opt", type=int, default=2)
    ap.add_argument("--lto", default="thin")
    args = ap.parse_args()
    if args.record:
        ctx = record.context(
            OURS, args.machine, args.exe, record.compiler(args.compiler_tree, args.patches),
            {"opt": args.opt, "lto": args.lto, "driver": "cinch-project"}, implementations(), WARMUP,
            "the Cinch runtime's monotonic clock (cinch_clock_monotonic_ns) around one call",
            port_commit=args.port_commit,
            upstreams=record.upstreams(HERE.parent / "upstream.json"),
            notes="decode: 20,000 reads of bench.Order (about 3 KB: 64 items, 128 packed codes, a "
                  "nested address), each summing the same fields. encode: the order decoded once, "
                  "then encoded 20,000 times; the answer sums the lengths and the last encoding's "
                  "bytes. All three libraries write identical bytes.")
    site = glob.glob(os.path.join(args.venv, "lib", "python3*", "site-packages"))
    # The venv's site-packages reach both ways to Python: the shims' through
    # CINCH_PROTOBUF_SITE, the route's embedded CPython through PYTHONPATH.
    env = dict(os.environ, CINCH_PROTOBUF_SITE=site[0] if site else "", PYTHONPATH=site[0] if site else "")
    out = subprocess.run([args.exe], capture_output=True, text=True, check=False, env=env)
    if out.returncode:
        sys.exit(f"{args.exe} exited {out.returncode}: {out.stderr.strip()[-400:]}\n{out.stdout[-400:]}")
    times, answers, counts, samples = {}, {}, {}, []
    for line in out.stdout.splitlines():
        case, name, ns, answer = line.split()
        answers.setdefault(case, set()).add(int(answer))
        rnd = counts.get((case, name), 0) - WARMUP
        counts[(case, name)] = rnd + WARMUP + 1
        if rnd >= 0:  # the first round warms up
            times.setdefault(case, {}).setdefault(name, []).append(int(ns) / 1e6)
            samples.append((case, name, rnd, int(ns), int(answer)))
    wrong = {c: a for c, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the libraries disagree: {wrong}\n{out.stdout}")
    print(f"{'case':16} {'library':15} {'median ms':>10} {'x ' + OURS:>17}  answer")
    for case, libraries in times.items():
        medians = {n: statistics.median(t) for n, t in libraries.items()}
        for name, ms in medians.items():
            print(f"{case:16} {name:15} {ms:10.2f} {ms / medians[OURS]:17.2f}  {next(iter(answers[case]))}", flush=True)
    if args.record:
        rounds = max(counts.values()) - WARMUP
        record.write(args.record, ctx, samples, rounds, INPUTS)
        print(f"record: {args.record}", flush=True)


if __name__ == "__main__":
    main()
