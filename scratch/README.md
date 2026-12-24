# scratch

A run's leavings: test output saved by hand, one-off comparisons, notes from a session.
Everything here but this file is ignored by git and never shipped (`port.json`'s `ship` is an
allowlist). Text may stay; anything else is removed when the
activity that wrote it is done.

What lands here:

- `conformance/runner.txt`: the last `run.py conformance` run's full report from
  protobuf's conformance runner, replaced by the next run. The figures the README quotes are
  in the README itself.
- `friction/`: the smallest programs that show the Cinch friction this repository met, as
  probed on cincha 2026-12-23 (`b1` to `b4`); the evidence went to the Cinch hub's notes.
- `phases.sh`: one `run.py --sh` line that counts instructions per phase of profile.cinch
  under callgrind: the whole run, the decoded read and the view read (each by
  `--toggle-collect`), and encode as what is left. Run it as
  `python3 ../cinch-ports/run.py --target girdwood --sh "$(cat scratch/phases.sh)"` after
  `run.py profile` has built the programs; it prints instructions per call.
- `probe/`: the reduced programs behind friction 55 and 56 (cinch-patch-series
  friction.md), `grow*` and `pair*`.
- `p3prove.sh`: the measurements behind cinch-patch-series' 0048, for one `run.py --sh`:
  the shipped field walk and the plain one (the series' `tests/0048/probe/plain.patch`,
  copied to `tests/probe/` first), each built by the main lane's Stage 3 and by a Stage 3
  tree with the series and 0048, with the suite, conformance and per-phase counts.
