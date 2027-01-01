"""The game's money is a value handed in, and a second game proves it arrives.

Every other test in this rung runs today's game, so each of them would pass
just as well if a function quietly kept using an ante of 1 and a stack of 26.
These run a SHORT game (8-chip stacks: a bet, a shove, nothing deeper) and a
DEEP one beside it and check that the settings reach every place that reads
a chip:

* **the object**: frozen, hashable, ints only, refuses a game with no chips
  behind the ante;
* **the rules**: the chips, the legal actions and the payoffs of a second
  game, worked by hand;
* **the tree and the layout**: a different stack is a different tree, and
  building one game does not disturb another's cache;
* **the keys and the table**: a key belongs to one game, and another game's
  table does not hold it even where the betting line is shared;
* **the grader**: its tree carries the second game's stakes, and on a
  one-deal game it equals rung 2's world-by-world meter;
* **the workers**: W processes equal the in-process walk on the second game,
  which they cannot do with the wrong table or the wrong dealer;
* **the checkpoints**: a file records its game, refuses another, and a file
  from before settings existed loads as today's game;
* **no default game** anywhere under the rules, the solver or the grader.
"""

from __future__ import annotations

import ast
import os
import pickle
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

import drawmaha_solver.minidrawmaha as package
from drawmaha_solver.leduc import exploitability as leduc_meter
from drawmaha_solver.minidrawmaha.exploitability import (
    Node,
    best_response_value,
    exploitability,
    minidrawmaha_game,
)
from drawmaha_solver.minidrawmaha.rules.cards import DECK, parse_cards
from drawmaha_solver.minidrawmaha.rules.enumeration import (
    all_infosets,
    public_decision_points,
    public_tree,
)
from drawmaha_solver.minidrawmaha.rules.features import LINE_SLOTS, layout, public_features
from drawmaha_solver.minidrawmaha.rules.game import (
    Action,
    Dealer,
    MiniState,
    NodeKind,
    betting_legal_actions,
    chip_state,
    random_deal,
)
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26, GameSettings, Sizes, recorded
from drawmaha_solver.minidrawmaha.solver.baseline import Baseline, new_baseline
from drawmaha_solver.minidrawmaha.solver.infoset_table import current_strategy
from drawmaha_solver.minidrawmaha.solver.lockstep import (
    load_lockstep,
    new_lockstep,
    save_lockstep,
    train_lockstep,
)
from drawmaha_solver.minidrawmaha.solver.mccfr import load_solve, new_solve, save_solve, train
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.parallel import ParallelLockstep
from drawmaha_solver.regret_matching import RegretMatcher

X, P, F = Action.CHECK_CALL, Action.POT, Action.FOLD

# 7 behind the ante: a pot bet puts in 2 and the raise over it would be 8, so
# it is cut to the 7-chip shove. Nine round-1 lines instead of thirteen.
SHORT = GameSettings.pot_limit(ante=1, stack=8)
# 79 behind: 2 -> 8 -> 26 -> 79, one level deeper than today's game, so its
# longest line is six actions and the encoder's five slots cannot hold it.
DEEP = GameSettings.pot_limit(ante=1, stack=80)
# Today's tree shape exactly, every chip doubled.
DOUBLE = GameSettings.pot_limit(ante=2, stack=52)

POT = Sizes(bet_percent=100, raise_percent=100)
# Alec's grid (2026-12-30): chips are fifths of an ante, so this is a 50-ante
# stack. `sizes[seat][round]`: seat 0 bets 10% then 75%, seat 1 50% then 33%.
SIZED = GameSettings.fifths(
    stack_antes=50,
    sizes=(
        (Sizes(bet_percent=10, raise_percent=50), Sizes(bet_percent=75, raise_percent=100)),
        (Sizes(bet_percent=50, raise_percent=100), Sizes(bet_percent=33, raise_percent=20)),
    ),
)

SLOTS = ("cumulative_regret", "strategy_sum", "extra_sums", "stamp")

def root(settings: GameSettings) -> MiniState:
    """A fixed deal of `settings`'s game with the first board card out."""
    return MiniState(holes=(DECK[0:3], DECK[3:6]), settings=settings).apply_chance((DECK[6],))

def play(state: MiniState, *actions: Action) -> MiniState:
    for action in actions:
        state = state.apply(action)
    return state

# ---------------------------------------------------------------------------
# The object
# ---------------------------------------------------------------------------

def test_todays_game_is_an_ante_of_one_a_stack_of_26_and_the_pot_everywhere():
    assert (POT_LIMIT_26.ante, POT_LIMIT_26.stack) == (1, 26)
    assert POT_LIMIT_26.sizes == ((POT, POT), (POT, POT))
    assert POT_LIMIT_26 == GameSettings.pot_limit(ante=1, stack=26)

def test_settings_are_a_frozen_hashable_value():
    assert GameSettings.pot_limit(ante=1, stack=8) == SHORT
    assert hash(GameSettings.pot_limit(ante=1, stack=8)) == hash(SHORT)
    assert len({SHORT, GameSettings.pot_limit(ante=1, stack=8), DEEP}) == 2
    with pytest.raises(AttributeError):
        SHORT.stack = 9
    assert pickle.loads(pickle.dumps(SHORT)) == SHORT

def test_every_leaf_of_the_settings_is_an_int_so_a_keys_hash_is_the_same_in_every_process():
    # A str hashes differently in each process (PYTHONHASHSEED), and the
    # settings are hashed inside every key.
    def leaves(value):
        if isinstance(value, tuple):
            return [leaf for item in value for leaf in leaves(item)]
        if hasattr(value, "__dataclass_fields__"):
            return [leaf for name in value.__dataclass_fields__ for leaf in leaves(getattr(value, name))]
        return [value]

    assert leaves(SIZED) and all(type(leaf) is int for leaf in leaves(SIZED))
    assert len(leaves(SIZED)) == 14  # ante, stack, and three sizes for each seat in each round

@pytest.mark.parametrize(
    "ante, stack, error",
    [(0, 26, ValueError), (1, 1, ValueError), (2, 1, ValueError), (1, 26.0, TypeError), (True, 26, TypeError), ("1", 26, TypeError)],
)
def test_a_game_with_no_chips_behind_the_ante_or_chips_that_are_not_ints_is_refused(ante, stack, error):
    with pytest.raises(error):
        GameSettings.pot_limit(ante=ante, stack=stack)

# ---------------------------------------------------------------------------
# The rules of a second game, by hand
# ---------------------------------------------------------------------------

def test_the_short_stack_buys_a_bet_and_a_shove():
    opened = chip_state(((P,),), SHORT)
    assert (opened.pot, opened.in_round, opened.behind) == (4, (2, 0), (5, 7))
    # The raise would be the 2 owed plus pot-after-call 6; 7 behind cuts it to a shove.
    shoved = chip_state(((P, P),), SHORT)
    assert (shoved.pot, shoved.in_round, shoved.behind) == (11, (2, 7), (5, 0))
    assert betting_legal_actions(((P, P),), SHORT) == (F, X)
    called = chip_state(((P, P, X),), SHORT)
    assert (called.pot, called.committed, called.behind) == (16, (8, 8), (0, 0))

def test_the_same_line_is_a_different_spot_in_todays_game():
    assert chip_state(((P, P),), POT_LIMIT_26).in_round == (2, 8)
    assert betting_legal_actions(((P, P),), POT_LIMIT_26) == (F, X, P)

def test_the_ante_sets_the_opening_pot_and_what_a_fold_costs():
    assert chip_state(((),), DOUBLE).pot == 4
    assert chip_state(((),), DOUBLE).behind == (50, 50)
    # A pot bet is now 4, and the opener who checks then folds to it loses the ante alone.
    assert chip_state(((X, P),), DOUBLE).in_round == (0, 4)
    assert play(root(DOUBLE), X, P, F).returns() == (-2.0, 2.0)
    assert play(root(POT_LIMIT_26), X, P, F).returns() == (-1.0, 1.0)

def test_a_state_plays_its_own_games_rules_all_the_way_down():
    state = play(root(SHORT), P, P)
    assert state.settings == SHORT
    assert state.legal_actions() == (F, X)
    assert state.apply(F).returns() == (-3.0, 3.0)
    allin = state.apply(X)
    # Both seats are all-in, so the draw follows and round 2 has no decision in it.
    assert allin.settings == SHORT and allin.is_draw_decision()
    assert allin.infoset().settings == SHORT

def test_a_showdown_pays_the_second_games_pot():
    state = play(root(SHORT), P, P, X, Action.THROW_NONE, Action.THROW_NONE)
    assert state.kind is NodeKind.CHANCE
    final = state.apply_chance((DECK[7],))
    assert final.kind is NodeKind.TERMINAL
    returns = final.returns()
    assert returns[0] + returns[1] == 0.0
    assert abs(returns[0]) in (0.0, 4.0, 8.0)

def test_a_dealer_deals_its_game_and_the_same_cards_the_bare_deal_does():
    dealt = Dealer(SHORT)(np.random.default_rng(3))
    assert dealt.settings == SHORT
    assert dealt == random_deal(np.random.default_rng(3), SHORT)
    assert dealt.holes == random_deal(np.random.default_rng(3), POT_LIMIT_26).holes
    assert pickle.loads(pickle.dumps(Dealer(SHORT)))(np.random.default_rng(3)) == dealt

# ---------------------------------------------------------------------------
# Bet and raise sizes: per seat, per round, worked by hand
# ---------------------------------------------------------------------------

def test_the_fifths_game_counts_a_fifth_of_an_ante_as_one_chip():
    assert (SIZED.ante, SIZED.stack) == (5, 250)
    assert SIZED.antes(250) == 50.0 and SIZED.antes(1) == pytest.approx(0.2)
    # The case the grid was chosen for: 10% of the two-ante pot is 0.2 antes, one whole unit.
    opened = chip_state(((P,),), SIZED)
    assert (opened.pot, opened.in_round) == (11, (1, 0))

def test_round_one_uses_each_seats_own_bet_and_raise_size():
    # Seat 1 raises 100% of the pot after calling: 1 to call, then 12 more.
    raised = chip_state(((P, P),), SIZED)
    assert (raised.pot, raised.in_round) == (24, (1, 13))
    # Seat 0 re-raises ITS raise size, 50%: 12 to call, then half of 24 + 12.
    again = chip_state(((P, P, P),), SIZED)
    assert (again.pot, again.in_round) == (54, (31, 13))
    called = chip_state(((P, P, P, X),), SIZED)
    assert (called.pot, called.committed, called.behind) == (72, (36, 36), (214, 214))

def test_round_two_uses_the_second_rounds_sizes_and_a_raise_is_at_least_the_bet_it_answers():
    first = (P, P, P, X)
    # Seat 0's round-2 bet is 75% of the 72-chip pot.
    bet = chip_state((first, (P,)), SIZED)
    assert (bet.pot, bet.in_round) == (126, (54, 0))
    # Seat 1's round-2 raise is 20%: 36 on top of the call, which is less than
    # the 54 it answers, so it is lifted to 54 (the usual minimum raise).
    raised = chip_state((first, (P, P)), SIZED)
    assert (raised.pot, raised.in_round, raised.behind) == (234, (54, 108), (160, 106))
    # Seat 0 re-raises the pot: 288 would be the raise, 106 is all it has left over the call.
    shoved = chip_state((first, (P, P, P)), SIZED)
    assert (shoved.pot, shoved.in_round, shoved.behind) == (394, (214, 108), (0, 106))
    assert betting_legal_actions((first, (P, P, P)), SIZED) == (F, X)
    assert chip_state((first, (P, P, P, X)), SIZED).pot == 2 * SIZED.stack

def test_an_all_in_may_raise_for_less_than_the_bet_it_answers():
    short = GameSettings.pot_limit(ante=5, stack=20)
    bet = chip_state(((P,),), short)
    assert (bet.in_round, bet.behind) == ((10, 0), (5, 15))
    # 15 behind, 10 to call: the raise is the last 5, half the bet it answers.
    assert betting_legal_actions(((P,),), short) == (F, X, P)
    shoved = chip_state(((P, P),), short)
    assert (shoved.in_round, shoved.behind) == ((10, 15), (5, 0))
    assert betting_legal_actions(((P, P),), short) == (F, X)

@pytest.mark.parametrize("percent, pot_bet", [(10, 1), (33, 3), (50, 5), (75, 8), (100, 10)])
def test_a_bet_is_rounded_to_the_nearest_chip_half_up(percent, pot_bet):
    size = Sizes(bet_percent=percent, raise_percent=100)
    game = GameSettings(ante=5, stack=250, sizes=((size, size), (size, size)))
    assert chip_state(((P,),), game).in_round == (pot_bet, 0)

def test_a_bet_is_never_less_than_one_chip():
    # At an ante of 1 the pot is 2 and 10% of it is 0.2 of a chip: one chip is bet.
    size = Sizes(bet_percent=10, raise_percent=10)
    game = GameSettings(ante=1, stack=26, sizes=((size, size), (size, size)))
    assert chip_state(((P,),), game).in_round == (1, 0)
    # And the 10% raise over it is lifted to the 1 chip it answers.
    assert chip_state(((P, P),), game).in_round == (1, 2)

def test_the_pot_everywhere_is_the_old_rule_exactly():
    # owed + min(pot + owed, behind - owed), and min(pot, behind) for a bet.
    for line, in_round in (((P,), (2, 0)), ((P, P), (2, 8)), ((P, P, P), (25, 8)), ((X, P), (0, 2))):
        assert chip_state((line,), POT_LIMIT_26).in_round == in_round

@pytest.mark.parametrize("percent", [9, 101, 0, -50, 50.0, True, "50"])
def test_a_size_outside_ten_to_a_hundred_percent_is_refused(percent):
    with pytest.raises((ValueError, TypeError)):
        Sizes(bet_percent=percent, raise_percent=100)
    with pytest.raises((ValueError, TypeError)):
        Sizes(bet_percent=100, raise_percent=percent)

@pytest.mark.parametrize("sizes", [(), ((POT, POT),), ((POT,), (POT,)), ((POT, POT), (POT, 100)), "pot"])
def test_sizes_are_two_seats_of_two_rounds_and_nothing_else(sizes):
    with pytest.raises((ValueError, TypeError)):
        GameSettings(ante=1, stack=26, sizes=sizes)

def test_the_sizes_change_the_tree_and_the_two_seats_differ():
    half = Sizes(bet_percent=50, raise_percent=50)
    halves = GameSettings(ante=1, stack=26, sizes=((half, half), (half, half)))
    # The two counts `GameSettings`'s docstring quotes.
    assert (len(public_decision_points(POT_LIMIT_26)), len(public_decision_points(halves))) == (141, 317)
    mine = GameSettings(ante=1, stack=26, sizes=((half, half), (POT, POT)))
    theirs = GameSettings(ante=1, stack=26, sizes=((POT, POT), (half, half)))
    assert mine != theirs and public_tree(mine) != public_tree(theirs)

def test_a_sized_game_names_its_sizes_and_records_all_ten_numbers():
    assert str(POT_LIMIT_26) == "ante 1, stack 26"
    assert str(SIZED) == "ante 5, stack 250, bet/raise % seat 0: 10/50 then 75/100, seat 1: 50/100 then 33/20"
    assert SIZED.record() == (5, 250, 10, 50, 75, 100, 50, 100, 33, 20)
    assert recorded(SIZED.record()) == SIZED
    assert recorded(None) == POT_LIMIT_26
    with pytest.raises(ValueError, match="ten"):
        recorded((1, 26))

def test_two_games_that_differ_only_in_a_size_do_not_share_a_checkpoint(tmp_path):
    keys = keys_met(SIZED, 5, 2, 6)
    run = {"workers": 2, "rule": "lcfr", "averages": ()}
    solve = train_lockstep(new_lockstep(5, table=PackedTable.listed(keys), deal=Dealer(SIZED), **run), 6)
    save_lockstep(solve, tmp_path / "resume.npz")
    with np.load(tmp_path / "resume.npz", allow_pickle=False) as saved:
        assert saved["settings"].tolist() == list(SIZED.record())
    seats = (SIZED.sizes[0], (SIZED.sizes[1][0], Sizes(bet_percent=33, raise_percent=21)))
    other = GameSettings(ante=5, stack=250, sizes=seats)
    renamed = [
        type(key)(player=key.player, hole=key.hole, discarded=key.discarded, board=key.board,
                  draws=key.draws, betting=key.betting, settings=other)
        for key in keys if len(key.betting) == 1
    ]
    with pytest.raises(ValueError, match="seat 1: 50/100 then 33/20"):
        load_lockstep(tmp_path / "resume.npz", table=PackedTable.listed(renamed), deal=Dealer(other), **run)

def test_two_processes_equal_two_walks_in_one_process_on_a_sized_game():
    # A small stack keeps the whole table small; the sizes differ by seat and round.
    game = GameSettings(ante=5, stack=40, sizes=SIZED.sizes)
    run = {"workers": 2, "deal": Dealer(game), "rule": "lcfr"}
    reference = train_lockstep(new_lockstep(3, **run), 5)
    solve = new_lockstep(3, **run)
    with ParallelLockstep(solve) as parallel:
        parallel.train(5)
    assert solve.table.settings == game and same(solve.table, reference.table)

# ---------------------------------------------------------------------------
# The tree and the layout
# ---------------------------------------------------------------------------

def test_the_stack_changes_the_tree_and_the_ante_alone_does_not():
    lines = lambda settings: {point.betting for point in public_decision_points(settings)}  # noqa: E731
    assert len(public_decision_points(POT_LIMIT_26)) == 141
    assert len(public_decision_points(SHORT)) < 141 < len(public_decision_points(DEEP))
    assert lines(DOUBLE) == lines(POT_LIMIT_26)
    assert ((P, P, P),) not in lines(SHORT)
    assert ((P, P, P, P),) in lines(DEEP)

def test_every_point_of_a_tree_is_legal_in_its_own_game():
    for settings in (SHORT, POT_LIMIT_26, DEEP):
        for point in public_decision_points(settings):
            if not point.is_draw_decision:
                assert point.actions == betting_legal_actions(point.betting, settings)

def test_building_one_game_leaves_anothers_cache_alone():
    before = public_tree(POT_LIMIT_26)
    short = public_tree(SHORT)
    assert public_tree(POT_LIMIT_26) is before
    assert public_tree(SHORT) is short and short != before
    assert layout(SHORT) is layout(SHORT)
    assert layout(SHORT) is not layout(POT_LIMIT_26)
    assert layout(SHORT).row_offset[-1] < layout(POT_LIMIT_26).row_offset[-1] == 6_220_050

def test_the_chip_features_are_over_the_games_own_stack():
    at = public_features(SHORT).shape[1] - 8
    for point, row in zip(public_decision_points(SHORT), public_features(SHORT), strict=True):
        chips = chip_state(point.betting, SHORT)
        assert row[at : at + 3] == pytest.approx([chips.pot / 8, chips.behind[0] / 8, chips.behind[1] / 8])

def test_the_encoder_refuses_a_game_whose_lines_outgrow_its_slots():
    assert max(len(line) for point in public_decision_points(DEEP) for line in point.betting) > LINE_SLOTS
    with pytest.raises(ValueError, match="longer than"):
        public_features(DEEP)

# ---------------------------------------------------------------------------
# The keys and the table
# ---------------------------------------------------------------------------

def test_a_key_belongs_to_one_game():
    ours, theirs = root(SHORT).infoset(), root(POT_LIMIT_26).infoset()
    assert (ours.hole, ours.board, ours.betting) == (theirs.hole, theirs.board, theirs.betting)
    assert ours != theirs and len({ours, theirs}) == 2

def test_every_enumerated_key_carries_the_enumerations_game():
    keys = all_infosets(SHORT)
    assert all(next(keys).settings == SHORT for _ in range(50))

def test_a_table_holds_its_own_games_keys_and_not_anothers():
    table = PackedTable.whole_game(SHORT)
    assert table.settings == SHORT
    assert len(table) == layout(SHORT).row_offset[-1]
    ours, theirs = root(SHORT).infoset(), root(POT_LIMIT_26).infoset()
    assert ours in table and theirs not in table
    with pytest.raises(KeyError):
        table[theirs]

def test_a_listed_table_reads_its_game_off_its_keys_and_refuses_two_games():
    ours, theirs = root(SHORT).infoset(), root(POT_LIMIT_26).infoset()
    assert PackedTable.listed([ours]).settings == SHORT
    with pytest.raises(ValueError, match="two games"):
        PackedTable.listed([ours, theirs])

# ---------------------------------------------------------------------------
# The grader
# ---------------------------------------------------------------------------

def _nodes(node: Node, seen: dict[int, Node]) -> dict[int, Node]:
    if node.index not in seen:
        seen[node.index] = node
        for edge in node.edges:
            _nodes(edge.child, seen)
        if node.child is not None:
            _nodes(node.child, seen)
    return seen

@pytest.mark.parametrize("settings", [SHORT, DOUBLE, DEEP, GameSettings(ante=5, stack=40, sizes=SIZED.sizes)], ids=["short", "double", "deep", "sized"])
def test_the_graders_tree_carries_the_games_own_stakes(settings):
    game = minidrawmaha_game(settings)
    assert [node.public[1] for node in game.decisions] == [
        point.betting for point in public_decision_points(settings)
    ]
    terminals = [node for node in _nodes(game.root, {}).values() if node.kind is NodeKind.TERMINAL]
    assert terminals
    for node in terminals:
        chips = chip_state(node.public[1], settings)
        if node.fold_winner is None:
            assert (node.pot, node.committed) == (float(chips.pot), tuple(map(float, chips.committed)))
        else:
            assert node.stake == float(chips.committed[1 - node.fold_winner])
    assert max(node.pot for node in terminals) == 2.0 * settings.stack

def test_a_strategy_of_one_game_is_refused_by_another_games_grade():
    # The hazard the settings are in the key to close: both games have these
    # betting lines, and a table keyed without its game would be read here and
    # graded against the 8-chip game's pots.
    todays = current_strategy(PackedTable.whole_game(POT_LIMIT_26))
    with pytest.raises(ValueError, match="missing"):
        exploitability(todays, game=minidrawmaha_game(SHORT))
    with pytest.raises(ValueError, match="missing"):
        best_response_value(todays, responder=0, game=minidrawmaha_game(SHORT))

def test_the_graders_card_tables_are_built_once_for_every_game():
    first, second = minidrawmaha_game(SHORT), minidrawmaha_game(POT_LIMIT_26)
    assert first.showdown is second.showdown and first.levels is second.levels
    assert first.root is not second.root
    assert minidrawmaha_game(SHORT).root is first.root

class HashProfile(Mapping):
    """A fixed pseudo-random row per key, derived from the key's hash (restated from test_exploitability.py)."""

    def __getitem__(self, key):
        rng = np.random.default_rng(abs(hash(key)) % (2**32))
        return rng.dirichlet(np.ones(len(key.legal_actions())))

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

class PhysicalWorld:
    """A `MiniState` whose infoset is the physical picture (restated from test_exploitability.py)."""

    def __init__(self, state: MiniState):
        self.state = state

    def __hash__(self):
        return hash(self.state)

    def __eq__(self, other):
        return isinstance(other, PhysicalWorld) and self.state == other.state

    def is_terminal(self):
        return self.state.is_terminal()

    def is_chance_node(self):
        return self.state.is_chance_node()

    def chance_outcomes(self):
        return self.state.chance_outcomes()

    def apply_chance(self, cards):
        return PhysicalWorld(self.state.apply_chance(cards))

    @property
    def current_player(self):
        return self.state.current_player

    def legal_actions(self):
        return self.state.legal_actions()

    def apply(self, action):
        return PhysicalWorld(self.state.apply(action))

    def infoset(self):
        player = self.state.current_player
        return (self.state.infoset(), self.state.board, self.state.holes[player], self.state.discards[player])

    def returns(self):
        return self.state.returns()

class OrderBlind(Mapping):
    """A profile over physical keys that reads the table's key alone."""

    def __init__(self, profile):
        self.profile = profile

    def __getitem__(self, key):
        return self.profile[key[0]]

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

# 2 chips behind: the only bet is the shove, the smallest tree a stack makes
# (29 public points). Payoffs, card removal at the draw and the key maps all
# have to be this game's for the two meters to agree.
TINY = GameSettings.pot_limit(ante=1, stack=3)

FULL_GRADE = os.environ.get("MINIDRAWMAHA_FULL_GRADE") == "1"

@pytest.mark.skipif(
    not FULL_GRADE, reason="walks one deal world by world, ~90 s a seat; set MINIDRAWMAHA_FULL_GRADE=1"
)
@pytest.mark.parametrize("responder", [0, 1])
def test_on_a_one_deal_game_of_another_stack_the_grader_equals_rung_twos_meter(responder):
    mine, theirs = parse_cards("2c 3c 5d"), parse_cards("2d 4h 6h")
    profile = HashProfile()
    game = minidrawmaha_game(TINY, holes=([mine], [theirs]))
    roots = ((PhysicalWorld(MiniState(holes=(mine, theirs), settings=TINY)), 1.0),)
    ours = best_response_value(profile, responder=responder, game=game)
    reference = leduc_meter.best_response_value(OrderBlind(profile), responder=responder, roots=roots)
    assert ours == pytest.approx(reference, abs=1e-9)
    # And it is not today's game's number: the same deal at 26 chips is worth something else.
    todays = best_response_value(
        profile, responder=responder, game=minidrawmaha_game(POT_LIMIT_26, holes=([mine], [theirs]))
    )
    assert abs(ours - todays) > 1e-6

# ---------------------------------------------------------------------------
# The walk and the workers
# ---------------------------------------------------------------------------

class GrowingTable(dict):
    """A dict that grows a ledger on first touch: how a test meets a run's keys."""

    def __missing__(self, key) -> RegretMatcher:
        ledger = self[key] = RegretMatcher(len(key.legal_actions()))
        return ledger

def keys_met(settings: GameSettings, seed: int, workers: int, iterations: int) -> list:
    grown = GrowingTable()
    train_lockstep(new_lockstep(seed, workers=workers, table=grown, deal=Dealer(settings), rule="lcfr"), iterations)
    return list(grown)

def same(first: PackedTable, second: PackedTable) -> bool:
    return all(np.array_equal(getattr(first, slot), getattr(second, slot)) for slot in SLOTS)

def test_a_walk_meets_only_its_own_games_keys():
    keys = keys_met(SHORT, 5, 2, 10)
    assert {key.settings for key in keys} == {SHORT}
    lines = {point.betting for point in public_decision_points(SHORT)}
    assert {key.betting for key in keys} <= lines

def test_a_table_of_one_game_with_a_dealer_of_another_is_refused_before_a_hand():
    with pytest.raises(ValueError, match=r"table is of the game \(ante 1, stack 26\).*deal is of the game \(ante 1, stack 8\)"):
        new_solve(0, table=PackedTable.whole_game(POT_LIMIT_26), deal=Dealer(SHORT))
    with pytest.raises(ValueError, match="deal is of the game"):
        new_lockstep(0, workers=2, table=PackedTable.whole_game(POT_LIMIT_26), deal=Dealer(SHORT))

def test_with_no_table_a_run_allocates_its_dealers_game():
    solve = new_lockstep(0, workers=2, deal=Dealer(SHORT), averages=("uniform",))
    assert solve.table.settings == SHORT and solve.table.extra_sums.shape[0] == 1
    assert new_solve(0, deal=Dealer(TINY)).table.settings == TINY

def test_a_deal_that_names_no_game_must_be_handed_its_table():
    with pytest.raises(ValueError, match="names no game"):
        new_solve(0, deal=lambda rng: None)

def test_a_parallel_run_of_a_table_that_names_no_game_needs_its_keys():
    solve = new_lockstep(0, workers=2, table=PackedTable.listed([]), deal=Dealer(SHORT))
    with pytest.raises(ValueError, match="names no game"):
        ParallelLockstep(solve)

def test_two_processes_equal_two_walks_in_one_process_on_the_second_game():
    seed, workers, iterations = 5, 2, 6
    run = {"workers": workers, "deal": Dealer(SHORT), "rule": "lcfr"}
    reference = train_lockstep(new_lockstep(seed, table=PackedTable.whole_game(SHORT), **run), iterations)
    solve = new_lockstep(seed, table=PackedTable.whole_game(SHORT), **run)
    with ParallelLockstep(solve) as parallel:
        parallel.train(iterations)
    assert solve.table.cumulative_regret.any()
    assert same(solve.table, reference.table)

# ---------------------------------------------------------------------------
# Checkpoints
# ---------------------------------------------------------------------------

def _without_settings(path: Path) -> None:
    """Rewrite a checkpoint as the code before settings wrote it: the same arrays, no `settings`."""
    with np.load(path, allow_pickle=False) as saved:
        arrays = {name: saved[name] for name in saved.files if name != "settings"}
    assert len(arrays) < len(np.load(path).files)
    with path.open("wb") as file:
        np.savez(file, **arrays)

def test_a_lockstep_checkpoint_records_its_game_and_refuses_another(tmp_path):
    keys = keys_met(SHORT, 5, 2, 8)
    run = {"workers": 2, "rule": "lcfr", "averages": ()}
    solve = train_lockstep(new_lockstep(5, table=PackedTable.listed(keys), deal=Dealer(SHORT), **run), 8)
    path = tmp_path / "resume.npz"
    save_lockstep(solve, path)
    with np.load(path, allow_pickle=False) as saved:
        assert saved["settings"].tolist() == [1, 8, *[100] * 8] == list(SHORT.record())
    resumed = load_lockstep(path, table=PackedTable.listed(keys), deal=Dealer(SHORT), **run)
    assert same(resumed.table, solve.table)
    # The same rows under another game's name: the widths fit, the game does not.
    other = GameSettings.pot_limit(ante=2, stack=16)
    renamed = [
        type(key)(player=key.player, hole=key.hole, discarded=key.discarded, board=key.board,
                  draws=key.draws, betting=key.betting, settings=other)
        for key in keys
    ]
    with pytest.raises(ValueError, match="ante 1, stack 8"):
        load_lockstep(path, table=PackedTable.listed(renamed), deal=Dealer(other), **run)

def test_a_checkpoint_from_before_settings_loads_as_todays_game_only(tmp_path):
    keys = keys_met(POT_LIMIT_26, 5, 2, 8)
    run = {"workers": 2, "rule": "lcfr", "averages": ()}
    solve = train_lockstep(new_lockstep(5, table=PackedTable.listed(keys), deal=Dealer(POT_LIMIT_26), **run), 8)
    path = tmp_path / "resume.npz"
    save_lockstep(solve, path)
    _without_settings(path)
    resumed = load_lockstep(path, table=PackedTable.listed(keys), deal=Dealer(POT_LIMIT_26), **run)
    assert same(resumed.table, solve.table)
    doubled = [
        type(key)(player=key.player, hole=key.hole, discarded=key.discarded, board=key.board,
                  draws=key.draws, betting=key.betting, settings=DOUBLE)
        for key in keys
    ]
    with pytest.raises(ValueError, match="ante 1, stack 26"):
        load_lockstep(path, table=PackedTable.listed(doubled), deal=Dealer(DOUBLE), **run)

def test_a_serial_checkpoint_records_its_game_and_refuses_another(tmp_path):
    solve = train(new_solve(2, table=PackedTable.whole_game(SHORT), deal=Dealer(SHORT)), 3)
    path = tmp_path / "serial.npz"
    save_solve(solve, path)
    resumed = load_solve(path, table=PackedTable.whole_game(SHORT), deal=Dealer(SHORT))
    assert same(resumed.table, solve.table)
    with pytest.raises(ValueError, match="ante 1, stack 8"):
        load_solve(path, table=PackedTable.whole_game(TINY), deal=Dealer(TINY))

def test_a_table_of_another_game_altogether_still_checkpoints(tmp_path):
    # Leduc's dict of ledgers has no settings; the walk is shared with it.
    table = {("a",): RegretMatcher(2), ("b",): RegretMatcher(3)}
    solve = new_solve(0, table=table, deal=Dealer(SHORT))
    save_solve(solve, tmp_path / "other.npz")
    with np.load(tmp_path / "other.npz", allow_pickle=False) as saved:
        assert "settings" not in saved.files
    fresh = {("a",): RegretMatcher(2), ("b",): RegretMatcher(3)}
    assert load_solve(tmp_path / "other.npz", table=fresh, deal=Dealer(SHORT)).iteration == 0

@pytest.mark.parametrize("scheme", ["row", "class", "both", "hero"])
def test_a_baseline_store_records_its_game_and_refuses_another(tmp_path, scheme):
    table = PackedTable.whole_game(SHORT)
    store = new_baseline(scheme, table)
    store.update([(0, 1.5)])
    store.save(tmp_path / "store.npz")
    assert Baseline.load(tmp_path / "store.npz", table).values[0] == store.values[0]
    # The 8-chip tree with every chip doubled: every scheme's store is the
    # same size, so nothing but the recorded game can tell the two apart.
    twin = PackedTable.whole_game(GameSettings.pot_limit(ante=2, stack=16))
    assert new_baseline(scheme, twin).values.size == store.values.size
    with pytest.raises(ValueError, match=r"store is of the game \(ante 1, stack 8\)"):
        Baseline.load(tmp_path / "store.npz", twin)

def test_a_table_with_no_keys_names_no_game_and_still_takes_no_checkpoint(tmp_path):
    # An empty listed table has no game to compare, so the game check passes
    # it by; the widths refuse it, since a checkpoint always has rows.
    keys = keys_met(SHORT, 5, 2, 8)
    run = {"workers": 2, "rule": "lcfr", "averages": ()}
    solve = train_lockstep(new_lockstep(5, table=PackedTable.listed(keys), deal=Dealer(SHORT), **run), 8)
    save_lockstep(solve, tmp_path / "resume.npz")
    empty = PackedTable.listed([])
    assert empty.settings is None
    with pytest.raises(ValueError):
        load_lockstep(tmp_path / "resume.npz", table=empty, deal=Dealer(SHORT), **run)
    for scheme in ("class", "both", "hero"):
        with pytest.raises(ValueError, match="holds no keys"):
            new_baseline(scheme, empty)

def test_a_class_baseline_is_laid_out_from_its_own_games_tree():
    short, todays = PackedTable.whole_game(SHORT), PackedTable.whole_game(POT_LIMIT_26)
    assert new_baseline("class", short).values.size < new_baseline("class", todays).values.size

# ---------------------------------------------------------------------------
# No default game under the rules, the solver or the grader
# ---------------------------------------------------------------------------

ROOT = Path(package.__file__).parent
# Everything the settings are REQUIRED in. `rules/settings.py` defines the
# constant; `boost_target` and `vr_measure` are rung 4's and name today's game
# on purpose, as every module under `deepcfr/` and `answer/` does.
REQUIRED_IN = [
    *sorted(path for path in (ROOT / "rules").glob("*.py") if path.name != "settings.py"),
    *(ROOT / "solver" / f"{name}.py" for name in (
        "mccfr", "lockstep", "lockstep_run", "parallel", "packed_table", "infoset_table", "baseline",
        "regret_rules", "friction",
    )),
    ROOT / "exploitability.py",
]

@pytest.mark.parametrize("path", REQUIRED_IN, ids=lambda path: path.name)
def test_no_module_that_requires_settings_names_todays_game(path):
    names = {node.id for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Name)}
    names |= {
        alias.name
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert "POT_LIMIT_26" not in names

def test_the_grader_imports_the_rules_and_nothing_from_the_solver():
    tree = ast.parse((ROOT / "exploitability.py").read_text())
    modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert not any(".solver" in module or ".deepcfr" in module or ".answer" in module for module in modules)
    assert "drawmaha_solver.minidrawmaha.rules.settings" in modules
