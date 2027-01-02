"""Solve one of the three 10-ante games that price a bet-size menu, resumably.

    caffeinate -ims uv run python scripts/minidrawmaha/bet_sizes_run.py --game baseline --out runs/bet-sizes/baseline
    caffeinate -ims uv run python scripts/minidrawmaha/bet_sizes_run.py --game menu-first --out runs/bet-sizes/menu-first
    caffeinate -ims uv run python scripts/minidrawmaha/bet_sizes_run.py --game menu-second --out runs/bet-sizes/menu-second

`baseline`: both seats open for the pot. `menu-first`: seat 0 opens for 25%,
50% or 100% of the pot and seat 1 for the pot. `menu-second`: the other way
round. Every raise is the pot, for both seats, in both rounds, so the seat
without the menu still faces the smaller bets and only cannot make them.

LCFR, the linear average only. Re-running the same command resumes from
`<out>/resume.npz`; Ctrl-C or SIGTERM finishes the iteration and saves. A run
stops at `--target` (10,000,000 iterations unless given) and goes on from
there when re-run with a larger one. A checkpoint is kept at each of `MARKS`;
a menu game's is about 1 GB and the baseline's a third of that.

What is measured, and what counts as a pass, was fixed before any solve in
`docs/notes/bet-sizes-preregistration.md`; `bet_sizes_read.py` grades a
checkpoint and `bet_sizes_compare.py` reads the three games together. The
verdict needs only the two menu games; `baseline` feeds the gain by seat.
"""

import argparse
import json
from pathlib import Path

from drawmaha_solver.minidrawmaha.rules.settings import POT, GameSettings, Sizes
from drawmaha_solver.minidrawmaha.solver.lockstep_run import run_to

STACK_ANTES = 10
# Chips to the ante. A quarter of every pot an opening bet is sized from is a
# whole number of chips at 20; at the sized games' usual 5 a quarter of the
# opening pot is 2.5 chips and is played as 3, and at 10 a quarter of a
# 30-chip pot is 7.5 (`test_bet_sizes.py` holds both). All three games use
# it, so their chips mean the same thing.
ANTE = 20
MENU = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=25, mid_bet_percent=50)
SIZES = {
    "baseline": ((POT, POT), (POT, POT)),
    "menu-first": ((MENU, MENU), (POT, POT)),
    "menu-second": ((POT, POT), (MENU, MENU)),
}

# Checkpoints are kept at these iterations, and each can be read as it lands:
# the guaranteed amount and the ceiling are exact at any of them, so a verdict
# read at one stands. 1-2-5 to ten million, then doubling.
MARKS = (
    100_000, 200_000, 500_000, 1_000_000, 2_000_000, 5_000_000,
    10_000_000, 20_000_000, 40_000_000, 80_000_000,
)
TARGET = 10_000_000


def game(name: str, stack_antes: int = STACK_ANTES) -> GameSettings:
    """One of the three games by name, `stack_antes` deep: 10 is the experiment, a tiny stack the tests'."""
    return GameSettings(ante=ANTE, stack=ANTE * stack_antes, sizes=SIZES[name])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", choices=sorted(SIZES), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=TARGET, help="iterations to stop at; raise it to go on")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--stack-antes", type=int, default=STACK_ANTES)
    parser.add_argument("--save-every", type=float, default=900.0, help="seconds between resume saves")
    args = parser.parse_args()
    run_to(
        args.out,
        settings=game(args.game, args.stack_antes),
        rule="lcfr",
        target=args.target,
        workers=args.workers,
        seed=args.seed,
        averages=(),
        grid=sorted({mark for mark in MARKS if mark <= args.target} | {args.target}),
        save_every_s=args.save_every,
        log=lambda line: print(line if isinstance(line, str) else json.dumps(line), flush=True),
    )


if __name__ == "__main__":
    main()
