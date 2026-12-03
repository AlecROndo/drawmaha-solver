# Friction at 5M hands: reset period, μ between 3 and 30, a second seed

Follows `2026-11-09-friction-mini-experiment.md`. The 1M-hand runs left four
questions; this plan runs one arm per question to 5M hands per seat and logs
how play moves between grades, so the answer is read from the dynamics as well
as from the exploitability.

## Goal

Done when every arm in `scripts/minidrawmaha/friction_sweep.py` has graded all
eleven marks to 5M hands, and its dynamics log and its tables at 1M and 5M are
on disk. (The plan first ran to 10M on this machine; on 2026-12-01, at 3–4M
hands, it was cut to 5M and moved to Modal, resuming each arm from its 1M table.)

## The arms (W = 10)

| Question | Arms (each under CFR+ and LCFR) |
|---|---|
| Does μ = 10's late gain grow, hold or vanish? | μ = 0 and μ = 10, reset 10k, seed 0 |
| Does the reset period matter? | μ = 10 at reset 5k and 20k (half and double) |
| Where does μ turn from helping to hurting? | μ = 3 and μ = 30, reset 10k |
| Is a 2–4% gap bigger than seed noise? | μ = 0 and μ = 10 on seed 1 |

## What the script now records

- Grades: current and average exploitability at 11 marks, 50k to 5M.
- Dynamics every 50k hands: how far the current strategy moved since the last
  line, its gap to the average and to the reference (total variation per row,
  over averaged rows and weighted by strategy-sum mass).
- Drift at every reset: how far play travelled from the reference in one
  period. μ = 0 arms keep a shadow snapshot on the same cadence.
- Tables at 1M and 5M for row-level analysis, recording the iteration and
  the run's settings so `--resume-from` can check them.

## Steps

- [x] Failing tests for the readouts, the schedule and the sweep grid
  (`tests/minidrawmaha/test_friction_dynamics.py`), then the code.
- [x] Smoke run: 2k hands with two saves, dynamics and reset lines checked.
- [x] Launch: `caffeinate -i uv run python scripts/minidrawmaha/friction_sweep.py --out runs/friction-10m`
  (2026-12-01; about a day at 16 processes).
- [x] Stopped locally at 3–4M (fans); `--resume-from` added and checked to
  continue a run exactly; each arm resumed on Modal from its 1M table:
  `scripts/minidrawmaha/modal_friction.py` (2026-12-01). The local records to
  3–4M stay in `runs/friction-10m` as a cross-check of Modal's 1M–4M segments.
  The 1M tables predate the saved run record, so Modal resumes them with
  `--trust-unrecorded`. Checked before upload, for all sixteen: each arm's 1M
  grade line in `runs/friction-10m/<arm>.jsonl` reads the arm's rule, W = 10, μ,
  reset and seed at iteration 100,000, and every friction table's saved
  reference equals its current strategy (a reset point), while no μ = 0 table
  holds a reference. The tables uploaded are those same files.
- [ ] Commit the grades and dynamics under `figures/rung3/friction_5m/` (stitched:
  local to 1M, Modal past it), naming the writing command in `figures/AGENTS.md`,
  and rewrite the PR title and body from the findings when the runs finish.

## Extension: LCFR to 20M (2026-12-03)

Why: without friction, LCFR's average overtakes its current strategy between 10M and 20M hands
(rung-3 tables, seed 0: average/current 1.22 at 10M, 0.80 at 20M). The 5M sweep ended before that
regime, which is the one friction is designed for. So the eight LCFR arms continue from their 5M
tables to 20M, graded (current and average) at every 1M:

    uv run --with modal modal deploy scripts/minidrawmaha/modal_friction.py
    uv run --with modal modal run scripts/minidrawmaha/modal_friction.py::main --rule lcfr --target 20000000

The CFR+ arms stop at 5M.
