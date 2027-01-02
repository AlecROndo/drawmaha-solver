"""Read one checkpoint of the two-bet-size game: how often the small bet is used, and what it is worth.

    uv run python scripts/minidrawmaha/bet_menu_read.py runs/bet-menu/seed0/iter-001200000.npz

Writes `<checkpoint>.reading.json` beside the checkpoint and prints a summary.
Everything is exact under the checkpoint's average strategy: no hands are
sampled. Chips are reported in antes.

- **share**: of the bets made where both sizes were on offer, the part that
  were the small one. Each spot counts as often as play reaches it (both
  seats' play and the deck, `gains_by_infoset`'s frequency), so a corner of the tree the solver never visited (whose row is still an even
  split) carries almost no weight.
- **ban**: what a best responder loses when one of its two sizes is taken
  away and the opponent does not change. The opponent is a real solve with
  real mistakes, so part of a loss is the small bet picking those up: compare
  it with the exploitability printed beside it.
- **swap**: what a seat loses when it keeps its own strategy but puts in the
  pot every time it would have bet small. The other seat keeps its strategy.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from drawmaha_solver.minidrawmaha.exploitability import (
    _snapshot,
    _walk,
    banning,
    gains_by_infoset,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.game import Action, Dealer, line_symbol
from drawmaha_solver.minidrawmaha.rules.settings import recorded
from drawmaha_solver.minidrawmaha.solver.infoset_table import average_strategy, new_infoset_table
from drawmaha_solver.minidrawmaha.solver.lockstep import load_lockstep, read_lockstep

SEATS = (0, 1)
COMMON = 0.01  # a spot reached in at least 1% of hands is listed on its own


def swapped(sigma: dict[int, np.ndarray], game, seat: int) -> dict[int, np.ndarray]:
    """`sigma` with every small bet of `seat` played as the full bet instead; the rest is shared."""
    out = dict(sigma)
    for node in game.decisions:
        if node.player == seat and Action.SMALL_BET in node.actions:
            rows = sigma[node.index].copy()
            small, full = node.actions.index(Action.SMALL_BET), node.actions.index(Action.POT)
            rows[:, full] += rows[:, small]
            rows[:, small] = 0.0
            out[node.index] = rows
    return out


def share(cells: list[dict]) -> dict:
    """Bets per hand and the small bet's part of them, over the spots in `cells`."""
    small, full = sum(c["small"] for c in cells), sum(c["full"] for c in cells)
    return {"bets_per_hand": small + full, "small_share": small / (small + full) if small + full else None}


def main() -> None:
    """Load, grade, count, ban and swap; write the reading."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()

    # Step 1: the checkpoint, in its own game
    with np.load(args.checkpoint, allow_pickle=False) as saved:
        settings = recorded(saved["settings"] if "settings" in saved.files else None)
    if any(size.mid_bet_percent for seat in settings.sizes for size in seat):
        # This reading counts two sizes; a third would be left out of every share.
        raise SystemExit(f"{args.checkpoint} is a game with three bet sizes: read it with bet_sizes_read.py")
    run = read_lockstep(args.checkpoint)
    table = new_infoset_table(settings, extra_averages=len(run["averages"]))
    load_lockstep(
        args.checkpoint, table=table, workers=run["workers"], rule=run["rule"],
        averages=run["averages"], deal=Dealer(settings),
    )
    profile = average_strategy(table)
    game = minidrawmaha_game(settings)

    # Step 2: the grade
    sigma = _snapshot(profile, game, seats=SEATS)
    best = [_walk(game, sigma, responder=seat, respond=True) for seat in SEATS]
    value = _walk(game, sigma, responder=0, respond=False)

    # Step 3: how often each size is bet, spot by spot
    spots = []
    for seat in SEATS:
        reached = gains_by_infoset(profile, responder=seat, game=game)
        for node in game.decisions:
            if node.player != seat or Action.SMALL_BET not in node.actions:
                continue
            _, frequency = reached[node.index]
            rows = sigma[node.index]
            draws, betting = node.public
            spots.append({
                "seat": seat,
                "round": len(betting),
                "line": "|".join(line_symbol(line) for line in betting),
                "draws": [signal.count for signal in draws],
                "reach": float(frequency.sum()),
                "small": float(frequency @ rows[:, node.actions.index(Action.SMALL_BET)]),
                "full": float(frequency @ rows[:, node.actions.index(Action.POT)]),
            })

    # Step 4: what each size is worth
    ban, swap = {}, {}
    for seat in SEATS:
        for name, action in (("small", Action.SMALL_BET), ("full", Action.POT)):
            left = _walk(banning(game, seat=seat, action=action), sigma, responder=seat, respond=True)
            ban[f"seat{seat}_without_{name}"] = settings.antes(best[seat] - left)
        kept = _walk(game, swapped(sigma, game, seat), responder=seat, respond=False)
        own = value if seat == 0 else -value
        swap[f"seat{seat}"] = settings.antes(own - kept)

    reading = {
        "checkpoint": args.checkpoint.name,
        "settings": str(settings),
        "iteration": run["iteration"],
        "hands_per_seat": run["iteration"] * run["workers"],
        "seed": run["seed"],
        "exploitability_antes": settings.antes(sum(best) / 2),
        "value_seat0_antes": settings.antes(value),
        "share": {
            "all": share(spots),
            "flop": share([s for s in spots if s["round"] == 1]),
            "after_draw": share([s for s in spots if s["round"] == 2]),
            **{f"seat{seat}_round{r}": share([s for s in spots if (s["seat"], s["round"]) == (seat, r)])
               for seat in SEATS for r in (1, 2)},
        },
        "ban_loss_antes": ban,
        "swap_loss_antes": swap,
        "common_spots": sorted(
            ({**s, **share([s])} for s in spots if s["reach"] >= COMMON), key=lambda s: -s["bets_per_hand"]
        ),
        "seconds": round(time.perf_counter() - started, 1),
    }
    out = args.checkpoint.with_suffix(".reading.json")
    out.write_text(json.dumps(reading, indent=1) + "\n")
    print(json.dumps({k: v for k, v in reading.items() if k != "common_spots"}, indent=1))
    print(f"wrote {out.resolve()}")


if __name__ == "__main__":
    main()
