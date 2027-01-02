"""Grade one checkpoint of a bet-size game: what each seat is sure of, what it could reach, and which sizes it bets.

    uv run python scripts/minidrawmaha/bet_sizes_read.py runs/bet-sizes/menu-first/iter-001600000.npz

Writes `<checkpoint>.reading.json` beside the checkpoint and prints it.
Everything is exact under the checkpoint's average strategy: no hands are
sampled. Every amount is in antes per hand. The game is read off the file,
so the same command reads `baseline`, `menu-first` and `menu-second`
(`bet_sizes_run.py`); `bet_sizes_compare.py` reads the three together.

For a seat A, with the solved strategies σ_A and σ_B:

- **guaranteed**: what A wins when σ_A is frozen and B plays the exact best
  response to it. It is minus B's best-response value, and no opponent
  holds this σ_A to less.
- **ceiling**: what A wins when σ_B is frozen and A plays the exact best
  response. No strategy of A's wins more against this σ_B.

A's value in the solved game lies between the two. Their gap is both seats'
best-response values added, which is twice the exploitability, since the
exploitability is the average of those two values.

- **usage**: for a seat with a menu, the bets it makes per hand at each
  size, and each size's share of them, over the spots where it had more
  than one size to choose from, in all and by round. Each spot counts as
  often as play reaches it (both seats' play and the deck,
  `gains_by_infoset`'s frequency), as in `bet_menu_read.py`. A size that is
  bet often is not thereby worth anything: only the comparison of whole
  games prices the menu.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from drawmaha_solver.minidrawmaha.exploitability import (
    Profile,
    VectorGame,
    _snapshot,
    _walk,
    gains_by_infoset,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.game import BET_ACTIONS, Action, Dealer
from drawmaha_solver.minidrawmaha.rules.settings import GameSettings, recorded
from drawmaha_solver.minidrawmaha.solver.infoset_table import average_strategy, new_infoset_table
from drawmaha_solver.minidrawmaha.solver.lockstep import load_lockstep, read_lockstep

# `_snapshot` and `_walk` are the meter's own two steps, imported as
# `bet_menu_read.py` does: the table is read once and walked three times,
# where the public functions would each read all of it again. A test holds
# the result against `best_response_value` and `exploitability`.
SEATS = (0, 1)
SIZE_NAME = {Action.SMALL_BET: "small", Action.MID_BET: "mid", Action.POT: "full"}


def menu_seats(settings: GameSettings) -> tuple[int, ...]:
    """The seats of `settings`'s game that may open for more than one size, in either round."""
    return tuple(seat for seat in SEATS if any(size.small_bet_percent for size in settings.sizes[seat]))


def bounds(best: tuple[float, float], settings: GameSettings) -> dict:
    """Each seat's guaranteed and ceiling, and the exploitability, in antes, from the two best-response values.

    `best[seat]` is the most that seat wins per hand against the other's
    frozen strategy, in chips. A seat's ceiling is its own entry and its
    guaranteed is minus the other seat's, so ceiling − guaranteed is the
    same for both seats: `best[0] + best[1]`, twice the exploitability.
    """
    return {
        "exploitability_antes": settings.antes((best[0] + best[1]) / 2),
        **{
            f"seat{seat}": {
                "guaranteed_antes": settings.antes(-best[1 - seat]),
                "ceiling_antes": settings.antes(best[seat]),
            }
            for seat in SEATS
        },
    }


def usage(profile: Profile, sigma: dict[int, np.ndarray], game: VectorGame, *, seat: int) -> dict:
    """How often `seat` bets each size where it has a choice: bets per hand and shares, in all and by round.

    `sigma` is the profile's rows by decision node (`_snapshot`). A spot's
    bets per hand at a size is its reach under both seats' play, key by key,
    times that key's probability of the action. Spots where the seat has one
    bet only (the stack made the sizes the same all-in) are left out: there
    was nothing to choose.
    """
    reached = gains_by_infoset(profile, responder=seat, game=game)
    per_round: dict[int, dict[str, float]] = {}
    for node in game.decisions:
        offered = [action for action in BET_ACTIONS if action in node.actions]
        if node.player != seat or len(offered) < 2:
            continue
        _, frequency = reached[node.index]
        rows = sigma[node.index]
        # `node.public` is (draws, betting), one betting line per round begun: 1 before the draw, 2 after it.
        counts = per_round.setdefault(len(node.public[1]), dict.fromkeys(SIZE_NAME.values(), 0.0))
        for action in offered:
            counts[SIZE_NAME[action]] += float(frequency @ rows[:, node.actions.index(action)])

    def shares(rounds: list[dict[str, float]]) -> dict:
        per_hand = {name: sum(counts[name] for counts in rounds) for name in SIZE_NAME.values()}
        total = sum(per_hand.values())
        return {
            "bets_per_hand": total,
            "per_hand": per_hand,
            "share": {name: count / total if total else None for name, count in per_hand.items()},
        }

    return {
        "all": shares(list(per_round.values())),
        **{f"round{index}": shares([counts]) for index, counts in sorted(per_round.items())},
    }


def read(checkpoint: Path) -> dict:
    """The reading of one lockstep checkpoint: its game, both seats' bounds, and the menu seat's usage.

    Steps:
    1. Load the checkpoint into a table of the game it records.
    2. Both seats' exact best responses, and the profile's own value.
    3. The bets of each seat that has a menu, size by size.
    """
    started = time.perf_counter()

    # Step 1: the checkpoint, in its own game
    with np.load(checkpoint, allow_pickle=False) as saved:
        settings = recorded(saved["settings"] if "settings" in saved.files else None)
    run = read_lockstep(checkpoint)
    table = new_infoset_table(settings, extra_averages=len(run["averages"]))
    load_lockstep(
        checkpoint, table=table, workers=run["workers"], rule=run["rule"],
        averages=run["averages"], deal=Dealer(settings),
    )
    profile = average_strategy(table)
    game = minidrawmaha_game(settings)

    # Step 2: the grade
    sigma = _snapshot(profile, game, seats=SEATS)
    best = (
        _walk(game, sigma, responder=0, respond=True),
        _walk(game, sigma, responder=1, respond=True),
    )
    value = settings.antes(_walk(game, sigma, responder=0, respond=False))

    # Step 3: the sizes bet
    seats = menu_seats(settings)
    reading = {
        "checkpoint": checkpoint.name,
        "settings": str(settings),
        "record": list(settings.record()),
        "stack_antes": settings.antes(settings.stack),
        "menu_seats": list(seats),
        "iteration": run["iteration"],
        "hands_per_seat": run["iteration"] * run["workers"],
        "seed": run["seed"],
        **bounds(best, settings),
        "value_antes": {"seat0": value, "seat1": -value},
        "size_percent": {
            f"seat{seat}_round{index + 1}": {
                "small": size.small_bet_percent, "mid": size.mid_bet_percent, "full": size.bet_percent
            }
            for seat in seats
            for index, size in enumerate(settings.sizes[seat])
        },
        "usage": {f"seat{seat}": usage(profile, sigma, game, seat=seat) for seat in seats},
    }
    reading["seconds"] = round(time.perf_counter() - started, 1)
    return reading


def main() -> None:
    """Read one checkpoint, write its reading beside it and print it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    reading = read(args.checkpoint)
    out = args.checkpoint.with_suffix(".reading.json")
    out.write_text(json.dumps(reading, indent=1) + "\n")
    print(json.dumps(reading, indent=1))
    print(f"wrote {out.resolve()}")


if __name__ == "__main__":
    main()
