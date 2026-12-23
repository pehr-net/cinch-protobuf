# scratch

A run's leavings: test output saved by hand, one-off comparisons, notes from a session.
Everything here but this file is ignored by git and never shipped to the VM
(`infra/conf.py` SHIPPED is an allowlist). Text may stay; anything else is removed when the
activity that wrote it is done.

What lands here:

- `conformance/runner.txt`: the last `infra/run.py --conformance` run's full report from
  protobuf's conformance runner, replaced by the next run. The figures the README quotes are
  in the README itself.
- `friction/`: the smallest programs that show the Cinch friction this repository met, as
  probed on cincha 2026-12-23 (`b1` to `b4`); the evidence went to the Cinch hub's notes.
