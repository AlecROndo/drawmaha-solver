# Friction at 10M hands: reset period, μ between 3 and 30, a second seed

Follows `2026-11-09-friction-mini-experiment.md`. The 1M-hand runs left four
questions; this plan runs one arm per question to 10M hands per seat and logs
how play moves between grades, so the answer is read from the dynamics as well
as from the exploitability.

## Goal

Done when every arm in `scripts/minidrawmaha/friction_sweep.py` has graded all
sixteen marks to 10M hands, and its dynamics log and its tables at 1M, 5M and
10M are on disk.

## The arms (W = 10)

| Question | Arms (each under CFR+ and LCFR) |
|---|---|
| Does μ = 10's late gain grow, hold or vanish? | μ = 0 and μ = 10, reset 10k, seed 0 |
| Does the reset period matter? | μ = 10 at reset 5k and 20k (half and double) |
| Where does μ turn from helping to hurting? | μ = 3 and μ = 30, reset 10k |
| Is a 2–4% gap bigger than seed noise? | μ = 0 and μ = 10 on seed 1 |

## What the script now records

- Grades: current and average exploitability at 16 marks, 50k to 10M.
- Dynamics every 50k hands: how far the current strategy moved since the last
  line, its gap to the average and to the reference (total variation per row,
  over averaged rows and weighted by strategy-sum mass).
- Drift at every reset: how far play travelled from the reference in one
  period. μ = 0 arms keep a shadow snapshot on the same cadence.
- Tables at 1M, 5M and 10M for row-level analysis.

## Steps

- [x] Failing tests for the readouts, the schedule and the sweep grid
  (`tests/minidrawmaha/test_friction_dynamics.py`), then the code.
- [x] Smoke run: 2k hands with two saves, dynamics and reset lines checked.
- [x] Launch: `caffeinate -i uv run python scripts/minidrawmaha/friction_sweep.py --out runs/friction-10m`
  (2026-12-01; about a day at 16 processes).
- [ ] Commit the grades and dynamics under `figures/rung3/friction_10m/` and the
  findings to the PR body when the runs finish.
