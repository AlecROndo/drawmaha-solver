"""The baseline store: a flat array of values the walk reads at its two sampled returns, keyed by a scheme.

The claims, in order: the `row` scheme keys an opponent decision by that
key's packed slot and keeps nothing at a chance node; the `class` scheme
keys any chance node or decision by its public node and both seats' hand
classes, by the dealt card at a chance node and by the action at a
decision, so two deals of the same classes share positions and different
classes do not; `both` is the row scheme at decisions and the class scheme
at chance nodes on disjoint ranges; `update` folds records in order as a
decaying average; a position outside the array is refused; a store saves
and loads whole; a new store is zeros; the public-node count and the
store sizes the module's docstring quotes are recomputed.

A tiny position is built from one deal: the root is the deck's first-card
deal (a chance node), then P0's and P1's first decisions, then the draw.
"""

from __future__ import annotations

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.rules.cards import DECK
from drawmaha_solver.minidrawmaha.rules.game import MiniState, NodeKind
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.baseline import Baseline, _public_nodes, index_for, new_baseline
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

TRIPS_VS_TRIPS = (DECK[0:3], DECK[3:6])  # three 0s against three 1s
STRAIGHT_VS_TRIPS = ((DECK[0], DECK[3], DECK[6]), DECK[9:12])  # 0-1-2 of mixed suits against three 3s

@pytest.fixture(scope="module")
def table() -> PackedTable:
    return PackedTable.whole_game(POT_LIMIT_26)

def nodes(holes) -> dict[str, MiniState]:
    """The root chance node, P0's first decision, P1's first decision, and the replacement deal after P0 throws one card."""
    root = MiniState(holes=holes, settings=POT_LIMIT_26)
    p0 = root.apply_chance(root.chance_outcomes()[0][0])
    p1 = p0.apply(p0.legal_actions()[0])
    draw = p1.apply(p1.legal_actions()[0])
    replacement = draw.apply(draw.legal_actions()[1])
    assert root.is_chance_node() and p0.current_player == 0 and p1.current_player == 1
    assert draw.is_draw_decision() and replacement.is_chance_node()
    return {"root": root, "p0": p0, "p1": p1, "draw": draw, "replacement": replacement}

def test_the_row_scheme_keys_an_opponent_decision_by_its_slot_and_keeps_nothing_at_chance(table):
    baseline = new_baseline("row", table)
    at = nodes(TRIPS_VS_TRIPS)
    _, start, width = table.slot_of(at["p1"].infoset())
    np.testing.assert_array_equal(baseline.locate(at["p1"]), start + np.arange(width))
    assert baseline.locate(at["root"]) is None
    assert baseline.locate(at["replacement"]) is None
    assert baseline.values.shape == (table.cumulative_regret.size,)

def test_the_class_scheme_keys_chance_by_the_dealt_card_and_decisions_by_the_action(table):
    baseline = new_baseline("class", table)
    at = nodes(TRIPS_VS_TRIPS)
    root = baseline.locate(at["root"])
    assert root.shape == (len(at["root"].chance_outcomes()),)
    assert np.unique(root).size == root.size and (root >= 0).all() and (root < baseline.values.size).all()
    replacement = baseline.locate(at["replacement"])
    assert replacement.shape == (len(at["replacement"].chance_outcomes()),)
    p1 = baseline.locate(at["p1"])
    assert p1.shape == (len(at["p1"].legal_actions()),)
    # The same classes at the same public node share positions whatever the cards; other classes do not.
    same = nodes((DECK[6:9], DECK[9:12]))  # three 2s against three 3s: trips against trips again
    np.testing.assert_array_equal(baseline.locate(same["p1"]), p1)
    other = nodes(STRAIGHT_VS_TRIPS)
    assert not np.array_equal(baseline.locate(other["p1"]), p1)

def test_both_is_the_row_scheme_at_decisions_and_the_class_scheme_at_chance_on_disjoint_ranges(table):
    both = new_baseline("both", table)
    row = new_baseline("row", table)
    at = nodes(TRIPS_VS_TRIPS)
    np.testing.assert_array_equal(both.locate(at["p1"]), row.locate(at["p1"]))
    chance = both.locate(at["root"])
    assert (chance >= table.cumulative_regret.size).all() and (chance < both.values.size).all()

def test_update_folds_records_in_order_as_a_decaying_average(table):
    baseline = new_baseline("row", table)
    baseline.update([(7, 2.0), (7, 6.0), (9, 1.0)])
    alpha = baseline.alpha
    assert alpha == 0.5
    assert baseline.values[7] == pytest.approx((1 - alpha) * ((1 - alpha) * 0.0 + alpha * 2.0) + alpha * 6.0)
    assert baseline.values[9] == pytest.approx(alpha * 1.0)
    assert baseline.values[8] == 0.0

def test_a_position_outside_the_array_is_refused(table):
    baseline = new_baseline("row", table)
    with pytest.raises(IndexError):
        baseline.update([(baseline.values.size, 1.0)])
    with pytest.raises(IndexError):
        baseline.update([(-1, 1.0)])

def test_a_new_store_is_zeros_and_saves_and_loads_whole(table, tmp_path):
    baseline = new_baseline("class", table, alpha=0.25)
    assert not baseline.values.any()
    baseline.update([(3, 4.0)])
    baseline.save(tmp_path / "b.npz")
    loaded = Baseline.load(tmp_path / "b.npz", table)
    assert loaded.scheme == "class" and loaded.alpha == 0.25
    np.testing.assert_array_equal(loaded.values, baseline.values)
    with pytest.raises(ValueError):
        new_baseline("hash", table)

def test_a_store_without_a_decay_keeps_the_running_mean_of_each_position(table, tmp_path):
    baseline = new_baseline("row", table, alpha=None)
    assert baseline.alpha is None
    baseline.update([(7, 2.0), (7, 6.0), (7, 10.0), (9, 1.0)])
    assert baseline.values[7] == pytest.approx(6.0)  # the mean of three samples, not a decayed blend
    assert baseline.values[9] == pytest.approx(1.0)
    assert baseline.counts[7] == 3 and baseline.counts[9] == 1 and baseline.counts[8] == 0
    baseline.save(tmp_path / "mean.npz")
    loaded = Baseline.load(tmp_path / "mean.npz", table)
    assert loaded.alpha is None
    np.testing.assert_array_equal(loaded.counts, baseline.counts)
    loaded.update([(7, 14.0)])
    assert loaded.values[7] == pytest.approx(8.0)  # the fourth sample continues the mean

def test_the_hero_scheme_keys_every_sampled_node_by_the_traversers_exact_hand_and_the_outcome(table):
    baseline = new_baseline("hero", table)
    at = nodes(TRIPS_VS_TRIPS)
    root = baseline.locate(at["root"], traverser=0)
    assert root.shape == (len(at["root"].chance_outcomes()),) and np.unique(root).size == root.size
    # The same hero hand against another opponent hand puts the same dealt card at the same
    # position (the live stubs differ, so the outcome lists do); another hero hand does not.
    def by_card(state, traverser):
        cards = [cards[0] for cards, _ in state.chance_outcomes()]
        return dict(zip(cards, baseline.locate(state, traverser=traverser).tolist(), strict=True))

    mine, other_opponent = by_card(at["root"], 0), by_card(nodes((DECK[0:3], DECK[9:12]))["root"], 0)
    shared = set(mine) & set(other_opponent)
    assert shared and all(mine[card] == other_opponent[card] for card in shared)
    other_hero = by_card(nodes((DECK[6:9], DECK[3:6]))["root"], 0)
    assert all(mine[card] != other_hero[card] for card in set(mine) & set(other_hero))
    # Seen from seat 1, the key is seat 1's hand: a different set of positions.
    assert not np.array_equal(baseline.locate(at["root"], traverser=1), root)
    assert baseline.locate(at["p1"], traverser=0).shape == (len(at["p1"].legal_actions()),)
    replacement = baseline.locate(at["replacement"], traverser=0)  # seat 0 threw a card; its hole is short
    assert replacement.shape == (len(at["replacement"].chance_outcomes()),)
    assert (replacement < baseline.values.size).all() and (replacement >= 0).all()

def test_row_class_and_both_key_without_the_traverser_so_both_seats_share_a_class_chance_position(table):
    """The key leaves the traverser out, so a `class` chance position is one position for both seats.

    At a decision the acting seat is fixed by the signature, so one
    traverser writes the position. At a chance node under `class` (and so
    `both`) seat 0's walk and seat 1's walk locate the same position. The
    store itself only averages what it is handed: given a deal's value as
    +3 (chips to seat 0) and −3 (chips to seat 1) it holds 0, which is why
    the walk folds the sign before it records (`mccfr._corrected`: a shared
    position holds chips to seat 0, and seat 1's samples go in negated).
    The fold is held by
    `test_vr_walk.py::test_a_pooled_store_records_seat_ones_samples_negated_so_both_seats_agree_in_sign`,
    which reads the sign recorded at a shared chance position; this test
    holds the sharing that makes the fold necessary.
    """
    at = nodes(TRIPS_VS_TRIPS)
    for scheme in ("row", "class", "both"):
        baseline = new_baseline(scheme, table)
        first, second = baseline.locate(at["p1"], traverser=0), baseline.locate(at["p1"], traverser=1)
        np.testing.assert_array_equal(first, second)
    baseline = new_baseline("class", table, alpha=None)
    root0, root1 = baseline.locate(at["root"], traverser=0), baseline.locate(at["root"], traverser=1)
    np.testing.assert_array_equal(root0, root1)
    position = int(root0[0])
    baseline.update([(position, 3.0), (position, -3.0)])  # one deal's value in each seat's own chips, unfolded
    assert baseline.values[position] == 0.0 and baseline.counts[position] == 2

def test_the_public_node_count_and_the_store_sizes_the_docstring_quotes(table):
    nodes = _public_nodes(POT_LIMIT_26)
    by_kind = {kind: sum(1 for signature in nodes if signature[0] is kind) for kind in NodeKind}
    assert len(nodes) == 369
    assert (by_kind[NodeKind.DECISION], by_kind[NodeKind.CHANCE], by_kind[NodeKind.TERMINAL]) == (141, 50, 178)
    # float64 values: 369 × 56² × 15 positions under `class`, 369 × 7,280 × 15 under `hero`.
    assert round(index_for("class", table).size * 8 / 1e6) == 139
    assert round(index_for("hero", table).size * 8 / 1e6) == 322
