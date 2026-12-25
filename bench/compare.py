#!/usr/bin/env python3
"""Run compare.cinch's executable, report each library's median per case, and write the record.

The program times cinch-protobuf, prost and upb in its own process, each around one call per
case and round (compare.cinch): prost and upb through cinch-bindings' routes, as a Rust or
Python program calls this library. This launches it 10 times, the method's independent unit
(cinch-ports portbench/README.md, "Integrity"), drops each launch's first round as warm-up, and
prints every library's median time per case and its ratio to cinch-protobuf's. The libraries must give
the same answer, or the run fails. cinch-flatbuffers' bench/compare.py, adapted.

With --record, it also writes the run's record (cinch-ports' portbench/README.md): the
context and every measured round of every library. bench/record.py is a copy of cinch-ports'
portbench/record.py; cinch-ports' portbench/render.py makes the report and the README's speed
section from the record.

Usage: compare.py COMPARE_EXE VENV [--launches N] [--rounds N] [--record PATH --machine NAME [--host NAME]
                                    --compiler-tree DIR [--patches DIR] [--port-commit C] --opt N --lto KIND]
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
# Separate launches of the program are the method's independent unit (cinch-ports
# portbench/README.md, "Integrity").
LAUNCHES = 10
# Which input each library's read trusts. prost and upb check everything decoding checks, as
# this library's decode does; its view reads the bytes checking only bounds, which prost and
# upb have no counterpart for, so decode/trusted is this library's alone.
INPUTS = {
    "decode/verified": {name: "verified" for name in (OURS, "prost", "upb")},
    "decode/trusted": {OURS: "trusted"},
}


def implementations():
    prost = record.crate_version(HERE.parent / "routes" / "crates" / "Cargo.lock", "prost")
    protobuf = record.dist_version("protobuf")
    # The route's crates build in routes/crates' profile, competitors and prost among them.
    # Python's protobuf is PyPI's wheel, whose build flags we do not know.
    route = record.cargo_profile(HERE.parent / "routes" / "crates" / "Cargo.toml")
    return {
        OURS: {"role": "cinch", "package": OURS, "version": None, "build": {"opt_level": 2, "lto": "thin"}},
        "prost": {"role": "rust", "package": "prost", "version": prost, "build": route,
                  "via": "cinch-bindings' crates route: prost's decode and encode_to_vec by path, structs derived "
                         "with prost's macros (bench/routes.cinch)"},
        "upb": {"role": "python", "package": "protobuf", "version": protobuf,
                "via": "cinch-bindings' pypi route, call by call; the class built at run time from the descriptor "
                       "set (bench/routes.cinch)"},
    }


def launch(exe, env, rounds, n):
    """The measured samples of one launch of the program, numbered `n`, each named as
    portbench's record.py takes them, and the answers each case gave."""
    env = {**env, **({"PORTBENCH_ROUNDS": str(rounds)} if rounds else {})}
    out = subprocess.run([exe], capture_output=True, text=True, check=False, env=env)
    if out.returncode:
        sys.exit(f"{exe} exited {out.returncode}: {out.stderr.strip()[-400:]}\n{out.stdout[-400:]}")
    answers, counts, samples = {}, {}, []
    for line in out.stdout.splitlines():
        case, name, ns, thread, process, cpu0, cpu1, answer = line.split()
        answers.setdefault(case, set()).add(int(answer))
        rnd = counts.get((case, name), 0) - WARMUP
        counts[(case, name)] = rnd + WARMUP + 1
        if rnd >= 0:  # each launch's first round warms up
            samples.append({"case": case, "implementation": name, "round": rnd, "ns": int(ns),
                            "answer": int(answer), "cpu_time": int(thread), "process_cpu_time": int(process),
                            "cpus": (int(cpu0), int(cpu1)), "launch": n})
    wrong = {c: a for c, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the libraries disagree: {wrong}\n{out.stdout}")
    return samples, answers


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("exe")
    ap.add_argument("venv", help="the venv whose site-packages hold the Python runtime")
    ap.add_argument("--record", type=Path, help="write the run's record here")
    ap.add_argument("--machine", help="the VM's name")
    ap.add_argument("--host", help="the physical machine the VM runs on, which the VM cannot see")
    ap.add_argument("--launches", type=int, default=LAUNCHES, help=f"times the program is launched (default {LAUNCHES})")
    ap.add_argument("--rounds", type=int, help="rounds per launch, the warm-up included (default: compare.cinch's 21)")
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
            "portbench's clocks (clocks.rs) around one call: CLOCK_MONOTONIC as real_time, the calling "
            "thread's CPU time as cpu_time, the process's as process_cpu_time",
            port_commit=args.port_commit, host=args.host,
            upstreams=record.upstreams(HERE.parent / "upstream.json"),
            subject="decode and encode a 3 KB Protocol Buffers message (bench.Order)",
            cases={"decode/verified": "decode the 3 KB order 5,000 times, checking the input",
                   "decode/trusted": "decode it 5,000 times, trusting the input (Cinch alone)",
                   "encode": "encode the order 20,000 times"},
            notes="decode: 5,000 reads of bench.Order (about 3 KB: 64 items, 128 packed codes, a "
                  "nested address), each summing the same fields. encode: the order decoded once, "
                  "then encoded 20,000 times; the answer sums the lengths and the last encoding's "
                  "bytes. All three libraries write identical bytes.")
    site = glob.glob(os.path.join(args.venv, "lib", "python3*", "site-packages"))
    # The venv's site-packages reach the route's embedded CPython through PYTHONPATH.
    env = dict(os.environ, PYTHONPATH=site[0] if site else "")
    samples, answers = [], {}
    for n in range(args.launches):
        got, ans = launch(args.exe, env, args.rounds, n)
        samples += got
        for c, a in ans.items():
            answers.setdefault(c, set()).update(a)
    wrong = {c: a for c, a in answers.items() if len(a) != 1}
    if wrong:
        sys.exit(f"the launches disagree: {wrong}")
    print(f"{'case':16} {'library':15} {'median ms':>10} {'x ' + OURS:>17}  answer")
    for case in answers:
        names = dict.fromkeys(s["implementation"] for s in samples if s["case"] == case)
        medians = {n: statistics.median(s["ns"] / 1e6 for s in samples
                                        if s["case"] == case and s["implementation"] == n) for n in names}
        for name, ms in medians.items():
            print(f"{case:16} {name:15} {ms:10.2f} {ms / medians[OURS]:17.2f}  {next(iter(answers[case]))}", flush=True)
    if args.record:
        rounds = 1 + max(s["round"] for s in samples)
        record.write(args.record, ctx, samples, rounds, INPUTS)
        print(f"record: {args.record}", flush=True)


if __name__ == "__main__":
    main()
