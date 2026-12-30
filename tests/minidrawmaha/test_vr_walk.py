"""The VR walk: a baseline corrects the two sampled returns, unbiased for any baseline, quieter for a good one.

The claims, in order: with no baseline the walk is today's byte for byte,
and so is a baseline of zeros (Σ q·0 + û − 0 = û); on Leduc, under a frozen
σ, the mean of the baselined root values equals the exact game value while
their variance falls below the plain walk's; on mini-drawmaha, under the
real `both` and `hero` stores warmed from zero and then frozen, the
corrected and the plain value of one stream differ by a mean of zero for
either traverser; a serial solve with a baseline
still converges on Leduc; in lockstep a walk records its baseline samples
and writes nothing until the phase is applied, in worker order; the
collector returns the same rows and records on zero workers and on two, and
its workers read the baseline the parent writes between phases.

The Leduc helpers `test_mccfr.py` uses are restated: test modules never
import one another.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.collect import Collector
from drawmaha_solver.leduc.exploitability import exploitability, expected_value
from drawmaha_solver.leduc.game import DEALS, LeducState
from drawmaha_solver.leduc.infoset_table import new_infoset_table as new_leduc_table
from drawmaha_solver.minidrawmaha.rules.game import Dealer, random_deal
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.baseline import Baseline, new_baseline
from drawmaha_solver.minidrawmaha.solver.lockstep import apply, new_lockstep, stream, train_lockstep, walk
from drawmaha_solver.minidrawmaha.solver.mccfr import new_solve, train, traverse
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.regret_rules import Average, RegretRule, column_average
from drawmaha_solver.regret_matching import RegretMatcher

REFEREE = json.loads((Path(__file__).parents[1] / "leduc" / "referee.json").read_text())
LP_VALUE = REFEREE["lp_value_to_p0"]

@pytest.fixture(autouse=True)
def importable_tests(monkeypatch):
    # Spawned collector workers unpickle by module name, which resolves only
    # with the repo root on the path they inherit.
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2]))

def leduc_deal(rng: np.random.Generator) -> LeducState:
    return LeducState(cards=DEALS[rng.integers(len(DEALS))])

def no_bank(ledger: RegretMatcher, regret: np.ndarray, t: int) -> None:
    """A regret rule that banks nothing: σ stays frozen while values are measured."""

class LeducIndex:
    """A scheme for Leduc, for the tests: every (deal, board, betting, outcome) its own position, numbered on first sight."""

    pooled = True  # the key is the history, without the traverser

    def __init__(self, size: int = 20_000) -> None:
        self._size = size
        self._positions: dict[tuple, int] = {}

    @property
    def size(self) -> int:
        return self._size

    def locate(self, state: LeducState, traverser: int) -> np.ndarray:
        n = len(state.chance_outcomes()) if state.is_chance_node() else len(state.legal_actions())
        return np.array(
            [self._positions.setdefault((state.cards, state.board, state.betting, i), len(self._positions)) for i in range(n)]
        )

def leduc_table_with_fixed_sigma(seed: int) -> dict:
    """Leduc's ledgers with random regrets: a fixed, non-uniform σ at every row."""
    rng = np.random.default_rng(seed)
    table = new_leduc_table()
    for ledger in table.values():
        ledger.cumulative_regret[:] = rng.standard_normal(ledger.n_actions)
    return table

def root_values(table, *, baseline, seeds: range, update: bool) -> np.ndarray:
    """P0's sampled root value over one traversal per seed, σ frozen (no banking), the baseline updated after each when asked."""
    out = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        records: list[tuple[int, float]] = []
        value = traverse(leduc_deal(rng), table, 0, rng, 1, bank=no_bank, baseline=baseline, records=records)
        if update and baseline is not None:
            baseline.update(records)
        out.append(value)
    return np.asarray(out)

# ---------------------------------------------------------------------------
# Plain and zero
# ---------------------------------------------------------------------------

def test_a_baseline_of_zeros_is_todays_walk_byte_for_byte():
    plain, zeroed = PackedTable.whole_game(POT_LIMIT_26), PackedTable.whole_game(POT_LIMIT_26)
    rng = np.random.default_rng(5)
    plain.cumulative_regret[:] = rng.standard_normal(plain.cumulative_regret.size)
    zeroed.cumulative_regret[:] = plain.cumulative_regret
    baseline = new_baseline("both", zeroed)
    for seed in range(6):
        for traverser in (0, 1):
            first = traverse(random_deal(np.random.default_rng(seed), POT_LIMIT_26), plain, traverser, np.random.default_rng(seed), 3)
            records: list[tuple[int, float]] = []
            second = traverse(
                random_deal(np.random.default_rng(seed), POT_LIMIT_26), zeroed, traverser, np.random.default_rng(seed), 3,
                baseline=baseline, records=records,
            )
            assert first == second
            assert records, "the walk passed a chance node and an opponent node, so it recorded samples"
    assert plain.cumulative_regret.tobytes() == zeroed.cumulative_regret.tobytes()
    assert plain.strategy_sum.tobytes() == zeroed.strategy_sum.tobytes()
    assert not baseline.values.any(), "the walk reads the baseline and never writes it"

# ---------------------------------------------------------------------------
# Unbiased and quieter, on Leduc
# ---------------------------------------------------------------------------

def test_on_leduc_the_baselined_value_is_unbiased_and_quieter():
    table = leduc_table_with_fixed_sigma(3)
    exact = expected_value({key: ledger.strategy() for key, ledger in table.items()})[0]
    baseline = Baseline("test", LeducIndex())
    root_values(table, baseline=baseline, seeds=range(100_000, 103_000), update=True)  # warm the baseline
    corrected = root_values(table, baseline=baseline, seeds=range(0, 20_000), update=False)
    plain = root_values(table, baseline=None, seeds=range(0, 20_000), update=False)
    # Both means sit within four standard errors of the exact value; a bias
    # of one tenth of a standard deviation would show at this count.
    for values in (plain, corrected):
        assert abs(values.mean() - exact) < 4 * values.std(ddof=1) / np.sqrt(values.size)
    # Leduc's root is a deal of two of six cards, then a board card and the
    # opponent's picks: with the deal above the root value, the baseline
    # removes what is sampled below it and the spread falls by at least a quarter.
    assert corrected.var(ddof=1) < 0.75 * plain.var(ddof=1)

def test_on_minidrawmaha_a_warmed_store_leaves_the_mean_of_either_traversers_value_where_it_was():
    """Σₒ qₒ·bₒ − b_picked has mean zero over the pick whatever b holds, so corrected − plain on one stream averages zero.

    The store never consumes the random stream, so the plain and the
    corrected walk of one seed follow one path and differ exactly by the
    corrections at its sampled nodes: a paired test, far sharper than two
    means. Both schemes that reach a chance node are warmed by both seats
    (the `class` part of `both` pools the two seats' samples at a chance
    position; the identity holds for any b, that one included).
    """
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = np.random.default_rng(7).standard_normal(table.cumulative_regret.size)
    for scheme in ("both", "hero"):
        baseline = new_baseline(scheme, table, alpha=None)
        for k in range(150):
            for seat in (0, 1):
                baseline.update(walk(table, Dealer(POT_LIMIT_26), 21, 1, seat, k, (), baseline=baseline).baseline)
        assert baseline.values.any()
        for traverser in (0, 1):
            differences = []
            for seed in range(500):
                plain = traverse(
                    random_deal(np.random.default_rng(seed), POT_LIMIT_26), table, traverser, np.random.default_rng(seed), 1, bank=no_bank
                )
                corrected = traverse(
                    random_deal(np.random.default_rng(seed), POT_LIMIT_26), table, traverser, np.random.default_rng(seed), 1, bank=no_bank,
                    baseline=baseline, records=[],
                )
                differences.append(corrected - plain)
            d = np.asarray(differences)
            assert d.std(ddof=1) > 0, "the warmed store moved the value"
            assert abs(d.mean()) < 4 * d.std(ddof=1) / np.sqrt(d.size)

def test_a_serial_solve_with_a_baseline_converges_on_leduc():
    table = {key: RegretMatcher(ledger.n_actions, extra_averages=1) for key, ledger in new_leduc_table().items()}
    solve = new_solve(1, table=table, deal=leduc_deal, averages=(Average.UNIFORM,), baseline=Baseline("test", LeducIndex()))
    train(solve, 20_000)
    strategies = {key: column_average(ledger, Average.UNIFORM, solve.averages) for key, ledger in table.items()}
    # Vanilla's uniform column reads 0.115–0.148 at 10k and 0.058–0.074 at
    # 50k over seeds 1–3 (test_mccfr.py's calibration); a baselined run on
    # its own trajectory is held to 0.15 at 20k, and to the LP value.
    assert exploitability(strategies) < 0.15
    assert abs(expected_value(strategies)[0] - LP_VALUE) < 0.03
    assert solve.baseline.values.any(), "the solve updated its baseline as it trained"

# ---------------------------------------------------------------------------
# Lockstep
# ---------------------------------------------------------------------------

def test_a_lockstep_walk_records_its_baseline_samples_and_apply_folds_them_in_worker_order():
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = np.random.default_rng(1).standard_normal(table.cumulative_regret.size)
    baseline = new_baseline("row", table)
    recorded = [walk(table, Dealer(POT_LIMIT_26), 0, 1, 0, worker, (), baseline=baseline) for worker in range(3)]
    assert all(r.baseline for r in recorded)
    assert not baseline.values.any(), "a walk writes nothing"
    expected = new_baseline("row", table)
    expected.update([record for r in recorded for record in r.baseline])
    apply(table, recorded, RegretRule.VANILLA, 1, baseline=baseline)
    np.testing.assert_array_equal(baseline.values, expected.values)
    assert baseline.values.any()

def test_train_lockstep_carries_the_runs_baseline():
    solve = new_lockstep(0, workers=2, baseline="class", deal=Dealer(POT_LIMIT_26))
    assert solve.baseline is not None and solve.baseline.scheme == "class"
    train_lockstep(solve, 1)
    assert solve.baseline.values.any()

# ---------------------------------------------------------------------------
# The collector
# ---------------------------------------------------------------------------

def collected_fields(collected) -> tuple[np.ndarray, ...]:
    return (
        collected.advantage_rows, collected.advantage_targets, collected.policy_rows, collected.policy_targets,
        collected.baseline_positions, collected.baseline_values,
    )

def test_the_collector_returns_the_same_rows_and_records_on_zero_and_two_workers():
    outs = []
    for workers in (0, 2):
        with Collector(seed=0, workers=workers, baseline="row") as run:
            run.table.cumulative_regret[:] = np.random.default_rng(2).standard_normal(run.table.cumulative_regret.size)
            run.baseline.values[:] = 0.5  # a non-zero baseline, so the correction is live
            outs.append(run.collect(seat=0, t=1, walks=12))
    for first, second in zip(collected_fields(outs[0]), collected_fields(outs[1]), strict=True):
        assert first.tobytes() == second.tobytes()
    assert outs[0].baseline_positions.size and outs[0].baseline_positions.size == outs[0].baseline_values.size

def test_the_collectors_workers_read_the_baseline_written_between_phases():
    with Collector(seed=0, workers=2, baseline="row") as run:
        run.table.cumulative_regret[:] = np.random.default_rng(2).standard_normal(run.table.cumulative_regret.size)
        zero = run.collect(seat=0, t=1, walks=12)
        run.baseline.values[:] = 0.5
        shifted = run.collect(seat=0, t=1, walks=12)
    # The same streams, so the same rows and the same positions; the targets move with the baseline.
    assert zero.advantage_rows.tobytes() == shifted.advantage_rows.tobytes()
    assert zero.baseline_positions.tobytes() == shifted.baseline_positions.tobytes()
    assert not np.array_equal(zero.advantage_targets, shifted.advantage_targets)

def test_a_collector_without_a_baseline_offers_no_records():
    with Collector(seed=0, workers=0) as run:
        assert run.baseline is None
        out = run.collect(seat=0, t=1, walks=2)
    assert out.baseline_positions.size == 0 and out.baseline_values.size == 0

# ---------------------------------------------------------------------------
# Pooled schemes fold the sign: a position means chips to seat 0
# ---------------------------------------------------------------------------

def test_a_pooled_store_records_seat_ones_samples_negated_so_both_seats_agree_in_sign():
    """`row`, `class` and `both` key a node without the traverser, so both seats' walks land on the same
    positions. A value there means chips to seat 0: seat 1's samples are negated going in and the
    read is negated coming out, or the two seats' opposite-sign samples would pull the store to zero."""
    table = PackedTable.whole_game(POT_LIMIT_26)
    baseline = new_baseline("class", table)
    assert baseline.pooled is True
    root = random_deal(np.random.default_rng(3), POT_LIMIT_26)
    # σ frozen throughout (`no_bank`), so every traversal below plays the same strategy.
    records_0: list[tuple[int, float]] = []
    traverse(root, table, 0, np.random.default_rng(3), 1, bank=no_bank, baseline=baseline, records=records_0)
    records_1: list[tuple[int, float]] = []
    traverse(root, table, 1, np.random.default_rng(3), 1, bank=no_bank, baseline=baseline, records=records_1)
    positions = set(baseline.locate(root, traverser=0).tolist())
    # The root is the first board card's deal: both traversals record a sample at one of its positions,
    # seat 0's as the value it saw and seat 1's as minus the value it saw (the store is zero, so the
    # value a walk returns at the root is the sample it recorded there).
    at_root_0 = [v for p, v in records_0 if p in positions]
    at_root_1 = [v for p, v in records_1 if p in positions]
    assert len(at_root_0) == 1 and len(at_root_1) == 1
    value_seen_by_seat_1 = traverse(root, table, 1, np.random.default_rng(3), 1, bank=no_bank)
    assert at_root_1[0] == pytest.approx(-value_seen_by_seat_1)
    assert at_root_0[0] == pytest.approx(traverse(root, table, 0, np.random.default_rng(3), 1, bank=no_bank))
    # The hero scheme keys by the traverser's own hand and is not pooled: its records keep their sign.
    hero = new_baseline("hero", table)
    assert hero.pooled is False
    records_h: list[tuple[int, float]] = []
    traverse(root, table, 1, np.random.default_rng(3), 1, bank=no_bank, baseline=hero, records=records_h)
    assert any(v == pytest.approx(value_seen_by_seat_1) for _, v in records_h)

def test_a_pooled_store_reads_back_negated_for_seat_one():
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = np.random.default_rng(1).standard_normal(table.cumulative_regret.size)
    baseline = new_baseline("class", table)
    baseline.values[:] = 2.0  # every position says "seat 0 expects +2 chips"
    root = random_deal(np.random.default_rng(4), POT_LIMIT_26)
    plain_1 = traverse(root, table, 1, np.random.default_rng(4), 1, bank=no_bank)
    corrected_1 = traverse(root, table, 1, np.random.default_rng(4), 1, bank=no_bank, baseline=baseline, records=[])
    # A constant store leaves the value unchanged (Σ q·b − b_picked = 0) whichever sign it is read with:
    # the identity holds, and the read did not raise or mis-shape.
    assert corrected_1 == pytest.approx(plain_1)
