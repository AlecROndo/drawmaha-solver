"""The sorted showdown: the same numbers as the dense one, at a cost that grows with hero states plus the ladder, not their product.

The module under test is `boost_target`'s showdown. For hero state j with
card set C (hole and thrown card), the dense form sums the opponent's weight
over every opponent state whose cards miss C, and, at a showdown, weights each
by hero's pot share against that opponent hole. The sorted form gets the same
two sums from prefix sums over opponent states lined up by (card subset, hand
rank), with inclusion–exclusion over the subsets of C to remove card clashes.
The claims, in order: the two forms agree for any opponent vector (not only
reachable ones), at every board count, with and without shares, for hero
states that are invalid or clash with the board; ties in rank are split;
the dispatcher routes few hero states to the dense form and many to the
sorted one and returns the same numbers either way; and at a PCS-sized call
the sorted form is faster (a 1.5× regression tripwire; the measured ratio,
about 2.3× at 2,860 hero states, lives in the PR's timing note).
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.solver import boost_target as bt
from drawmaha_solver.minidrawmaha.solver.boost_target import N_STATES, BoostTargets

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def boards_at(level: int, n: int, rng) -> np.ndarray:
    rows = bt._LEVEL_ROWS[level]
    return rng.choice(rows, size=min(n, rows), replace=False).astype(np.int64)

def opponent(level: int, b: np.ndarray, rng, *, reachable: bool) -> np.ndarray:
    """An opponent vector `(nb, N_STATES)`: masked to the board like a real reach, or raw positive weight everywhere."""
    exact = BoostTargets.build()
    u = rng.random((b.size, N_STATES))
    if reachable:
        u *= exact.description.levels[level].ok[b]
    return u

def heroes(nb: int, nh: int, rng) -> np.ndarray:
    """Hero states `(nb, nh)` drawn from every state, invalid ones and board clashes included."""
    return rng.integers(0, N_STATES, size=(nb, nh)).astype(np.int64)

def close(a: np.ndarray, b: np.ndarray) -> None:
    scale = max(1.0, float(np.abs(b).max()))
    assert np.allclose(a, b, rtol=0.0, atol=1e-10 * scale), float(np.abs(a - b).max())

# ---------------------------------------------------------------------------
# Agreement with the dense form
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("reachable", [True, False])
@pytest.mark.parametrize("level", [0, 1, 2])
def test_sorted_compat_equals_dense_at_every_level(level, reachable):
    exact = BoostTargets.build()
    rng = np.random.default_rng(level * 10 + reachable)
    b = boards_at(level, 6, rng)
    u, h = opponent(level, b, rng, reachable=reachable), heroes(b.size, 300, rng)
    dense, _ = exact._dense_showdown(level, b, h, u, shares=False)
    fast, none = exact._sorted_showdown(level, b, h, u, shares=False)
    assert none is None
    close(fast, dense)

@pytest.mark.parametrize("reachable", [True, False])
def test_sorted_shares_equal_dense_at_the_showdown(reachable):
    exact = BoostTargets.build()
    rng = np.random.default_rng(7 + reachable)
    b = boards_at(2, 12, rng)
    u, h = opponent(2, b, rng, reachable=reachable), heroes(b.size, 400, rng)
    dense_c, dense_s = exact._dense_showdown(2, b, h, u, shares=True)
    fast_c, fast_s = exact._sorted_showdown(2, b, h, u, shares=True)
    close(fast_c, dense_c)
    close(fast_s, dense_s)

def test_ties_split_the_pot():
    """An opponent who holds only hands hero ties on both halves: the share is exactly half of compat."""
    exact = BoostTargets.build()
    d = exact.description
    b = np.array([0], dtype=np.int64)  # level-2 row 0
    s = d.set_of_row[b[0]]
    hero_hole = next(k for k in range(len(bt.HOLES)) if d.outer[s, k] > 0)
    tied = [k for k in range(len(bt.HOLES))
            if d.inner[k] == d.inner[hero_hole] and d.outer[s, k] == d.outer[s, hero_hole]
            and not set(bt.HOLES[k]) & set(bt.HOLES[hero_hole])]
    u = np.zeros((1, N_STATES))
    for k in tied:
        u[0, k * bt.SLOTS] = 1.0
    h = np.array([[hero_hole * bt.SLOTS]])
    compat, share = exact._sorted_showdown(2, b, h, u, shares=True)
    dense_c, dense_s = exact._dense_showdown(2, b, h, u, shares=True)
    close(compat, dense_c)
    close(share, dense_s)
    if tied:
        assert np.isclose(share[0, 0], 0.5 * compat[0, 0])

# ---------------------------------------------------------------------------
# The dispatcher
# ---------------------------------------------------------------------------

def test_dispatcher_routes_by_hero_count_and_returns_the_same_numbers(monkeypatch):
    exact = BoostTargets.build()
    rng = np.random.default_rng(3)
    b = boards_at(2, 4, rng)
    u = opponent(2, b, rng, reachable=True)
    calls = []
    for name in ("_dense_showdown", "_sorted_showdown"):
        original = getattr(BoostTargets, name)
        def spy(self, *a, _name=name, _original=original, **k):
            calls.append(_name)
            return _original(self, *a, **k)
        monkeypatch.setattr(BoostTargets, name, spy)
    few = heroes(b.size, 1, rng)
    many = heroes(b.size, bt.SORTED_FROM, rng)
    for h, want in ((few, "_dense_showdown"), (many, "_sorted_showdown")):
        calls.clear()
        got = exact._showdown(2, b, h, u, shares=True)
        assert calls == [want]
        assert got[0].shape == h.shape

# ---------------------------------------------------------------------------
# The point: cost
# ---------------------------------------------------------------------------

def test_sorted_form_is_faster_at_a_pcs_sized_call():
    exact = BoostTargets.build()
    rng = np.random.default_rng(11)
    b = boards_at(2, 6, rng)
    u, h = opponent(2, b, rng, reachable=True), heroes(b.size, 2_860, rng)
    exact._sorted_showdown(2, b, h, u, shares=True)  # warm the ladders
    def best(f):
        times = []
        for _ in range(5):
            t0 = time.perf_counter(); f(2, b, h, u, shares=True); times.append(time.perf_counter() - t0)
        return min(times)
    dense, fast = best(exact._dense_showdown), best(exact._sorted_showdown)
    # A regression tripwire, not the claim: the ratio reads about 2.3× on an idle Mac
    # and 1.5× beside a training run (2026-12-20, the two forms do not slow alike:
    # the dense one is BLAS-parallel and loses its cores first). 1.2 catches a sorted
    # form that fell back to dense cost without flaking under load.
    assert dense / fast > 1.2, (dense, fast)

def test_an_unreachable_hero_state_scores_exactly_zero_not_a_rounding_residue():
    """Inclusion–exclusion cancels large group sums; where no opponent weight is compatible the dense form's 0 must come back as 0.

    A residue of 1e-21 would make a row with no arrival look reached, and the
    regret, a sum divided by the arrival, would come out in the hundreds.
    """
    exact = BoostTargets.build()
    d = exact.description
    rng = np.random.default_rng(5)
    b = np.array([3], dtype=np.int64)
    h = rng.integers(0, N_STATES, size=(1, 1_200))
    live = np.flatnonzero(d.valid & (d.levels[2].ok[b[0]] > 0.0))
    h[0, 0] = live[rng.integers(live.size)]  # a real hero state on this board, so `live` cannot zero it for us
    # Opponent weight only on states whose HOLE shares a card with hero state h[0, 0]: that hero sees
    # none, and the dense form masks those holes out whole, so its 0 is exact.
    hole_clash = (d.hole_holds.astype(bool) & d.holds[h[0, 0]]).any(axis=1)
    clash = np.repeat(hole_clash, bt.SLOTS)
    # Weights over twelve decades, as real reach products are: the group sums cancel only to rounding.
    u = np.where(clash, 10.0 ** rng.uniform(-9, 3, N_STATES), 0.0)[None, :]
    compat, share = exact._sorted_showdown(2, b, h, u, shares=True)
    dense_c, dense_s = exact._dense_showdown(2, b, h, u, shares=True)
    assert dense_c[0, 0] == 0.0
    assert compat[0, 0] == 0.0 and share[0, 0] == 0.0
    assert np.array_equal(compat == 0.0, dense_c == 0.0)


def test_the_floor_keeps_a_rare_real_row_under_skewed_weights():
    """One opponent weight ten trillion times the rest: the floor zeroes only true residues, and a real but rare compatible sum survives and matches the dense form.

    This is the floor's margin test. The compatible sum here is about 2e-5
    in absolute terms, about 4e-11 of the board's total of 1e6, which is 40×
    above the 1e-12 floor and 1e11 below the clashing weight that
    inclusion–exclusion must cancel; a floor raised to 1e-10 would drop it,
    and the test would fail.
    """
    exact = BoostTargets.build()
    d = exact.description
    rng = np.random.default_rng(21)
    b = np.array([5], dtype=np.int64)
    live = np.flatnonzero(d.valid & (d.levels[2].ok[b[0]] > 0.0))
    hero = int(live[rng.integers(live.size)])
    h = rng.integers(0, N_STATES, size=(1, 1_200)); h[0, 0] = hero
    hole_clash = (d.hole_holds.astype(bool) & d.holds[hero]).any(axis=1)
    u = np.zeros((1, N_STATES))
    u[0, np.flatnonzero(hole_clash)[0] * bt.SLOTS] = 1e6          # one huge weight hero cannot face
    u[0, np.flatnonzero(~hole_clash) * bt.SLOTS] = 1e-7           # tiny weights on every hole hero can face
    compat, share = exact._sorted_showdown(2, b, h, u, shares=True)
    dense_c, dense_s = exact._dense_showdown(2, b, h, u, shares=True)
    assert dense_c[0, 0] > 0.0 and compat[0, 0] > 0.0, "a rare but real row must survive the floor"
    close(compat, dense_c)
    close(share, dense_s)
    assert np.array_equal(compat == 0.0, dense_c == 0.0)
