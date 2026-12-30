"""The variance check: σ_b² against σ_w² / (K · p) at a mark's targeted rows.

On the restricted deal of `tests/deepcfr/test_boost.py` (restated: test
modules never import one another), seat 0 holding one hole against any
opponent, so the boost oracle is cheap to build and seat 0's opening rows
are reached by every walk.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.boost import Boost
from drawmaha_solver.deepcfr.reservoir import TARGET_WIDTH
from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.targeting import TargetSet, TargetSpec, row_offsets
from drawmaha_solver.deepcfr.train import DeepConfig, run_deep
from drawmaha_solver.minidrawmaha.rules.cards import parse_cards
from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import HOLES, BoostTargets
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deepcfr" / "targeting_variance.py"
WIDE = ([parse_cards("2c 3c 5d")], list(HOLES))

@pytest.fixture(scope="module")
def variance():
    spec = importlib.util.spec_from_file_location("targeting_variance", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

@pytest.fixture(scope="module")
def exact():
    return BoostTargets.build(holes=WIDE)

def opening_rows(exact, sigma) -> np.ndarray:
    """Seat 0's first-decision rows the restricted deal reaches (one key per live first board card)."""
    offsets = row_offsets()  # public point 0 is seat 0's opening decision
    rows = np.arange(offsets[0], offsets[1])
    return rows[exact.arrivals(sigma, seat=0, rows=rows) > 0]

def test_the_range_sum_removes_the_hands_share_of_the_noise_at_an_opening_row(variance, exact):
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = 0.0  # uniform σ
    sigma = exact.sigma(table)
    rows = opening_rows(exact, sigma)[:3]
    out = variance.ratios(exact, sigma, seat=0, rows=rows, walks=40, playouts=24, seed=7, t=1)
    assert out["reached"].all() and np.allclose(out["arrival"], 1 / 12)
    # One dealt hand is noisier than the whole range summed: σ_w² > σ_b² at every row.
    assert (out["sigma_w2"] > out["sigma_b2"]).all()
    np.testing.assert_allclose(out["ratio"], out["sigma_b2"] / (out["sigma_w2"] / (40 * out["arrival"])))
    # The ratio is linear in K: twice the walks, twice the walk samples to average, twice the ratio.
    twice = variance.ratios(exact, sigma, seat=0, rows=rows, walks=80, playouts=24, seed=7, t=1)
    np.testing.assert_allclose(twice["ratio"], 2 * out["ratio"])

def test_a_row_the_walk_cannot_reach_reads_nan_and_is_not_counted(variance, exact):
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = 0.0
    sigma = exact.sigma(table)
    offsets = row_offsets()
    rows = np.arange(offsets[0], offsets[1])
    unreached = rows[exact.arrivals(sigma, seat=0, rows=rows) == 0][:2]
    assert unreached.size == 2  # the other holes' keys
    out = variance.ratios(exact, sigma, seat=0, rows=unreached, walks=40, playouts=4, seed=1, t=1)
    assert not out["reached"].any() and np.isnan(out["ratio"]).all()
    stage = variance.stage_of_rows(unreached)
    assert (stage == "round 1").all()
    assert variance.summary(stage, out)["round 1"] == {
        "n": 0, "median_ratio": None, "share_under_one": None, "geomean_b2_over_w2": None,
        "zero_sigma_b2": 0, "zero_sigma_w2": 0, "zero_both": 0,
    }

def test_fewer_than_two_playouts_are_refused(variance, exact):
    with pytest.raises(ValueError, match="playouts"):
        variance.ratios(exact, "σ", seat=0, rows=np.array([0]), walks=1, playouts=1, seed=0, t=1)

def test_the_summary_counts_rows_under_one_per_stage(variance):
    # The settled rows: a draw row the range play-out settles exactly (σ_b² = 0, the boost's best case, ratio 0), a
    # round-2 row like it beside two ordinary ones, a round-1 row the walk settles and the boost does not (σ_w² = 0,
    # the walk's best case, ratio ∞), and a round-1 tie both settle (ratio 1).
    stage = np.array(["round 1", "round 1", "draw", "round 2", "round 2", "draw", "round 2", "round 1", "round 1"])
    measured = {
        "ratio": np.array([0.5, 2.0, np.nan, 0.1, 0.2, 0.0, 0.0, np.inf, 1.0]),
        "reached": np.array([True, True, False, True, True, True, True, True, True]),
        "sigma_b2": np.array([1.0, 4.0, 1.0, 1.0, 4.0, 0.0, 0.0, 2.0, 0.0]),
        "sigma_w2": np.array([4.0, 4.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0]),
    }
    out = variance.summary(stage, measured)
    # Round 1: ratios 0.5, 2, ∞, 1 → median 1.5, one of four under 1; the geometric mean is the two ordinary rows' √(1/4 · 1).
    assert out["round 1"] == {"n": 4, "median_ratio": 1.5, "share_under_one": 0.25, "geomean_b2_over_w2": pytest.approx(0.5),
                              "zero_sigma_b2": 1, "zero_sigma_w2": 2, "zero_both": 1}  # the tie is in all three counts
    # A stage whose only reached row has σ_b² = 0: counted, in the median and the share, no geometric mean to take.
    assert out["draw"] == {"n": 1, "median_ratio": 0.0, "share_under_one": 1.0, "geomean_b2_over_w2": None,
                           "zero_sigma_b2": 1, "zero_sigma_w2": 0, "zero_both": 0}
    # The zero row is in n, the median and the share, and out of the geometric mean, which stays the other two's.
    assert out["round 2"] == {"n": 3, "median_ratio": pytest.approx(0.1), "share_under_one": 1.0,
                              "geomean_b2_over_w2": pytest.approx(2.0), "zero_sigma_b2": 1, "zero_sigma_w2": 0, "zero_both": 0}
    # A stage the walk settles outright: the median is ∞, written as None.
    walk = variance.summary(np.array(["draw", "draw"]), {
        "ratio": np.array([np.inf, np.inf]), "reached": np.array([True, True]),
        "sigma_b2": np.array([1.0, 2.0]), "sigma_w2": np.array([0.0, 0.0]),
    })
    assert walk["draw"] == {"n": 2, "median_ratio": None, "share_under_one": 0.0, "geomean_b2_over_w2": None,
                            "zero_sigma_b2": 0, "zero_sigma_w2": 2, "zero_both": 0}

def test_the_figures_corner_note_tells_a_tie_from_the_rows_one_sampling_settled(variance):
    rows = [
        {"sigma_b2": 1.0, "sigma_w2": 2.0},  # drawn
        {"sigma_b2": 0.0, "sigma_w2": 2.0},  # the boost's samples settled: ratio 0
        {"sigma_b2": 1.0, "sigma_w2": 0.0},  # the walk's: ratio ∞
        {"sigma_b2": 0.0, "sigma_w2": 0.0},  # both: a tie at 1, in neither of the other two counts
    ]
    assert variance.off_axis_note(rows) == (
        "off the axis — the walk's samples settled 1 (ratio ∞), the boost's 1 (ratio 0), ties 1 (ratio 1)"
    )
    assert variance.off_axis_note(rows[:1]) is None

class SettledOracle:
    """A stand-in `BoostTargets`: at row 0 the walk's sample is exact and the range's is not; at row 1 both are exact; row 2 is unreached."""

    def targets(self, sigma, *, seat, rows, sampling, seed, t):
        walk = sampling.opponent_range == 1
        draws = np.zeros((rows.size, TARGET_WIDTH))
        draws[:, 0] = [3.0, 3.0, 3.0]
        if not walk:
            draws[0, 0] += (seed % 2) - 0.5  # the range play-out at row 0 moves with the seed
        return draws, np.array([0.2, 0.2, 0.0])

def test_a_row_either_sampling_settles_is_kept_with_the_walks_as_infinite_and_a_tie_as_one(variance):
    out = variance.ratios(SettledOracle(), "σ", seat=0, rows=np.array([5, 6, 7]), walks=10, playouts=4, seed=0, t=1)
    assert out["sigma_w2"][0] == 0 and out["sigma_b2"][0] > 0 and out["ratio"][0] == np.inf
    assert out["sigma_w2"][1] == 0 and out["sigma_b2"][1] == 0 and out["ratio"][1] == 1.0
    assert not out["reached"][2] and np.isnan(out["ratio"][2])

def test_sample_rows_takes_up_to_per_stage_of_each_stage(variance):
    offsets = row_offsets()
    points = public_decision_points(POT_LIMIT_26)
    r1 = 0  # seat 0's opening decision
    r2 = next(i for i, p in enumerate(points) if p.player == 0 and p.board_cards == 2)
    rows = np.concatenate([np.arange(offsets[r1], offsets[r1] + 4), np.arange(offsets[r2], offsets[r2] + 4)])
    spec = TargetSpec(granularity="infoset", alpha=0.0, budget=8, refresh=5)
    empty = np.zeros(0, dtype=np.int64)
    targets = TargetSet(spec=spec, built_at=1, rows=(rows, empty), weight=(np.ones(8), np.zeros(0)), groups=(rows, empty))
    picked = variance.sample_rows(targets, t=3, seat=0, seed=0, per_stage=2)
    assert picked.tolist() == [*rows[:2], *rows[4:6]]
    assert variance.sample_rows(targets, t=3, seat=1, seed=0, per_stage=2).size == 0

# ---------------------------------------------------------------------------
# A mark end to end
# ---------------------------------------------------------------------------

class FixedRefresher:
    """Seat 0's opening rows as an `infoset` set at every call."""

    def __init__(self, spec: TargetSpec, rows: np.ndarray) -> None:
        self.spec, self.rows = spec, rows

    def __call__(self, *, t, table, memories):
        empty = np.zeros(0, dtype=np.int64)
        return TargetSet(spec=self.spec, built_at=t, rows=(self.rows, empty), weight=(np.ones(self.rows.size), np.zeros(0)), groups=(self.rows, empty))

_ALLOWED: list = []

def restricted_deal(rng):
    from drawmaha_solver.minidrawmaha.rules.game import MiniState

    return MiniState(holes=_ALLOWED[int(rng.integers(len(_ALLOWED)))], settings=POT_LIMIT_26)

def test_main_writes_the_record_and_the_figure_for_a_marks_own_targets(variance, exact, tmp_path, monkeypatch):
    # A two-iteration boosted table run on the whole-game walk (K = 6, in-process), the fixed set
    # being seat 0's three opening rows under uniform σ; the check reads that set at the mark.
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = 0.0
    rows = opening_rows(exact, exact.sigma(table))[:3]
    spec = TargetSpec(granularity="infoset", alpha=0.0, budget=3, refresh=5)
    config = DeepConfig(seed=4, walks=6, workers=0, capacity=100_000, grid=(2,), target=spec)
    boost = Boost(FixedRefresher(spec, rows), exact=exact)
    out = tmp_path / "table-infoset-s4"
    run_deep(out, config, target=2, learner=TableLearner(capacity=config.capacity), log=lambda _: None, boost=boost, keep_nets=False)
    monkeypatch.setattr(variance.BoostTargets, "build", classmethod(lambda cls, holes=None: exact))
    variance.main([str(out), "--mark", "2", "--per-stage", "5", "--playouts", "6", "--out", str(tmp_path / "v.json"), "--figure", str(tmp_path / "v.png")])
    record = json.loads((tmp_path / "v.json").read_text())
    assert record["run"] == "table-infoset-s4" and record["mark"] == 2 and record["walks"] == 6 and record["playouts"] == 6
    assert record["spec"] == {"granularity": "infoset", "budget": 3, "round_two_only": False}
    assert [row["row"] for row in record["rows"]] == rows.tolist()
    assert all(row["seat"] == 0 and row["stage"] == "round 1" and row["ratio"] is not None for row in record["rows"])
    assert record["by_stage"]["round 1"]["n"] == 3 and record["by_stage"]["round 2"]["n"] == 0
    assert (tmp_path / "v.png").stat().st_size > 0

def test_a_plain_run_is_refused(variance, tmp_path):
    config = DeepConfig(seed=1, walks=2, workers=0, capacity=1_000, grid=(1,))
    run_deep(tmp_path / "table-none-s1", config, target=1, learner=TableLearner(capacity=1_000), log=lambda _: None, keep_nets=False)
    with pytest.raises(ValueError, match="no aim"):
        variance.measure_mark(tmp_path / "table-none-s1", 1, tier="table", per_stage=1, playouts=2)
