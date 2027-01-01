"""The spot target: one shared play-out per public spot, a boosted row for every hero row there, each equal to its per-row target.

The module under test is `boost_target`'s PCS form. A public spot is a
public point and the suit pattern of its board; its physical boards are the
three or six relabellings of one board, and every physical entry of every
key with that pattern lies on them. So one call that carries every live
hero state on those boards, folded back through the key map, is the per-row
target of every row of the spot at once. The claims, in order: the spots
partition the table and each lies on its relabelled boards; under `EXACT`
the spot target equals the per-row target row for row, in the full game
and in a restricted one where a key's entries face different ranges (so
every physical entry is folded, not a representative); the arrival is the
per-row arrival under any sampling; a sampled spot target is unbiased per
row, pooled over the spot's rows, with the board card, both seats'
replacements and the opponent's actions drawn once for the whole spot; a
spot's sample depends on (seed, t, seat, spot) alone and is not the per-row
stream's; the other seat's spot, a range count and an unnamed seed are
refused; and one spot call costs a fraction of its rows' per-row calls,
which is the whole point (stage 0's gate, recorded on every run).

Helpers are restated rather than imported from other test modules, as the
suite's rule has it.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.rules.cards import SUIT_RELABELLINGS, parse_cards, relabel
from drawmaha_solver.minidrawmaha.rules.enumeration import PublicPoint, private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.game import InfoSet, canonical_picture
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import (
    EXACT,
    BoostTargets,
    Sampling,
    Spot,
    board_pattern,
    board_row,
    spot_of_row,
    spots,
)
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

# ---------------------------------------------------------------------------
# Helpers (restated)
# ---------------------------------------------------------------------------

def key_on(point: PublicPoint, private) -> InfoSet:
    hole, discarded, board = private
    return InfoSet(
        player=point.player, hole=hole, discarded=discarded, board=board,
        draws=point.draws, betting=point.betting,
        settings=POT_LIMIT_26,
    )

def shape_of(point: PublicPoint):
    return private_keys(board_cards=point.board_cards, discards=point.discards)

def positive_table(seed: int) -> PackedTable:
    """The whole game with regrets in (0.05, 1.05): every action has positive probability, so nothing below a row prunes."""
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = 0.05 + np.random.default_rng(seed).random(table.cumulative_regret.size)
    return table

def rows_at(table: PackedTable, keys) -> np.ndarray:
    return np.asarray([table.row_of(key) for key in keys], dtype=np.int64)

def canonical_key(private):
    hole, thrown, board = private
    return canonical_picture(tuple(sorted(hole)), tuple(sorted(thrown)), board)

def first_point(**want) -> int:
    """The index of the first public point whose fields match `want`."""
    points = public_decision_points(POT_LIMIT_26)
    return next(p for p, point in enumerate(points) if all(getattr(point, k) == v for k, v in want.items()))

def spot_at(point: int, pattern: tuple) -> Spot:
    return next(s for s in spots() if s.point == point and s.pattern == pattern)

def per_row(exact, sigma, *, seat, rows, sampling=EXACT, seed=None, t=None):
    return exact.targets(sigma, seat=seat, rows=rows, sampling=sampling, seed=seed, t=t)

def assert_pooled_fair(z: np.ndarray) -> None:
    """The z of many rows, pooled: mean within 4/√n of 0, mean of z² within 4√(2/n) of 1 (restated from test_boost_target)."""
    n = z.size
    assert abs(np.mean(z)) < 4 / np.sqrt(n), (n, np.mean(z))
    assert abs(np.mean(z**2) - 1.0) < 4 * np.sqrt(2 / n), (n, np.mean(z**2))

# A seat-0 hole in two suit frames against an opponent set not closed under
# that relabelling, so a key's two physical entries face different ranges
# and the sum over entries is load-bearing (restated from test_boost_target).
SMALL = (
    [parse_cards("2c 3c 5d"), parse_cards("2d 3d 5c")],
    [parse_cards("2d 4h 6h"), parse_cards("3h 4c 4d"), parse_cards("2c 2h 6c")],
)

# ---------------------------------------------------------------------------
# The spots
# ---------------------------------------------------------------------------

def test_board_pattern_is_the_ranks_and_whether_two_cards_are_suited():
    assert board_pattern(parse_cards("4c")) == (2,)
    assert board_pattern(parse_cards("4c 6c")) == (2, 4, 1)
    assert board_pattern(parse_cards("6c 4d")) == (4, 2, 0)
    assert board_pattern(parse_cards("4c 4d")) == (2, 2, 0)
    for frame in SUIT_RELABELLINGS:
        assert board_pattern(relabel(frame, parse_cards("4c 6c"))) == (2, 4, 1)

def test_spots_partition_the_table_and_each_lies_on_its_relabelled_boards():
    exact = BoostTargets.build()
    points = public_decision_points(POT_LIMIT_26)
    all_spots = spots()
    of_row = spot_of_row()
    # One card out: five ranks a point; two out: 45 ordered patterns a point.
    assert len(all_spots) == sum(5 if point.board_cards == 1 else 45 for point in points) == 5_185
    assert of_row.shape == (len(PackedTable.whole_game(POT_LIMIT_26)),) and (of_row >= 0).all()
    covered = np.concatenate([s.rows for s in all_spots])
    assert np.array_equal(np.sort(covered), np.arange(of_row.size))
    for spot in all_spots[::97]:
        assert spot.index == all_spots.index(spot) and (of_row[spot.rows] == spot.index).all()
        point = points[spot.point]
        shape = (point.board_cards, point.discards)
        offset = exact.description.row_offset[spot.point]
        boards = set()
        for row in spot.rows.tolist():
            entry_boards, _ = exact.entries_of(shape, row - int(offset))
            boards.update(entry_boards.tolist())
        assert boards == set(spot.boards.tolist())
        # The boards are the images of one board under the six relabellings, no more.
        keys = shape_of(point)
        board = keys[int(spot.rows[0]) - int(offset)][2]
        images = {board_row(relabel(frame, board)) for frame in SUIT_RELABELLINGS}
        assert images == set(spot.boards.tolist())
        assert all(board_pattern(keys[r - int(offset)][2]) == spot.pattern for r in spot.rows.tolist())

# ---------------------------------------------------------------------------
# Exact: the spot target is the per-row target, row for row
# ---------------------------------------------------------------------------

ROUND_TWO = [
    ("stood pat, seat 0", dict(player=0, board_cards=2, discards=0), (1, 1, 0)),
    ("stood pat, seat 1", dict(player=1, board_cards=2, discards=0), (0, 3, 1)),
    ("after a throw, seat 0", dict(player=0, board_cards=2, discards=1), (2, 4, 0)),
    ("after a throw, seat 1", dict(player=1, board_cards=2, discards=1), (4, 4, 0)),
]

@pytest.mark.parametrize(("want", "pattern"), [c[1:] for c in ROUND_TWO], ids=[c[0] for c in ROUND_TWO])
def test_an_exact_spot_target_equals_the_exact_per_row_target_in_the_full_game(want, pattern):
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    spot = spot_at(first_point(**want), pattern)
    seat = want["player"]
    rows, regret, arrival = exact.spot_targets(sigma, seat=seat, spot=spot.index, sampling=EXACT)
    assert np.array_equal(rows, spot.rows)
    want_regret, want_arrival = per_row(exact, sigma, seat=seat, rows=rows)
    assert (want_arrival > 0).all()
    np.testing.assert_allclose(arrival, want_arrival, rtol=1e-9, atol=0)
    np.testing.assert_allclose(regret, want_regret, rtol=1e-9, atol=1e-12)
    assert not regret[:, len(public_decision_points(POT_LIMIT_26)[spot.point].actions):].any()

def test_an_exact_spot_target_folds_every_physical_entry_in_a_restricted_game():
    # SMALL's seat-0 keys stand for two physical entries that face different
    # opponent ranges; a spot call that read one entry per key, or one board,
    # would differ from the per-row sum. Both the round-1 opening spot and the
    # draw spot below it are checked, for both seats where reachable.
    exact = BoostTargets.build(holes=SMALL)
    table = positive_table(4)
    sigma = exact.sigma(table)
    points = public_decision_points(POT_LIMIT_26)
    checked = 0
    for seat, board in ((0, "4c"), (1, "4c"), (0, "6d"), (1, "3h")):
        hero = SMALL[seat][0]
        opening = first_point(player=seat, board_cards=1, is_draw_decision=False, betting=((),) if seat == 0 else ((points[1].betting[0][0],),))
        key = key_on(points[opening], canonical_key((hero, (), parse_cards(board))))
        spot = spots()[int(spot_of_row()[table.row_of(key)])]
        rows, regret, arrival = exact.spot_targets(sigma, seat=seat, spot=spot.index, sampling=EXACT)
        want_regret, want_arrival = per_row(exact, sigma, seat=seat, rows=rows)
        assert (arrival > 0).sum() >= 1 and (arrival == 0).any(), "a restricted deal reaches some rows of the spot and not others"
        np.testing.assert_allclose(arrival, want_arrival, rtol=1e-9, atol=1e-15)
        np.testing.assert_allclose(regret, want_regret, rtol=1e-9, atol=1e-12)
        checked += 1
    assert checked == 4

# ---------------------------------------------------------------------------
# Sampled: the arrival is exact, every row unbiased, draws shared across the spot
# ---------------------------------------------------------------------------

def test_the_spot_arrival_is_the_per_row_arrival_under_any_sampling():
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    spot = spot_at(first_point(player=0, board_cards=2, discards=0), (1, 1, 0))
    _, _, exact_arrival = exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=EXACT)
    _, _, sampled_arrival = exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(), seed=0, t=1)
    assert np.array_equal(exact_arrival, sampled_arrival)
    np.testing.assert_allclose(exact_arrival, exact.arrivals(sigma, seat=0, rows=spot.rows), rtol=1e-9, atol=0)

def test_a_sampled_spot_target_is_unbiased_at_every_row_pooled_over_a_round_two_spot():
    # 286 rows, each one play-out per seed under the walk's own sampling; the
    # per-row z pooled over the spot (mean within 4/√286 of zero) is the sharp
    # bias test, as the per-row module's own sampled tests have it.
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    spot = spot_at(first_point(player=0, board_cards=2, discards=0), (1, 1, 0))
    _, want, _ = exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=EXACT)
    n = 120
    draws = np.stack([exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(), seed=0, t=s)[1] for s in range(n)])
    width = len(public_decision_points(POT_LIMIT_26)[spot.point].actions)
    spread = draws[:, :, :width].std(axis=0, ddof=1)
    live = spread > 1e-9
    assert live.mean() > 0.9, "the sampled sources barely moved the spot's rows"
    z = (draws[:, :, :width].mean(axis=0) - want[:, :width])[live] / (spread[live] / np.sqrt(n))
    assert_pooled_fair(z)

def test_a_sampled_spot_target_is_unbiased_at_a_draw_spot_where_the_board_card_is_shared():
    # A draw spot in the SMALL game: the second board card, the hero's and the
    # opponent's replacements and the opponent's actions are each drawn once
    # for the whole spot; every reachable row must still average to its exact
    # target. Seat 1's draw after seat 0 stood pat, the row the per-row tests use.
    exact = BoostTargets.build(holes=SMALL)
    table = positive_table(4)
    sigma = exact.sigma(table)
    points = public_decision_points(POT_LIMIT_26)
    draw = next(p for p, point in enumerate(points) if point.player == 1 and point.is_draw_decision and point.draws[0].count == 0)
    key = key_on(points[draw], canonical_key((SMALL[1][0], (), parse_cards("4c"))))
    spot = spots()[int(spot_of_row()[table.row_of(key)])]
    _, want, arrival = exact.spot_targets(sigma, seat=1, spot=spot.index, sampling=EXACT)
    reached = arrival > 0
    assert reached.sum() >= 2
    n = 300
    draws = np.stack([exact.spot_targets(sigma, seat=1, spot=spot.index, sampling=Sampling(), seed=0, t=s)[1] for s in range(n)])
    width = len(points[draw].actions)
    spread = draws[:, reached, :width].std(axis=0, ddof=1)
    live = spread > 1e-9
    assert live.any()
    z = (draws[:, reached, :width].mean(axis=0) - want[reached, :width])[live] / (spread[live] / np.sqrt(n))
    assert (np.abs(z) < 4.5).all(), z
    # Unreached rows are zero, never NaN.
    assert not draws[:, ~reached].any() and np.isfinite(draws).all()

def test_a_spot_sample_depends_on_seed_t_seat_and_spot_only_and_is_not_the_per_row_stream():
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    spot = spot_at(first_point(player=0, board_cards=2, discards=0), (1, 1, 0))
    at = lambda **kw: exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(), **kw)[1]
    first = at(seed=1, t=5)
    assert np.array_equal(first, at(seed=1, t=5))
    assert not np.array_equal(first, at(seed=1, t=6))
    assert not np.array_equal(first, at(seed=2, t=5))
    # Its own stream, not the rows': the per-row call at the same (seed, t) is a different sample.
    rows = spot.rows
    assert not np.array_equal(first, per_row(exact, sigma, seat=0, rows=rows, sampling=Sampling(), seed=1, t=5)[0])
    # Under EXACT the draws are never touched, so seed and t are not needed.
    assert np.array_equal(exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=EXACT)[1],
                          exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=EXACT, seed=3, t=3)[1])

def test_the_other_seats_spot_a_range_count_and_an_unnamed_seed_are_refused():
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    spot = spot_at(first_point(player=0, board_cards=2, discards=0), (1, 1, 0))
    with pytest.raises(ValueError, match="seat 0"):
        exact.spot_targets(sigma, seat=1, spot=spot.index, sampling=EXACT)
    with pytest.raises(ValueError, match="opponent_range"):
        exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(opponent_range=1), seed=0, t=0)
    with pytest.raises(ValueError, match="seed"):
        exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(), t=0)
    with pytest.raises(IndexError, match="spot"):
        exact.spot_targets(sigma, seat=0, spot=len(spots()), sampling=EXACT)
    with pytest.raises(TypeError, match="Sampling"):
        exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=None)

# ---------------------------------------------------------------------------
# Cost: the gate of stage 0, recorded on every run
# ---------------------------------------------------------------------------

def test_one_spot_call_costs_a_fraction_of_its_rows_per_row_calls():
    # Under the walk's sampling against a table where nothing prunes. Twelve
    # rows of each spot are timed per row and scaled to the spot's row count;
    # the ratio is the speedup, printed. The 3× floor is a regression
    # tripwire, not the claim (39–73× measured 2026-12-18): it catches a spot
    # call that fell back to per-row cost, and a busy laptop cannot cross it
    # since both sides slow alike.
    exact = BoostTargets.build()
    table = positive_table(3)
    sigma = exact.sigma(table)
    cases = [
        ("round 1", first_point(player=0, board_cards=1, is_draw_decision=False), (2,)),
        ("draw", first_point(player=0, board_cards=1, is_draw_decision=True), (2,)),
        ("round 2, stood pat", first_point(player=0, board_cards=2, discards=0), (1, 1, 0)),
        ("round 2, after a throw", first_point(player=0, board_cards=2, discards=1), (1, 1, 0)),
    ]
    lines = []
    for name, point, pattern in cases:
        spot = spot_at(point, pattern)
        sample = np.sort(np.random.default_rng(0).choice(spot.rows, size=12, replace=False))
        per_row(exact, sigma, seat=0, rows=sample[:1], sampling=Sampling(), seed=0, t=0)  # warm
        started = time.perf_counter()
        per_row(exact, sigma, seat=0, rows=sample, sampling=Sampling(), seed=0, t=0)
        row_s = (time.perf_counter() - started) / sample.size
        started = time.perf_counter()
        exact.spot_targets(sigma, seat=0, spot=spot.index, sampling=Sampling(), seed=0, t=0)
        spot_s = time.perf_counter() - started
        speedup = row_s * spot.rows.size / spot_s
        lines.append(f"{name:>22}: {spot.rows.size:5d} rows, {row_s * 1e3:6.1f} ms a row, {spot_s * 1e3:7.1f} ms the spot, {speedup:6.1f}x")
        assert speedup > 3.0, (name, row_s, spot_s)
    print("\nspot target against per-row targets, the walk's sampling, a positive table:\n" + "\n".join(lines))
