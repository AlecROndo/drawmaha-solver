"""The VR ceiling script: how much of a walk sample's noise sits below the row, where a baseline can reach it.

On restricted deals (restated, as the suite's rule has it: test modules
never import one another): `WIDE` is seat 0 holding one hole against any
opponent, so seat 0's opening rows are reached by every walk and the boost
oracle is cheap to build; `PINNED` is the reverse, any hero against one
opponent hole, so a draw of one opponent hand is always the same hand.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.targeting import row_offsets
from drawmaha_solver.minidrawmaha.rules.cards import parse_cards
from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import HOLES, BoostTargets, Sampling
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "minidrawmaha" / "vr_ceiling.py"
WIDE = ([parse_cards("2c 3c 5d")], list(HOLES))
PINNED = (list(HOLES), [parse_cards("2c 3c 5d")])

@pytest.fixture(scope="module")
def ceiling():
    spec = importlib.util.spec_from_file_location("vr_ceiling", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def uniform_sigma(exact: BoostTargets):
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = 0.0
    return exact.sigma(table)

def opening_rows(exact: BoostTargets, sigma) -> np.ndarray:
    """Seat 0's first-decision rows the deal set reaches (public point 0 is seat 0's opening decision)."""
    offsets = row_offsets()
    rows = np.arange(offsets[0], offsets[1])
    return rows[exact.arrivals(sigma, seat=0, rows=rows) > 0]

def test_hand_only_samples_the_hand_and_enumerates_everything_below(ceiling):
    assert ceiling.HAND_ONLY == Sampling(
        opponent_range=1, board_cards=None, opponent_draws=None, hero_draws=None, opponent_actions=None
    )
    assert not ceiling.HAND_ONLY.is_exact
    assert ceiling.WALK == Sampling(opponent_range=1)

def test_hand_only_play_outs_agree_when_the_opponent_can_hold_one_hand(ceiling):
    exact = BoostTargets.build(holes=PINNED)
    sigma = uniform_sigma(exact)
    rows = opening_rows(exact, sigma)[:3]
    first = exact.targets(sigma, seat=0, rows=rows, sampling=ceiling.HAND_ONLY, seed=1, t=1)[0]
    second = exact.targets(sigma, seat=0, rows=rows, sampling=ceiling.HAND_ONLY, seed=2, t=1)[0]
    # One opponent hole to draw from and nothing else sampled: the only source of spread is gone.
    np.testing.assert_allclose(first, second)
    walk = exact.targets(sigma, seat=0, rows=rows, sampling=ceiling.WALK, seed=1, t=1)[0]
    assert not np.allclose(walk, first)  # the walk's own sample still draws the deck and the opponent's line

def test_decompose_splits_the_walk_samples_variance_into_the_hand_and_what_sits_below(ceiling):
    exact = BoostTargets.build(holes=WIDE)
    sigma = uniform_sigma(exact)
    rows = opening_rows(exact, sigma)[:3]
    out = ceiling.decompose(exact, sigma, seat=0, rows=rows, playouts=6, seed=11, t=1)
    assert out["rows"].shape == out["total"].shape == out["hand"].shape == out["removable"].shape == (3,)
    np.testing.assert_allclose(out["removable"], out["total"] - out["hand"])
    assert (out["total"] >= 0).all() and (out["hand"] >= 0).all()
    assert (out["arrival"] > 0).all()
    # One source alone, the rest exact: a variance per source, same shape.
    assert set(out["sources"]) == set(ceiling.SOURCES)
    for variance in out["sources"].values():
        assert variance.shape == (3,) and (variance >= 0).all()

def test_variance_of_play_outs_is_summed_over_the_columns(ceiling):
    draws = np.zeros((4, 2, 4))  # (playouts, rows, columns)
    draws[:, 0, 0] = [1.0, 3.0, 1.0, 3.0]  # variance 4/3 (ddof 1)
    draws[:, 0, 1] = [0.0, 2.0, 0.0, 2.0]  # variance 4/3
    np.testing.assert_allclose(ceiling.spread(draws), [8 / 3, 0.0])

def test_stage_of_rows_names_each_points_stage(ceiling):
    offsets = row_offsets()
    points = public_decision_points(POT_LIMIT_26)
    stage = ceiling.stage_of_rows(offsets[:-1])
    for p, point in enumerate(points):
        expected = "round 2" if point.board_cards == 2 else "draw" if point.is_draw_decision else "round 1"
        assert stage[p] == expected

def test_summary_weights_the_removable_share_by_each_stages_leak(ceiling):
    stage = np.array(["round 1", "round 1", "round 2", "round 2"])
    measured = {
        "total": np.array([4.0, 4.0, 10.0, 10.0]),
        "hand": np.array([1.0, 1.0, 9.0, 9.0]),
        "removable": np.array([3.0, 3.0, 1.0, 1.0]),
        "arrival": np.ones(4),
        "sources": {},
    }
    leak = {"round 1": 0.2, "draw": 0.0, "round 2": 0.4}
    out = ceiling.summary(stage, measured, leak)
    assert out["by_stage"]["round 1"]["n"] == 2
    assert out["by_stage"]["round 1"]["share_removable"] == pytest.approx(0.75)
    assert out["by_stage"]["round 2"]["share_removable"] == pytest.approx(0.1)
    assert out["by_stage"]["draw"]["n"] == 0
    # (0.2 · 0.75 + 0.4 · 0.1) / 0.6
    assert out["share_removable_leak_weighted"] == pytest.approx((0.2 * 0.75 + 0.4 * 0.1) / 0.6)

def test_visited_rows_are_the_traversers_rows_of_plain_walks(ceiling):
    table = PackedTable.whole_game(POT_LIMIT_26)
    rows = ceiling.visited_rows(table, seed=3, walks=5, seat=0)
    offsets = row_offsets()
    assert rows.ndim == 1 and rows.size >= 5
    # Every walk visits seat 0's opening decision, whose rows are public point 0's.
    assert ((rows >= offsets[0]) & (rows < offsets[1])).sum() >= 5
    points = public_decision_points(POT_LIMIT_26)
    seats = np.array([p.player for p in points])
    at = np.searchsorted(offsets, rows, side="right") - 1
    assert (seats[at] == 0).all()

# ---------------------------------------------------------------------------
# The bucket schemes, measured by re-walking one deal
# ---------------------------------------------------------------------------

def test_rewalking_one_deal_reads_the_spread_below_the_row_and_a_zero_baseline_is_plain(ceiling):
    from drawmaha_solver.minidrawmaha.rules.game import MiniState
    from drawmaha_solver.minidrawmaha.rules.cards import DECK
    from drawmaha_solver.minidrawmaha.solver.baseline import new_baseline

    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = np.random.default_rng(4).standard_normal(table.cumulative_regret.size)
    root = MiniState(holes=(DECK[0:3], DECK[3:6]), settings=POT_LIMIT_26)
    plain_rows, plain = ceiling.rewalk_spread(table, root, seat=0, seed=9, rewalks=8, baseline=None)
    assert plain_rows.ndim == 1 and plain_rows.size == plain.size and plain_rows.size >= 1
    assert (plain >= 0).all()
    # The deal fixes both hands, and the first board card is still the deck's:
    # the re-walks land on seat 0's opening rows, one per board card they drew.
    offsets = row_offsets()
    opening = ((plain_rows >= offsets[0]) & (plain_rows < offsets[1])).sum()
    assert 1 <= opening <= 8
    zero_rows, zero = ceiling.rewalk_spread(table, root, seat=0, seed=9, rewalks=8, baseline=new_baseline("both", table))
    np.testing.assert_array_equal(zero_rows, plain_rows)
    assert zero.tobytes() == plain.tobytes()

def test_warming_a_baseline_moves_it_without_banking_a_regret(ceiling):
    from drawmaha_solver.minidrawmaha.solver.baseline import new_baseline

    table = PackedTable.whole_game(POT_LIMIT_26)
    before = table.cumulative_regret.copy()
    baseline = new_baseline("row", table)
    ceiling.warm_baseline(table, baseline, seed=1, walks=6)
    assert baseline.values.any()
    assert table.cumulative_regret.tobytes() == before.tobytes()
    assert not table.strategy_sum.any()
