"""The table learner: LCFR's running bank over a memory that never evicts, for the race's table tier.

It must write what `OracleLearner` writes — the oracle re-sums the whole
memory every phase, this one banks only the rows appended since its last
fit — to float precision, bank a row by t × weight × target, continue from
the model `write` last saw (a resume included), and refuse a memory that is
full, since once the reservoir evicts an appended-rows bank is wrong.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.boost import Boost
from drawmaha_solver.deepcfr.collect import Collector
from drawmaha_solver.deepcfr.reservoir import TARGET_WIDTH
from drawmaha_solver.deepcfr.table_learner import TableLearner, TableModel
from drawmaha_solver.deepcfr.targeting import TargetSet, TargetSpec, row_offsets
from drawmaha_solver.deepcfr.train import (
    MARKS,
    RESUME,
    DeepConfig,
    OracleLearner,
    load_run,
    mark_name,
    new_run,
    run_deep,
    step,
)
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.lockstep import _columns
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

SMALL = DeepConfig(seed=3, walks=4, workers=0, capacity=100_000)

# ---------------------------------------------------------------------------
# Against the oracle
# ---------------------------------------------------------------------------

def written(learner, iterations: int, config: DeepConfig = SMALL, *, boost=None) -> np.ndarray:
    """The regret slots after `iterations` plain iterations under `learner`, on a fresh table."""
    run = new_run(config)
    with Collector(seed=config.seed, workers=config.workers) as collector:
        for _ in range(iterations):
            step(run, collector, learner, boost=boost)
        learner.write(collector.table, tuple(run.nets))
        return collector.table.cumulative_regret.copy()

def test_the_table_learner_writes_what_the_oracle_writes_to_float_precision():
    oracle = written(OracleLearner(), 6)
    table = written(TableLearner(capacity=SMALL.capacity), 6)
    assert np.count_nonzero(oracle) > 1_000
    np.testing.assert_allclose(table, oracle, rtol=1e-9, atol=1e-12)

# ---------------------------------------------------------------------------
# The bank, row by row
# ---------------------------------------------------------------------------

def a_table() -> PackedTable:
    return PackedTable.whole_game(POT_LIMIT_26)

def columns_of(table: PackedTable, row: int) -> np.ndarray:
    widths = table.widths()
    starts = np.cumsum(widths) - widths
    return _columns(np.array([starts[row]]), np.array([widths[row]]))

def test_the_table_learner_banks_a_rows_weight():
    table = a_table()
    learner = TableLearner(capacity=10)
    learner.write(table, (None, None))  # the loop writes before it fits
    row = int(row_offsets()[0])  # seat 0's first row
    rows = np.array([row, row, row], dtype=np.int32)
    t = np.array([2, 2, 2], dtype=np.int32)
    targets = np.array([[1.0, 2.0, 0, 0], [10.0, 20.0, 0, 0], [100.0, 200.0, 0, 0]], dtype=np.float32)
    weight = np.array([1.0, 0.0, 2.5], dtype=np.float32)
    fitted = learner.fit(rows, t, targets, weight, seed=(0, 2, 0))
    model = fitted.model
    assert isinstance(model, TableModel) and fitted.loss is None and model.seen == 3 and model.last == (row, 2)
    cols = columns_of(table, row)
    expected = np.zeros(table.cumulative_regret.size)
    expected[cols[0]] = 2 * (1.0 * 1.0 + 0.0 * 10.0 + 2.5 * 100.0)
    expected[cols[1]] = 2 * (1.0 * 2.0 + 0.0 * 20.0 + 2.5 * 200.0)
    np.testing.assert_array_equal(model.regret, expected)

def test_a_second_fit_banks_only_the_appended_rows():
    table = a_table()
    learner = TableLearner(capacity=10)
    learner.write(table, (None, None))
    row = int(row_offsets()[0])
    first = learner.fit(
        np.array([row], dtype=np.int32), np.array([1], dtype=np.int32),
        np.array([[1.0, 0, 0, 0]], dtype=np.float32), np.ones(1, dtype=np.float32), seed=(0, 1, 0),
    ).model
    learner.write(table, (first, None))
    second = learner.fit(
        np.array([row, row], dtype=np.int32), np.array([1, 2], dtype=np.int32),
        np.array([[1.0, 0, 0, 0], [5.0, 0, 0, 0]], dtype=np.float32), np.ones(2, dtype=np.float32), seed=(0, 2, 0),
    ).model
    cols = columns_of(table, row)
    assert second.seen == 2
    assert second.regret[cols[0]] == 1.0 + 2 * 5.0
    assert first.regret[cols[0]] == 1.0  # the first model is not mutated

def test_a_full_memory_is_refused_by_name():
    learner = TableLearner(capacity=10)
    learner.write(a_table(), (None, None))
    row = int(row_offsets()[0])
    rows = np.full(10, row, dtype=np.int32)
    with pytest.raises(ValueError, match="capacity"):
        learner.fit(rows, np.ones(10, dtype=np.int32), np.zeros((10, TARGET_WIDTH), np.float32), np.ones(10, np.float32), seed=(0, 1, 0))

def test_a_shrunk_memory_is_refused_by_name():
    table = a_table()
    learner = TableLearner(capacity=100)
    learner.write(table, (None, None))
    row = int(row_offsets()[0])
    five = learner.fit(
        np.full(5, row, np.int32), np.ones(5, np.int32), np.zeros((5, TARGET_WIDTH), np.float32), np.ones(5, np.float32), seed=(0, 1, 0)
    ).model
    learner.write(table, (five, None))
    with pytest.raises(ValueError, match="seen"):
        learner.fit(np.full(3, row, np.int32), np.ones(3, np.int32), np.zeros((3, TARGET_WIDTH), np.float32), np.ones(3, np.float32), seed=(0, 2, 0))

def test_a_replaced_memory_of_the_same_size_is_refused_by_name():
    table = a_table()
    learner = TableLearner(capacity=100)
    learner.write(table, (None, None))
    row, other = (int(r) for r in row_offsets()[:2])
    zeros, ones = np.zeros((6, TARGET_WIDTH), np.float32), np.ones(6, np.float32)
    five = learner.fit(np.full(5, row, np.int32), np.ones(5, np.int32), zeros[:5], ones[:5], seed=(0, 1, 0)).model
    assert five.last == (row, 1)
    learner.write(table, (five, None))
    # Another memory of six rows: a different row at the last banked position.
    swapped = np.full(6, row, np.int32)
    swapped[4] = other
    with pytest.raises(ValueError, match="built from"):
        learner.fit(swapped, np.ones(6, np.int32), zeros, ones, seed=(0, 2, 0))
    # And one with the same row but another t there.
    later = np.ones(6, np.int32)
    later[4] = 2
    with pytest.raises(ValueError, match="built from"):
        learner.fit(np.full(6, row, np.int32), later, zeros, ones, seed=(0, 2, 0))
    # The same memory grown by one row is continued, and the model's last moves to the new end.
    grown = np.ones(6, np.int32)
    grown[5] = 2
    six = learner.fit(np.full(6, row, np.int32), grown, zeros, ones, seed=(0, 2, 0)).model
    assert six.seen == 6 and six.last == (row, 2)

def test_a_bad_capacity_is_refused_by_name():
    for bad in (0, -1, 2.5, True, None):
        with pytest.raises(ValueError, match="capacity"):
            TableLearner(capacity=bad)

def test_write_sums_both_seats_and_plays_uniform_for_none():
    table = a_table()
    learner = TableLearner(capacity=10)
    n = table.cumulative_regret.size
    model0 = TableModel(regret=np.arange(n, dtype=np.float64), seen=1)
    model1 = TableModel(regret=np.ones(n), seen=1)
    before = table.cumulative_regret
    learner.write(table, (model0, model1))
    assert table.cumulative_regret is before  # assigned into, never rebound
    np.testing.assert_array_equal(table.cumulative_regret, np.arange(n) + 1.0)
    learner.write(table, (model0, None))
    np.testing.assert_array_equal(table.cumulative_regret, np.arange(n, dtype=np.float64))
    learner.write(table, (None, None))
    assert not table.cumulative_regret.any()

def test_a_model_round_trips_through_its_file(tmp_path):
    learner = TableLearner(capacity=10)
    model = TableModel(regret=np.array([0.5, -1.25, 3.0]), seen=7, last=(41, 3))
    learner.save(model, tmp_path / "net")
    back = learner.load(tmp_path / "net")
    assert back.seen == 7 and back.regret.dtype == np.float64 and back.last == (41, 3)
    np.testing.assert_array_equal(back.regret, model.regret)
    learner.save(TableModel(regret=np.zeros(3), seen=0), tmp_path / "empty")
    assert learner.load(tmp_path / "empty").last is None

# ---------------------------------------------------------------------------
# Inside the loop: a resume continues the bank
# ---------------------------------------------------------------------------

class FixedRefresher:
    """An `infoset` set of fixed rows at every call."""

    def __init__(self, spec: TargetSpec, rows: tuple[np.ndarray, np.ndarray]) -> None:
        self.spec, self.rows = spec, rows

    def __call__(self, *, t, table, memories):
        return TargetSet(
            spec=self.spec, built_at=t, rows=self.rows, weight=tuple(np.ones(r.size) for r in self.rows), groups=self.rows
        )

class FakeExact:
    """Every drawn row arrives at 0.3 with a regret of 1 in its first column."""

    def sigma(self, table):
        return "σ"

    def targets(self, sigma, *, seat, rows, sampling, seed, t):
        regret = np.zeros((len(rows), TARGET_WIDTH))
        regret[:, 0] = 1.0
        return regret, np.full(len(rows), 0.3)

def round_two_rows(seat: int, count: int = 3) -> np.ndarray:
    offsets = row_offsets()
    from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points

    p = next(i for i, point in enumerate(public_decision_points(POT_LIMIT_26)) if point.board_cards == 2 and point.player == seat)
    return np.arange(offsets[p], offsets[p] + count)

SPEC = TargetSpec(granularity="infoset", alpha=0.0, budget=3, refresh=2)
BOOSTED = DeepConfig(seed=5, walks=5, workers=0, capacity=100_000, grid=(4, 8), target=SPEC)

def a_boost() -> Boost:
    return Boost(FixedRefresher(SPEC, (round_two_rows(0), round_two_rows(1))), exact=FakeExact())

def drive(out: Path, target: int, learner: TableLearner, **kw):
    return run_deep(out, BOOSTED, target=target, learner=learner, log=lambda _: None, boost=a_boost(), keep_nets=False, **kw)

def test_a_boosted_table_run_stopped_and_restarted_equals_one_straight_run(tmp_path):
    stopped = drive(tmp_path / "stopped", 3, TableLearner(capacity=BOOSTED.capacity))
    resumed = drive(tmp_path / "stopped", 6, TableLearner(capacity=BOOSTED.capacity))  # a fresh learner, as a new process has
    straight = drive(tmp_path / "straight", 6, TableLearner(capacity=BOOSTED.capacity))
    assert stopped.t == 3 and resumed.t == 6 and straight.t == 6
    for seat in (0, 1):
        assert resumed.nets[seat].seen == straight.nets[seat].seen == resumed.advantage[seat].size
        np.testing.assert_allclose(resumed.nets[seat].regret, straight.nets[seat].regret, rtol=1e-12, atol=0)
    # The models reach the marks and the resume, and nothing else is written per iteration.
    assert (tmp_path / "stopped" / MARKS / mark_name(4)).exists() and (tmp_path / "stopped" / RESUME).exists()
    assert not (tmp_path / "stopped" / "nets").exists()
    loaded = load_run(tmp_path / "stopped" / MARKS / mark_name(4), learner=TableLearner(capacity=BOOSTED.capacity))
    assert loaded.nets[0].seen == loaded.advantage[0].size

def test_the_boosted_table_run_matches_the_oracle_with_the_boost():
    table = written(TableLearner(capacity=BOOSTED.capacity), 4, replace(BOOSTED, grid=()), boost=a_boost())
    oracle = written(OracleLearner(), 4, replace(BOOSTED, grid=()), boost=a_boost())
    np.testing.assert_allclose(table, oracle, rtol=1e-9, atol=1e-12)
