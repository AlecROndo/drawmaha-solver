"""Train one rule's lockstep run on this machine, resumably.

    caffeinate -i uv run python scripts/minidrawmaha/run_lockstep.py lcfr --out runs/lockstep-lcfr

Re-running the same command resumes from `<out>/resume.npz`. Ctrl-C (or
SIGTERM) finishes the iteration and saves. See `lockstep_run` for what is kept.
"""

import argparse
from pathlib import Path

from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.lockstep_run import run_to
from drawmaha_solver.minidrawmaha.solver.regret_rules import RegretRule

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rule", choices=[rule.value for rule in RegretRule])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=10_000_000)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    run_to(args.out, rule=args.rule, target=args.target, workers=args.workers, seed=args.seed, settings=POT_LIMIT_26)

if __name__ == "__main__":
    main()
