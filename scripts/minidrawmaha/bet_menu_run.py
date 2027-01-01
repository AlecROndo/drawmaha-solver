"""Solve the 26-ante game where a seat may open for 50% or 100% of the pot, resumably.

    caffeinate -ims uv run python scripts/minidrawmaha/bet_menu_run.py --out runs/bet-menu/seed0

Every raise is the pot. LCFR, 10 worker processes, the linear average only.
Re-running the same command resumes from `<out>/resume.npz`; Ctrl-C or SIGTERM
finishes the iteration and saves. What is measured, and what counts as a pass,
was fixed before the run in `docs/notes/bet-menu-preregistration.md`.
"""

import argparse
import json
from pathlib import Path

from drawmaha_solver.minidrawmaha.rules.settings import GameSettings, Sizes
from drawmaha_solver.minidrawmaha.solver.lockstep_run import run_to

STACK_ANTES = 26
_SIZE = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=50)
GAME = GameSettings.fifths(stack_antes=STACK_ANTES, sizes=((_SIZE, _SIZE), (_SIZE, _SIZE)))

# The verdict is read at the last two marks; the earlier ones are progress only.
MARKS = (100_000, 300_000, 600_000, 1_200_000, 2_400_000)


def game(stack_antes: int) -> GameSettings:
    """The same menu at another stack: 26 is the experiment, a tiny one the smoke test."""
    return GameSettings.fifths(stack_antes=stack_antes, sizes=GAME.sizes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=MARKS[-1])
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--stack-antes", type=int, default=STACK_ANTES)
    parser.add_argument("--save-every", type=float, default=900.0, help="seconds between resume saves")
    args = parser.parse_args()
    run_to(
        args.out,
        settings=game(args.stack_antes),
        rule="lcfr",
        target=args.target,
        workers=args.workers,
        seed=args.seed,
        averages=(),
        grid=sorted({*MARKS, args.target}),
        save_every_s=args.save_every,
        log=lambda line: print(line if isinstance(line, str) else json.dumps(line), flush=True),
    )


if __name__ == "__main__":
    main()
