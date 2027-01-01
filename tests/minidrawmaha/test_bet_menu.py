"""A second bet size: a seat may open for the pot or for a smaller share of it, and raises stay one size.

The menu is one more action, `SMALL_BET`, offered only where nothing is owed
and only when it would put in fewer chips than the full bet. These tests hold
the chips worked by hand, the table's size against an independent count, the
encoder's refusal, the checkpoint's record, and the grader's ban.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Mapping
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.exploitability import (
    banning,
    best_response_value,
    exploitability,
    gains_by_infoset,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.cards import DECK
from drawmaha_solver.minidrawmaha.rules.enumeration import private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.features import HEAD_WIDTH, legal_gather, public_features
from drawmaha_solver.minidrawmaha.rules.game import Action, Dealer, MiniState, chip_state, line_symbol
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26, GameSettings, Sizes, recorded
from drawmaha_solver.minidrawmaha.solver.lockstep import new_lockstep, train_lockstep
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.parallel import ParallelLockstep

X, P, S, F = Action.CHECK_CALL, Action.POT, Action.SMALL_BET, Action.FOLD
ROOT = Path(__file__).resolve().parents[2]


def menu(stack_antes: int, small: int = 50) -> GameSettings:
    """Both seats, both rounds: bet `small` percent or the pot, raise the pot."""
    size = Sizes(bet_percent=100, raise_percent=100, small_bet_percent=small)
    return GameSettings.fifths(stack_antes=stack_antes, sizes=((size, size), (size, size)))


MENU = menu(26)


def root(settings: GameSettings) -> MiniState:
    return MiniState(holes=(DECK[0:3], DECK[3:6]), settings=settings).apply_chance((DECK[6],))


def play(state: MiniState, *actions: Action) -> MiniState:
    for action in actions:
        state = state.apply(action)
    return state


def test_both_sizes_are_offered_to_open_and_only_the_pot_to_raise():
    start = root(MENU)
    assert start.legal_actions() == (X, P, S)
    assert play(start, X).legal_actions() == (X, P, S)
    assert play(start, S).legal_actions() == (F, X, P)
    assert play(start, P).legal_actions() == (F, X, P)


def test_the_chips_of_a_small_bet_and_a_pot_raise_over_it():
    # Pot 10. Half is 5. The pot raise over it: call 5 (pot 20), then 20 more.
    assert chip_state(((S,),), MENU).in_round == (5, 0)
    assert chip_state(((P,),), MENU).in_round == (10, 0)
    assert chip_state(((S, P),), MENU).in_round == (5, 25)
    assert chip_state(((X, S, X),), MENU).pot == 20
    assert line_symbol((X, S, P, X)) == "xbpc"


def test_the_small_bet_goes_when_the_stack_cuts_both_to_the_same_all_in():
    # 1.8 antes: 4 chips behind a pot of 10, so half the pot is already the shove.
    short = GameSettings(ante=5, stack=9, sizes=MENU.sizes)
    assert root(short).legal_actions() == (X, P)
    with pytest.raises(ValueError, match="not legal"):
        play(root(short), S)
    # 7 behind: half is 5, the pot is cut to 7, and they are two different bets.
    assert root(GameSettings(ante=5, stack=12, sizes=MENU.sizes)).legal_actions() == (X, P, S)


def test_a_small_bet_in_a_game_without_one_is_refused():
    with pytest.raises(ValueError, match="not legal"):
        play(root(POT_LIMIT_26), S)


@pytest.mark.parametrize("small", [5, 100, 101, True, 50.0])
def test_a_small_bet_must_be_a_whole_percent_from_ten_and_under_the_full_bet(small):
    with pytest.raises((ValueError, TypeError)):
        Sizes(bet_percent=100, raise_percent=100, small_bet_percent=small)


@cache
def _round(pot: int, behind: int) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Independent count of one round: decision nodes and the (pot, behind) of each closing line."""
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
            sizes = {pot + owed} if owed else {pot, (50 * pot + 50) // 100}
            for add in {owed + min(size, left - owed) for size in sizes}:
                after = list(put)
                after[actor] += add
                go(1 - actor, tuple(after), pot + add, checked)

    go(0, (0, 0), pot, False)
    return nodes, tuple(ends)


@pytest.mark.parametrize(("stack", "points", "rows"), [(10, 333, None), (26, 509, None)])
def test_the_tree_is_the_size_an_independent_count_gives(stack, points, rows):
    first, ends = _round(10, 5 * stack - 5)
    second = sum(_round(pot, left)[0] for pot, left in ends if left)
    assert first + 3 * len(ends) + 4 * second == points
    tree = public_decision_points(menu(stack))
    assert len(tree) == points
    counted = sum(len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in tree)
    assert counted == (first + 3 * len(ends)) * 970 + second * 2 * (10_170 + 100_400)


def test_the_record_keeps_ten_ints_without_a_menu_and_adds_four_with_one():
    assert len(POT_LIMIT_26.record()) == 10
    assert MENU.record() == (5, 130, *[100] * 8, *[50] * 4)
    assert recorded(MENU.record()) == MENU
    assert recorded(POT_LIMIT_26.record()) == POT_LIMIT_26
    assert "50" in str(MENU) and MENU != GameSettings.pot_limit(ante=5, stack=130)


def test_the_net_encoder_refuses_a_menu_and_keeps_its_seven_outputs():
    assert HEAD_WIDTH == 7
    for build in (public_features, legal_gather):
        with pytest.raises(ValueError, match="second bet size"):
            build(MENU)


def test_two_processes_equal_two_walks_in_one_process_on_a_menu_game():
    game = menu(3)
    here = train_lockstep(new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr"), 6)
    there = new_lockstep(0, workers=2, deal=Dealer(game), rule="lcfr")
    with ParallelLockstep(there) as run:
        run.train(6)
    for name in ("cumulative_regret", "strategy_sum", "stamp"):
        assert np.array_equal(getattr(here.table, name), getattr(there.table, name))
    assert np.count_nonzero(here.table.cumulative_regret)


def test_a_ban_removes_one_size_from_one_seat_and_nothing_else():
    game = minidrawmaha_game(menu(3))
    for banned, kept in ((S, P), (P, S)):
        cut = banning(game, seat=0, action=banned)
        assert cut.root.index == game.root.index
        before = {node.index: node for node in game.decisions}
        opened = 0
        for node in cut.decisions:
            was = before[node.index]
            if node.player == 0 and S in was.actions:
                opened += 1
                assert banned not in node.actions and kept in node.actions
                columns = sorted(column for edge in node.edges for column in edge.actions)
                assert columns == list(range(len(node.actions)))
            else:
                assert node.actions == was.actions
        assert opened


class Always(Mapping):
    """A profile over every key of a game: seat 0 opens `first`, everything else is an even split."""

    def __init__(self, first: Action):
        self.first = first

    def __getitem__(self, key):
        actions = key.legal_actions()
        if key.player == 0 and key.betting == ((),):
            return np.array([1.0 if action is self.first else 0.0 for action in actions])
        return np.full(len(actions), 1.0 / len(actions))

    def __iter__(self):
        raise NotImplementedError

    def __len__(self):
        raise NotImplementedError


@pytest.mark.skipif(
    not os.environ.get("MINIDRAWMAHA_FULL_GRADE"),
    reason="walks a whole small game six times, about 80 s; set MINIDRAWMAHA_FULL_GRADE=1",
)
def test_a_spots_frequency_counts_the_other_seats_play_and_a_ban_never_gains():
    # 7 chips behind a pot of 10: half is 5, the full bet the 7-chip shove.
    settings = GameSettings(ante=5, stack=12, sizes=MENU.sizes)
    game = minidrawmaha_game(settings)
    profile = Always(S)
    reached = {}
    frequency = gains_by_infoset(profile, responder=1, game=game)
    for node in game.decisions:
        if node.player == 1 and node.public[1] in (((X,),), ((P,),), ((S,),)) and not node.public[0]:
            reached[node.public[1]] = float(frequency[node.index][1].sum())
    # Seat 0 always bets small, so seat 1 is only ever facing that.
    assert reached == {((X,),): 0.0, ((P,),): 0.0, ((S,),): pytest.approx(1.0)}

    free = best_response_value(profile, responder=0, game=game)
    for banned in (S, P):
        cut = banning(game, seat=0, action=banned)
        assert best_response_value(profile, responder=0, game=cut) <= free + 1e-12
    with pytest.raises(ValueError, match="wide"):
        exploitability(profile, game=cut)


def test_there_is_nothing_to_ban_in_a_game_with_one_bet_size():
    with pytest.raises(ValueError, match="never has two bet sizes"):
        banning(minidrawmaha_game(GameSettings.pot_limit(ante=1, stack=3)), seat=0, action=P)


def test_a_whole_game_table_of_a_menu_has_three_columns_where_both_sizes_are_open():
    game = menu(3)
    table = PackedTable.whole_game(game)
    keys = [key for key in list(table)[:970] if key.betting == ((),)]
    assert keys and all(len(table[key].cumulative_regret) == 3 for key in keys)


@pytest.mark.parametrize("script", ["grade_checkpoint.py", "run_lockstep.py", "bet_menu_run.py", "bet_menu_read.py"])
def test_the_run_scripts_start(script):
    path = ROOT / "scripts/minidrawmaha" / script
    done = subprocess.run([sys.executable, str(path), "--help"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
