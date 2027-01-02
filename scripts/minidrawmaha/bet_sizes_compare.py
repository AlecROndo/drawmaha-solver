"""What the bet-size menu is worth: the three games' readings side by side, and the verdict.

    uv run python scripts/minidrawmaha/bet_sizes_compare.py \
        runs/bet-sizes/baseline/iter-001600000.reading.json \
        runs/bet-sizes/menu-first/iter-001600000.reading.json \
        runs/bet-sizes/menu-second/iter-001600000.reading.json \
        --out runs/bet-sizes/comparison.json

Takes the three files `bet_sizes_read.py` wrote, in any order (each says
which seat had the menu), and prints the comparison; `--out` also writes it.
Every amount is in antes per hand.

- **worth of the menu**: the menu seat's result averaged over `menu-first`
  and `menu-second`, so the player with the menu sits in each seat half the
  time. Pot against pot averages exactly 0 over the two seats (what one seat
  wins the other loses), so this average is the gain over a player who can
  only bet the pot. It is a range: from the average of the two guaranteed
  amounts to the average of the two ceilings. The true worth is inside it,
  and is never below 0, since a seat with the menu may always bet the pot;
  the range's lower end can be below 0 while the solves are still rough.
- **gain by seat**: the menu seat's result less the same seat's result in
  `baseline`. Both games carry solver error, so the range runs from (menu
  guaranteed − baseline ceiling) to (menu ceiling − baseline guaranteed).

The verdict uses the pass marks fixed before any solve in
`docs/notes/bet-sizes-preregistration.md`: the menu is worth having if the
average guaranteed is at least `PASS_MARK`, not worth it at this stack if the
average ceiling is below it, and otherwise undecided, which means train
longer.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

# Antes per hand. Fixed in the brief before any solve (Alec, 2027-01-02); see the note.
PASS_MARK = 0.01
GAME_OF_MENU = {(): "baseline", (0,): "menu-first", (1,): "menu-second"}
# The seat that has the menu in each menu game, as a reading names it.
MENU_SEAT = {"menu-first": "seat0", "menu-second": "seat1"}
WORTH_IT, NOT_WORTH_IT, UNDECIDED = "worth having", "not worth it at this stack", "undecided: train longer"


def by_game(readings: list[dict]) -> dict[str, dict]:
    """The three readings keyed `baseline`, `menu-first`, `menu-second`, by which seat had the menu.

    Refuses anything but one of each, and games that differ in anything
    but who has the menu: the ante, the stack, any seat's full bet or raise
    size (the first ten ints of a settings record), or the menu's own sizes
    between the two menu games. A difference of two readings would
    otherwise mix that other change into the menu's effect.
    """
    wanted = sorted(GAME_OF_MENU.values())
    games: dict[str, dict] = {}
    for reading in readings:
        name = GAME_OF_MENU.get(tuple(reading["menu_seats"]))
        if name is None:
            raise ValueError(f"need one reading each of {wanted}; menu seats {reading['menu_seats']} is none of them")
        if name in games:
            raise ValueError(f"need one reading each of {wanted}; got {name} twice")
        games[name] = reading
    if len(games) != len(GAME_OF_MENU):
        raise ValueError(f"need one reading each of {wanted}, got {sorted(games)}")
    if len({tuple(reading["record"][:10]) for reading in games.values()}) != 1:
        raise ValueError("the three readings differ in the ante, the stack or a full bet or raise size")
    menus = [
        [games[name]["size_percent"][f"{seat}_round{index}"] for index in (1, 2)]
        for name, seat in MENU_SEAT.items()
    ]
    if menus[0] != menus[1]:
        raise ValueError(f"the two menu games do not have the same menu: {menus[0]} and {menus[1]}")
    return games


def verdict(guaranteed: float, ceiling: float) -> str:
    """The pre-registered ruling on a worth known only to lie from `guaranteed` to `ceiling`, antes per hand."""
    if guaranteed >= PASS_MARK:
        return WORTH_IT
    if ceiling < PASS_MARK:
        return NOT_WORTH_IT
    return UNDECIDED


def compare(readings: list[dict]) -> dict:
    """The worth of the menu as a range, each seat's gain over the baseline as a range, and the verdict.

    In: the three readings. Out: plain numbers in antes per hand. A range is
    `[low, high]`: the value the solve cannot rule out from below and from
    above, both exact for the strategies graded. `iterations` says how far
    each game was trained: the verdict stands whatever they are, but a gain
    by seat is as loose as the rougher of its two games.
    """
    games = by_game(readings)
    base = games["baseline"]
    menu = {name: games[name][seat] for name, seat in MENU_SEAT.items()}
    guaranteed = sum(seat["guaranteed_antes"] for seat in menu.values()) / 2
    ceiling = sum(seat["ceiling_antes"] for seat in menu.values()) / 2
    return {
        "pass_mark_antes": PASS_MARK,
        "verdict": verdict(guaranteed, ceiling),
        "worth_of_menu_antes": [guaranteed, ceiling],
        "iterations": {name: reading["iteration"] for name, reading in sorted(games.items())},
        "gain_by_seat_antes": {
            name: [
                menu[name]["guaranteed_antes"] - base[seat]["ceiling_antes"],
                menu[name]["ceiling_antes"] - base[seat]["guaranteed_antes"],
            ]
            for name, seat in MENU_SEAT.items()
        },
        "games": {
            name: {
                "iteration": reading["iteration"],
                "hands_per_seat": reading["hands_per_seat"],
                "exploitability_antes": reading["exploitability_antes"],
                "seat0": reading["seat0"],
                "seat1": reading["seat1"],
                "usage": reading["usage"],
            }
            for name, reading in sorted(games.items())
        },
    }


def main() -> None:
    """Load the three readings, compare, print, and write the comparison if asked."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("readings", type=Path, nargs=3, help="the three .reading.json files, in any order")
    parser.add_argument("--out", type=Path, help="also write the comparison here")
    args = parser.parse_args()
    comparison = compare([json.loads(path.read_text()) for path in args.readings])
    text = json.dumps(comparison, indent=1)
    print(text)
    if args.out:
        args.out.write_text(text + "\n")
        print(f"wrote {args.out.resolve()}")


if __name__ == "__main__":
    main()
