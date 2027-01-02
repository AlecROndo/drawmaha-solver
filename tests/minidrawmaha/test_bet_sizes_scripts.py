"""The three scripts that price a bet-size menu: the games they solve, the reading of one, and the comparison.

`bet_sizes_run.py` solves `baseline`, `menu-first` or `menu-second`;
`bet_sizes_read.py` grades one checkpoint into a guaranteed amount, a ceiling
and the sizes bet; `bet_sizes_compare.py` turns three readings into the worth
of the menu and the pre-registered verdict. The arithmetic is held on numbers
worked by hand; the grading is held against the meter's public functions and
against hands played out card by card, on a 3-ante stack where all three
sizes are really offered.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.exploitability import (
    _snapshot,
    best_response_value,
    exploitability,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.cards import DECK
from drawmaha_solver.minidrawmaha.rules.enumeration import private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.game import Action, Dealer, NodeKind, chip_state
from drawmaha_solver.minidrawmaha.rules.settings import POT, GameSettings
from drawmaha_solver.minidrawmaha.solver.infoset_table import average_strategy, new_infoset_table
from drawmaha_solver.minidrawmaha.solver.lockstep import (
    load_lockstep,
    new_lockstep,
    read_lockstep,
    save_lockstep,
    train_lockstep,
)

ROOT = Path(__file__).resolve().parents[2]
X, P, S, M = Action.CHECK_CALL, Action.POT, Action.SMALL_BET, Action.MID_BET
NAME = {S: "small", M: "mid", P: "full"}
FULL_GRADE = pytest.mark.skipif(
    not os.environ.get("MINIDRAWMAHA_FULL_GRADE"),
    reason="walks whole 3-ante games with the exact meter, about eight minutes for the two; set MINIDRAWMAHA_FULL_GRADE=1",
)


def script(name: str):
    """One of the scripts under `scripts/minidrawmaha/`, loaded by path as the tests of scripts do."""
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", ROOT / "scripts/minidrawmaha" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUN, READ, COMPARE = script("bet_sizes_run"), script("bet_sizes_read"), script("bet_sizes_compare")


@pytest.mark.parametrize(
    ("name", "menu", "points", "rows"),
    [("baseline", (), 141, 6_220_050), ("menu-first", (0,), 369, 17_521_470), ("menu-second", (1,), 369, 17_521_470)],
)
def test_the_three_games_are_ten_antes_deep_raise_the_pot_and_give_one_seat_the_menu(name, menu, points, rows):
    game = RUN.game(name)
    assert game.antes(game.stack) == 10 and READ.menu_seats(game) == menu
    for seat in (0, 1):
        for size in game.sizes[seat]:
            assert size.raise_percent == size.bet_percent == 100
            assert (size.small_bet_percent, size.mid_bet_percent) == ((25, 50) if seat in menu else (0, 0))
    tree = public_decision_points(game)
    assert len(tree) == points
    assert sum(len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in tree) == rows
    # Every opening bet is a whole number of chips: nothing is rounded anywhere in the three trees.
    for point in tree:
        if not point.is_draw_decision and not chip_state(point.betting, game).owed_by(point.player):
            assert chip_state(point.betting, game).pot % 4 == 0
    assert RUN.game("baseline") == GameSettings(ante=20, stack=200, sizes=((POT, POT), (POT, POT)))
    assert RUN.game(name, 3).stack == 60


def test_the_bounds_are_the_two_best_responses_read_from_each_seats_side():
    # 30 and 10 chips at a 20-chip ante: seat 0 can win 1.5 against seat 1's strategy, seat 1 0.5 against seat 0's.
    out = READ.bounds((30.0, 10.0), RUN.game("baseline"))
    assert out == {
        "exploitability_antes": 1.0,
        "seat0": {"guaranteed_antes": -0.5, "ceiling_antes": 1.5},
        "seat1": {"guaranteed_antes": -1.5, "ceiling_antes": 0.5},
    }
    for seat in ("seat0", "seat1"):
        assert out[seat]["ceiling_antes"] - out[seat]["guaranteed_antes"] == 2 * out["exploitability_antes"]


def reading(
    menu: tuple[int, ...], seat0: tuple[float, float], *, stack: int = 200, full: int = 100, small: int = 25, iteration: int = 7
) -> dict:
    """A reading as the comparison reads it: seat 0's (guaranteed, ceiling); seat 1's are those negated and swapped."""
    low, high = seat0
    sizes = {"small": small, "mid": 50, "full": 100}
    return {
        "menu_seats": list(menu), "record": [20, stack, *[full] * 8], "iteration": iteration, "hands_per_seat": 10 * iteration,
        "size_percent": {f"seat{seat}_round{index}": sizes for seat in menu for index in (1, 2)},
        "exploitability_antes": (high - low) / 2, "usage": {},
        "seat0": {"guaranteed_antes": low, "ceiling_antes": high},
        "seat1": {"guaranteed_antes": -high, "ceiling_antes": -low},
    }


def test_the_comparison_averages_the_menu_seat_over_both_seats_and_widens_each_seats_gain_by_both_errors():
    # Baseline: seat 0 wins 0.10 to 0.12. With the menu seat 0 wins 0.15 to 0.17; seat 1 with it loses 0.07 to 0.05.
    base = reading((), (0.10, 0.12), iteration=5)
    first, second = reading((0,), (0.15, 0.17), iteration=7), reading((1,), (0.05, 0.07), iteration=9)
    out = COMPARE.compare([second, base, first])
    assert out["worth_of_menu_antes"] == pytest.approx([(0.15 - 0.07) / 2, (0.17 - 0.05) / 2])
    assert out["gain_by_seat_antes"]["menu-first"] == pytest.approx([0.15 - 0.12, 0.17 - 0.10])
    # Seat 1 in the baseline: −0.12 to −0.10. With the menu: −0.07 to −0.05.
    assert out["gain_by_seat_antes"]["menu-second"] == pytest.approx([-0.07 + 0.10, -0.05 + 0.12])
    assert out["verdict"] == COMPARE.WORTH_IT and out["pass_mark_antes"] == 0.01
    assert list(out["games"]) == ["baseline", "menu-first", "menu-second"]
    assert out["iterations"] == {"baseline": 5, "menu-first": 7, "menu-second": 9}


@pytest.mark.parametrize(
    ("guaranteed", "ceiling", "ruling"),
    [
        (0.01, 0.03, "worth having"),
        (0.0, 0.0099, "not worth it at this stack"),
        (0.0099, 0.01, "undecided: train longer"),
        (-0.02, 0.05, "undecided: train longer"),
    ],
)
def test_the_verdict_is_the_three_way_mark_fixed_before_the_run(guaranteed, ceiling, ruling):
    assert COMPARE.verdict(guaranteed, ceiling) == ruling


def test_the_comparison_refuses_a_missing_game_a_repeated_one_and_games_that_differ_in_more_than_the_menu():
    base, first, second = reading((), (0.0, 0.0)), reading((0,), (0.0, 0.0)), reading((1,), (0.0, 0.0))
    assert COMPARE.compare([base, first, second])["verdict"] == COMPARE.NOT_WORTH_IT
    for wrong, why in (
        ([base, first], "got \\['baseline', 'menu-first'\\]"),
        ([base, first, first], "got menu-first twice"),
        ([base, first, reading((0, 1), (0.0, 0.0))], "is none of them"),
    ):
        with pytest.raises(ValueError, match=f"one reading each.*{why}"):
            COMPARE.compare(wrong)
    # The same ante and stack is not enough: a baseline that bets half the pot is another game.
    for other in (reading((1,), (0.0, 0.0), stack=520), reading((), (0.0, 0.0), full=50)):
        with pytest.raises(ValueError, match="differ in the ante, the stack or a full bet or raise size"):
            COMPARE.compare([first, second if other["menu_seats"] == [] else base, other])
    with pytest.raises(ValueError, match="do not have the same menu"):
        COMPARE.compare([base, first, reading((1,), (0.0, 0.0), small=33)])


class Leaning(Mapping):
    """A fixed profile that is not an even split: each row's weights turn with the hand's cards and with the column."""

    def __getitem__(self, key):
        turn = sum(DECK.index(card) for card in key.hole)
        weights = np.array([1.0 + (turn + column) % 3 for column in range(len(key.legal_actions()))])
        return weights / weights.sum()

    def __iter__(self):
        raise NotImplementedError

    def __len__(self):
        raise NotImplementedError


@FULL_GRADE
def test_the_usage_shares_are_what_hands_played_out_card_by_card_show():
    # 3 antes: 40 behind a pot of 40, so a quarter, a half and the pot (the shove) are three different bets.
    settings = RUN.game("menu-second", 3)
    game, profile = minidrawmaha_game(settings), Leaning()
    exact = READ.usage(profile, _snapshot(profile, game, seats=(0, 1)), game, seat=1)

    hands, rng, deal = 20_000, np.random.default_rng(7), Dealer(settings)
    counted = {index: dict.fromkeys(NAME.values(), 0) for index in (1, 2)}
    for _ in range(hands):
        state = deal(rng)
        while state.kind is not NodeKind.TERMINAL:
            if state.kind is NodeKind.CHANCE:
                outcomes = state.chance_outcomes()
                state = state.apply_chance(outcomes[rng.integers(len(outcomes))][0])
                continue
            legal = state.legal_actions()
            action = legal[rng.choice(len(legal), p=profile[state.infoset()])]
            if state.current_player == 1 and len({S, M, P} & set(legal)) > 1 and action in NAME:
                counted[len(state.betting)][NAME[action]] += 1
            state = state.apply(action)

    assert set(exact) == {"all", "round1", "round2"}
    for index, counts in counted.items():
        for name, count in counts.items():
            rate = exact[f"round{index}"]["per_hand"][name]
            # Four standard errors of a count of `hands` yes-or-no trials, and a floor for the rare sizes.
            assert count / hands == pytest.approx(rate, abs=4 * (rate * (1 - rate) / hands) ** 0.5 + 1e-3), (index, name)
    whole = exact["all"]
    assert whole["bets_per_hand"] == pytest.approx(sum(whole["per_hand"].values()))
    assert sum(whole["share"].values()) == pytest.approx(1.0) and min(whole["per_hand"].values()) > 0.01
    assert whole["per_hand"]["small"] == pytest.approx(
        exact["round1"]["per_hand"]["small"] + exact["round2"]["per_hand"]["small"]
    )


def run(script_name: str, *args: object) -> str:
    """Run one of the three scripts as a person would, and return what it printed."""
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/minidrawmaha" / f"{script_name}.py"), *map(str, args)],
        capture_output=True, text=True, check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


@FULL_GRADE
def test_three_tiny_games_are_solved_stopped_resumed_graded_and_compared(tmp_path):
    readings = {}
    for name in ("baseline", "menu-first", "menu-second"):
        out = tmp_path / name
        solve = ("--game", name, "--out", out, "--stack-antes", 3, "--workers", 2)
        assert "from 0 to 20" in run("bet_sizes_run", *solve, "--target", 20)
        assert "from 20 to 40" in run("bet_sizes_run", *solve, "--target", 40)
        assert "already at 40" in run("bet_sizes_run", *solve, "--target", 40)
        checkpoint = out / "iter-000000040.npz"
        assert read_lockstep(checkpoint)["iteration"] == 40
        run("bet_sizes_read", checkpoint)
        readings[name] = json.loads(checkpoint.with_suffix(".reading.json").read_text())

    for name, found in readings.items():
        settings = RUN.game(name, 3)
        assert found["record"] == list(settings.record()) and found["stack_antes"] == 3
        assert (found["iteration"], found["hands_per_seat"]) == (40, 80)
        for seat in ("seat0", "seat1"):
            low, high = found[seat]["guaranteed_antes"], found[seat]["ceiling_antes"]
            assert low <= found["value_antes"][seat] <= high
            assert high - low == pytest.approx(2 * found["exploitability_antes"])
        assert found["exploitability_antes"] > 0
        assert set(found["usage"]) == {f"seat{seat}" for seat in READ.menu_seats(settings)}

    # One game's reading against the meter's public functions, which the reader does not call.
    settings, found = RUN.game("menu-first", 3), readings["menu-first"]
    table = new_infoset_table(settings)
    load_lockstep(tmp_path / "menu-first/iter-000000040.npz", table=table, workers=2, rule="lcfr", averages=(), deal=Dealer(settings))
    profile, game = average_strategy(table), minidrawmaha_game(settings)
    assert found["seat0"]["guaranteed_antes"] == pytest.approx(-best_response_value(profile, responder=1, game=game) / 20)
    assert found["exploitability_antes"] == pytest.approx(exploitability(profile, game=game) / 20)
    used = found["usage"]["seat0"]["all"]
    assert used["bets_per_hand"] > 0 and sum(used["share"].values()) == pytest.approx(1.0)
    assert found["size_percent"]["seat0_round1"] == {"small": 25, "mid": 50, "full": 100}

    paths = [tmp_path / name / "iter-000000040.reading.json" for name in readings]
    printed = run("bet_sizes_compare", *paths, "--out", tmp_path / "comparison.json")
    out = json.loads((tmp_path / "comparison.json").read_text())
    assert out == COMPARE.compare(list(readings.values())) and '"verdict"' in printed
    low, high = out["worth_of_menu_antes"]
    first, second = readings["menu-first"], readings["menu-second"]
    assert high - low == pytest.approx(first["exploitability_antes"] + second["exploitability_antes"])
    # The menu can only help the seat that has it, so the top of the range is never below nothing.
    assert low < high and high > 0
    assert out["verdict"] == COMPARE.verdict(low, high)
    for name, seat in (("menu-first", "seat0"), ("menu-second", "seat1")):
        gain = out["gain_by_seat_antes"][name]
        width = 2 * (readings[name]["exploitability_antes"] + readings["baseline"]["exploitability_antes"])
        assert gain[1] - gain[0] == pytest.approx(width)


@pytest.mark.parametrize("name", ["bet_sizes_run", "bet_sizes_read", "bet_sizes_compare", "bet_menu_run", "bet_menu_read"])
def test_the_bet_size_scripts_and_the_older_bet_menu_scripts_start(name):
    assert "usage" in run(name, "--help")


def test_the_two_size_reader_refuses_a_three_size_game_and_names_the_reader_that_counts_all_three(tmp_path):
    game = RUN.game("menu-first", 3)
    save_lockstep(train_lockstep(new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr"), 2), tmp_path / "resume.npz")
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/minidrawmaha/bet_menu_read.py"), str(tmp_path / "resume.npz")],
        capture_output=True, text=True, check=False,
    )
    assert done.returncode != 0 and "three bet sizes: read it with bet_sizes_read.py" in done.stderr
