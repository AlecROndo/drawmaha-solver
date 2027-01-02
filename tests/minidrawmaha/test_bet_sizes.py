"""A third bet size: one seat may open for 25%, 50% or 100% of the pot while the other opens only for the pot.

The third size is one more action, `MID_BET`, between `SMALL_BET` and `POT`.
These tests hold the chips worked by hand, the order of the legal actions,
which seat is offered what, the table's size against an independent count,
the settings record at its three lengths, the grader's ban, and that a game
with one or two sizes is what it was before the third existed: its tree, its
keys, a short solve and its saved file, compared with the code at #115.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from functools import cache
from itertools import islice
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.exploitability import banning, minidrawmaha_game
from drawmaha_solver.minidrawmaha.rules.cards import DECK
from drawmaha_solver.minidrawmaha.rules.enumeration import private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.features import HEAD_WIDTH, legal_gather, public_features
from drawmaha_solver.minidrawmaha.rules.game import (
    Action,
    Dealer,
    MiniState,
    action_label,
    chip_state,
    line_symbol,
)
from drawmaha_solver.minidrawmaha.rules.settings import POT, POT_LIMIT_26, GameSettings, Sizes, recorded
from drawmaha_solver.minidrawmaha.solver.boost_target import TARGET_WIDTH
from drawmaha_solver.minidrawmaha.solver.lockstep import load_lockstep, new_lockstep, save_lockstep, train_lockstep
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.parallel import ParallelLockstep

X, P, S, M, F = Action.CHECK_CALL, Action.POT, Action.SMALL_BET, Action.MID_BET, Action.FOLD
ROOT = Path(__file__).resolve().parents[2]
# The commit of #115, the last code with two bet sizes and no third.
BEFORE = "2ecd87501e5db812dc516d3950d9316c8d2e70d8"

THREE = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=25, mid_bet_percent=50)
MENU_SEAT = {0: ((THREE, THREE), (POT, POT)), 1: ((POT, POT), (THREE, THREE))}


def three(stack_antes: int, *, seat: int = 0, ante: int = 20) -> GameSettings:
    """`seat` opens for 25, 50 or 100 percent in both rounds, the other seat for the pot; every raise is the pot."""
    return GameSettings(ante=ante, stack=ante * stack_antes, sizes=MENU_SEAT[seat])


FIRST, SECOND = three(10, seat=0), three(10, seat=1)


def root(settings: GameSettings) -> MiniState:
    return MiniState(holes=(DECK[0:3], DECK[3:6]), settings=settings).apply_chance((DECK[6],))


def play(state: MiniState, *actions: Action) -> MiniState:
    for action in actions:
        state = state.apply(action)
    return state


def test_the_chips_of_all_three_bets_and_a_pot_raise_over_each():
    # The pot opens at 40. A quarter is 10, half is 20, the pot is 40.
    assert [chip_state(((bet,),), FIRST).in_round for bet in (S, M, P)] == [(10, 0), (20, 0), (40, 0)]
    # The pot raise: call, then put in the pot as it stands after the call.
    assert chip_state(((S, P),), FIRST).in_round == (10, 10 + 60)
    assert chip_state(((M, P),), FIRST).in_round == (20, 20 + 80)
    assert chip_state(((P, P),), FIRST).in_round == (40, 40 + 120)
    # After the draw the same seat sizes its bets off the pot that round 1 left: 60 after a called quarter.
    drawn = ((S, X), (M,))
    assert (chip_state(drawn, FIRST).pot, chip_state(drawn, FIRST).in_round) == (90, (30, 0))
    assert line_symbol((X, M, P, X)) == "xmpc" and line_symbol((S, F)) == "bf"
    assert action_label(M) == "mid bet" and action_label(X, (M,)) == "call" and action_label(P, (M,)) == "raise"


def test_the_legal_actions_keep_their_order_and_the_new_one_comes_last():
    assert [int(action) for action in (F, X, P, S, M)] == [0, 1, 2, 7, 8]
    assert root(FIRST).legal_actions() == (X, P, S, M)
    for bet in (S, M, P):
        assert play(root(FIRST), bet).legal_actions() == (F, X, P)
    # No ledger of a three-size game is wider than the draw's four throws, which is what a padded regret row
    # assumes: `boost_target.TARGET_WIDTH` is that constant and no longer grows with the betting actions.
    assert TARGET_WIDTH == 4
    for game in (FIRST, SECOND):
        assert max(len(point.actions) for point in public_decision_points(game)) == TARGET_WIDTH


@pytest.mark.parametrize(
    ("ante", "stack", "offered"),
    [
        (20, 200, (X, P, S, M)),
        (20, 55, (X, P, S, M)),  # 35 behind: 10, 20 and the pot cut to 35
        (20, 40, (X, P, S)),  # 20 behind: half the pot is already the shove, so it goes by the pot's name
        (20, 30, (X, P)),  # 10 behind: all three are the same all-in
        (1, 10, (X, P, M)),  # a 2-chip pot: a quarter rounds up to 1 chip, which is half, so it is called half
    ],
)
def test_two_sizes_that_put_in_the_same_chips_are_offered_once_under_the_larger_name(ante, stack, offered):
    game = GameSettings(ante=ante, stack=stack, sizes=MENU_SEAT[0])
    assert root(game).legal_actions() == offered
    for action in {S, M} - set(offered):
        with pytest.raises(ValueError, match="not legal"):
            play(root(game), action)


@pytest.mark.parametrize(("game", "seat"), [(FIRST, 0), (SECOND, 1)])
def test_only_the_chosen_seat_has_the_menu_and_the_other_answers_every_size(game, seat):
    opened = 0
    for point in public_decision_points(game):
        if point.is_draw_decision:
            continue
        chips = chip_state(point.betting, game)
        if chips.owed_by(point.player):
            assert not {S, M} & set(point.actions)
        elif point.player == seat and chips.behind[seat] > chips.pot:
            opened += 1
            assert point.actions == (X, P, S, M)
        elif point.player != seat:
            assert point.actions == (X, P)
    assert opened
    # The seat without a menu is offered fold, call and its one raise against each of the three bets.
    start = root(game) if seat == 0 else play(root(game), X)
    assert [play(start, bet).legal_actions() for bet in (S, M, P)] == [(F, X, P)] * 3
    assert play(start, S).current_player == 1 - seat
    other = root(game) if seat == 1 else play(root(game), X)
    assert other.current_player == 1 - seat and other.legal_actions() == (X, P)
    for bet in (S, M):
        with pytest.raises(ValueError, match="not legal"):
            play(other, bet)


def test_no_opening_bet_of_the_ten_ante_games_is_rounded_on_the_twenty_chip_ante():
    for game in (FIRST, SECOND):
        for point in public_decision_points(game):
            if not point.is_draw_decision and not chip_state(point.betting, game).owed_by(point.player):
                assert chip_state(point.betting, game).pot % 4 == 0, point.betting
    # On a 10-chip ante the same games do round: a quarter of a 30-chip pot is 7.5 and is played as 8.
    assert chip_state(((S, X), (S,)), three(10, ante=10)).in_round == (8, 0)


@pytest.mark.parametrize(
    "sizes",
    [
        {"mid_bet_percent": 50},  # a third size with no second
        {"small_bet_percent": 50, "mid_bet_percent": 50},
        {"small_bet_percent": 50, "mid_bet_percent": 25},
        {"small_bet_percent": 25, "mid_bet_percent": 100},
        {"small_bet_percent": 25, "mid_bet_percent": 50.0},
        {"small_bet_percent": 25, "mid_bet_percent": True},
    ],
)
def test_the_third_size_sits_strictly_between_the_other_two_and_needs_the_second(sizes):
    with pytest.raises((ValueError, TypeError)):
        Sizes(bet_percent=100, raise_percent=100, **sizes)


@cache
def _round(pot: int, behind: int, menus: tuple[tuple[int, ...], tuple[int, ...]]) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Independent count of one round: decision nodes, and the (pot, behind) of each line that closes without a fold.

    `menus[seat]` is the percents that seat may open for. Written from the
    rules in words, with no call into `game.py`.
    """
    nodes, ends = 0, []

    def go(actor, put, pot, checked):
        nonlocal nodes
        nodes += 1
        left, owed = behind - put[actor], put[1 - actor] - put[actor]
        if owed:
            ends.append((pot + owed, left - owed))
        elif checked:
            ends.append((pot, left))
        else:
            go(1 - actor, put, pot, True)
        if left > owed:
            sizes = {pot + owed} if owed else {(percent * pot + 50) // 100 for percent in menus[actor]}
            for add in {owed + min(size, left - owed) for size in sizes}:
                after = list(put)
                after[actor] += add
                go(1 - actor, tuple(after), pot + add, checked)

    go(0, (0, 0), pot, False)
    return nodes, tuple(ends)


@pytest.mark.parametrize(
    ("game", "menus", "points"),
    [
        (three(10, seat=0), ((25, 50, 100), (100,)), 369),
        (three(10, seat=1), ((100,), (25, 50, 100)), 369),
        (GameSettings.pot_limit(ante=20, stack=200), ((100,), (100,)), 141),
    ],
)
def test_the_tree_is_the_size_an_independent_count_gives(game, menus, points):
    first, ends = _round(2 * game.ante, game.stack - game.ante, menus)
    second = sum(_round(pot, left, menus)[0] for pot, left in ends if left)
    tree = public_decision_points(game)
    assert len(tree) == first + 3 * len(ends) + 4 * second == points
    counted = sum(len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in tree)
    assert counted == (first + 3 * len(ends)) * 970 + second * 2 * (10_170 + 100_400)


def test_the_record_is_ten_ints_or_fourteen_or_eighteen_and_each_reads_back():
    two = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=50)
    second = GameSettings.fifths(stack_antes=26, sizes=((two, two), (two, two)))
    assert len(POT_LIMIT_26.record()) == 10 and len(second.record()) == 14
    assert FIRST.record() == (20, 200, *[100] * 8, 25, 25, 0, 0, 50, 50, 0, 0)
    assert SECOND.record() == (20, 200, *[100] * 8, 0, 0, 25, 25, 0, 0, 50, 50)
    for game in (POT_LIMIT_26, second, FIRST, SECOND):
        assert recorded(game.record()) == game
    assert recorded((5, 130, *[100] * 8, *[50] * 4)) == second  # a fourteen-int record written by #115
    assert str(FIRST) == "ante 20, stack 200, bet/raise % seat 0: 25 or 50 or 100/100 then 25 or 50 or 100/100, seat 1: 100/100 then 100/100"
    with pytest.raises(ValueError, match="eighteen"):
        recorded(FIRST.record()[:16])


@pytest.mark.parametrize("game", [GameSettings.pot_limit(ante=1, stack=3), three(3, seat=0), three(3, seat=1)])
def test_a_checkpoint_of_any_menu_survives_a_save_and_a_load(game, tmp_path):
    run = {"workers": 2, "rule": "lcfr", "averages": ()}
    solve = train_lockstep(new_lockstep(0, deal=Dealer(game), **run), 4)
    save_lockstep(solve, tmp_path / "resume.npz")
    with np.load(tmp_path / "resume.npz", allow_pickle=False) as saved:
        assert saved["settings"].tolist() == list(game.record())
        assert recorded(saved["settings"]) == game
    back = load_lockstep(tmp_path / "resume.npz", table=PackedTable.whole_game(game), deal=Dealer(game), **run)
    assert back.iteration == 4 and np.array_equal(back.table.cumulative_regret, solve.table.cumulative_regret)
    assert np.count_nonzero(solve.table.cumulative_regret)


def test_the_net_encoder_still_refuses_a_menu_and_keeps_its_seven_outputs():
    assert HEAD_WIDTH == 7
    for build in (public_features, legal_gather):
        for game in (FIRST, SECOND):
            with pytest.raises(ValueError, match="second bet size"):
                build(game)


def test_two_processes_equal_two_walks_in_one_process_on_a_three_size_game():
    game = three(3)
    here = train_lockstep(new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr"), 6)
    there = new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr")
    with ParallelLockstep(there) as run:
        run.train(6)
    for name in ("cumulative_regret", "strategy_sum", "stamp"):
        assert np.array_equal(getattr(here.table, name), getattr(there.table, name))
    assert np.count_nonzero(here.table.cumulative_regret)
    opening = [ledger for key, ledger in islice(here.table.items(), 970) if key.betting == ((),)]
    assert opening and {len(ledger.cumulative_regret) for ledger in opening} == {4}


@pytest.mark.parametrize("seat", [0, 1])
def test_a_ban_takes_one_of_three_sizes_from_the_seat_with_the_menu_and_nothing_else(seat):
    game = minidrawmaha_game(three(3, seat=seat))
    before = {node.index: node for node in game.decisions}
    for banned in (S, M, P):
        cut = banning(game, seat=seat, action=banned)
        assert cut.root.index == game.root.index
        narrowed = 0
        for node in cut.decisions:
            was = before[node.index]
            if node.player == seat and banned in was.actions and len({S, M, P} & set(was.actions)) > 1:
                narrowed += 1
                assert node.actions == tuple(action for action in was.actions if action is not banned)
                columns = sorted(column for edge in node.edges for column in edge.actions)
                assert columns == list(range(len(node.actions)))
            else:
                assert node.actions == was.actions
        assert narrowed
        # A line only the banned bet opened is gone; every line left was there before.
        assert {node.index for node in cut.decisions} < set(before)
    with pytest.raises(ValueError, match="never has two bet sizes"):
        banning(game, seat=1 - seat, action=P)
    with pytest.raises(ValueError, match="only a bet size"):
        banning(game, seat=seat, action=X)


def test_a_ban_of_the_third_size_is_refused_where_the_seat_has_only_two():
    two = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=50)
    game = minidrawmaha_game(GameSettings.fifths(stack_antes=3, sizes=((two, two), (two, two))))
    with pytest.raises(ValueError, match="never has two bet sizes"):
        banning(game, seat=0, action=M)


# What a game is, as plain numbers and digests: its public tree with each point's legal actions, its keys in
# table order, a six-iteration solve and the file that solve is saved to. Run once under the code at #115 and
# once under this code; it names no action or field that #115 did not have. Every key of the smallest game is
# read and the first 20,000 of the others: building a few million keys twice is most of a minute, and past the
# tree (which orders the rows) the keys are the same private hands in every game.
FINGERPRINT = r"""
import hashlib, json, sys, tempfile
from itertools import islice
from pathlib import Path
import numpy as np
import drawmaha_solver
from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points
from drawmaha_solver.minidrawmaha.rules.game import Dealer
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26, GameSettings, Sizes
from drawmaha_solver.minidrawmaha.solver.lockstep import new_lockstep, save_lockstep, train_lockstep

two = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=50)
third = Sizes(bet_percent=75, raise_percent=50, small_bet_percent=30)
half = Sizes(bet_percent=50, raise_percent=75)
trees = {
    "pot 26": POT_LIMIT_26,
    "two sizes 26": GameSettings.fifths(stack_antes=26, sizes=((two, two), (two, two))),
    "mixed 10": GameSettings.fifths(stack_antes=10, sizes=((two, third), (half, two))),
}
solves = {
    "pot 3": GameSettings.pot_limit(ante=1, stack=3),
    "two sizes 3": GameSettings.fifths(stack_antes=3, sizes=((two, two), (two, two))),
    "mixed 3": GameSettings.fifths(stack_antes=3, sizes=((two, third), (half, two))),
}
digest = lambda data: hashlib.sha256(data).hexdigest()
out = {"source": str(Path(drawmaha_solver.__file__).resolve())}
for name, game in {**trees, **solves}.items():
    out[name] = {
        "record": list(game.record()),
        "text": str(game),
        "tree": [
            [str(p.kind), p.board_cards, [d.count for d in p.draws], [[int(a) for a in line] for line in p.betting],
             p.player, [int(a) for a in p.actions], p.discards]
            for p in public_decision_points(game)
        ],
    }
for name, game in solves.items():
    solve = train_lockstep(new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr"), 6)
    table = solve.table
    out[name]["rows"] = len(table)
    keys = table if name == "pot 3" else islice(table, 20_000)
    out[name]["keys"] = digest("\n".join(f"{key.player} {key}" for key in keys).encode())
    for column in ("cumulative_regret", "strategy_sum", "stamp"):
        out[name][column] = digest(getattr(table, column).tobytes())
    path = Path(tempfile.mkdtemp()) / "resume.npz"
    save_lockstep(solve, path)
    with np.load(path, allow_pickle=False) as saved:
        out[name]["file"] = {entry: digest(saved[entry].tobytes()) for entry in sorted(saved.files)}
json.dump(out, sys.stdout)
"""


def _fingerprint(source: Path) -> dict:
    """The fingerprint above, computed in a fresh process by the package under `source`."""
    done = subprocess.run(
        [sys.executable, "-c", FINGERPRINT],
        env={**os.environ, "PYTHONPATH": str(source)},
        capture_output=True, text=True, check=False,
    )
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert Path(out.pop("source")).is_relative_to(source.resolve()), "the fingerprint ran the wrong package"
    return out


def test_a_game_with_one_or_two_sizes_is_bit_for_bit_what_it_was_before_the_third(tmp_path):
    git = shutil.which("git")
    if git is None or subprocess.run([git, "-C", str(ROOT), "cat-file", "-e", BEFORE], check=False).returncode:
        pytest.skip(f"needs git and commit {BEFORE[:7]} (#115) in this clone")
    archive = subprocess.run([git, "-C", str(ROOT), "archive", BEFORE, "src"], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(tmp_path)], input=archive.stdout, check=True)
    was, now = _fingerprint(tmp_path / "src"), _fingerprint(ROOT / "src")
    assert set(was) == set(now) and len(was["pot 26"]["tree"]) == 141
    for name in was:
        assert now[name] == was[name], name
