"""The boost stage: what one phase's injection holds, and the stage's unbiasedness end to end.

`inject` is pinned with a stand-in for the boost oracle, so every weight and
every skip rule is checked against numbers worked by hand. The stage as a
whole — `Boost` inside `train.step` with the real `BoostTargets` on a
restricted deal — is pinned by the paired expectation test at the end: over
many seeds, the boosted iteration banks the same expected regret and weight
at every targeted row as plain sampling does.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.boost import Boost, Injected, boosted_weight, inject, inject_computed
from drawmaha_solver.deepcfr.collect import Collector
from drawmaha_solver.deepcfr.reservoir import TARGET_WIDTH, Reservoir
from drawmaha_solver.deepcfr.targeting import TargetSet, TargetSpec, row_offsets
from drawmaha_solver.deepcfr.train import DeepConfig, OracleLearner, new_run, step
from drawmaha_solver.minidrawmaha.rules.cards import parse_cards
from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points
from drawmaha_solver.minidrawmaha.rules.game import MiniState
from drawmaha_solver.minidrawmaha.rules.game import InfoSet, canonical_picture
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import EXACT, HOLES, BoostTargets, Sampling, spot_of_row, spots

@pytest.fixture(autouse=True)
def importable_tests(monkeypatch):
    # The collector's spawned workers would unpickle `restricted_deal` by module name; at
    # workers=0 nothing is spawned, but the rule is kept so the test runs under either.
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2]))

# ---------------------------------------------------------------------------
# A stand-in for the boost oracle
# ---------------------------------------------------------------------------

class FakeExact:
    """`targets` hands back the regret and arrival this test set per row, and records the call."""

    def __init__(self, regret: dict[int, list[float]], arrival: dict[int, float]) -> None:
        self.regret = regret
        self.arrival = arrival
        self.calls: list[tuple] = []

    def targets(self, sigma, *, seat, rows, sampling, seed, t):
        self.calls.append((sigma, seat, [int(r) for r in rows], sampling, seed, t))
        regret = np.zeros((len(rows), TARGET_WIDTH))
        for i, row in enumerate(rows):
            values = self.regret[int(row)]
            regret[i, : len(values)] = values
        return regret, np.array([self.arrival[int(row)] for row in rows], dtype=np.float64)

NATURAL_ROWS = np.array([5, 9, 5, 12], dtype=np.int32)
NATURAL_TARGETS = np.arange(16, dtype=np.float32).reshape(4, TARGET_WIDTH) / 8

def a_fake(arrival_5: float = 0.02, arrival_12: float = 0.5) -> FakeExact:
    return FakeExact({5: [1.5, -0.5], 12: [0.25, 0.75, -1.0]}, {5: arrival_5, 12: arrival_12})

def injected(fake: FakeExact, *, drawn=(5, 12), alpha: float = 0.0, walks: int = 100, sampling=Sampling(), rows=NATURAL_ROWS) -> Injected:
    return inject(
        rows,
        NATURAL_TARGETS[: rows.size],
        drawn=np.asarray(drawn, dtype=np.int64),
        exact=fake,
        sigma="σ",
        seat=0,
        t=3,
        seed=7,
        sampling=sampling,
        alpha=alpha,
        walks=walks,
    )

# ---------------------------------------------------------------------------
# The injection
# ---------------------------------------------------------------------------

def test_boosted_rows_follow_the_natural_rows_at_the_settled_weight():
    fake = a_fake()
    out = injected(fake)
    np.testing.assert_array_equal(out.rows, [5, 9, 5, 12, 5, 12])
    # Natural rows at the two targeted infosets are turned down to α = 0; the boosted
    # rows weigh (1 − α)·K·arrival: 100 × 0.02 = 2 and 100 × 0.5 = 50.
    np.testing.assert_array_equal(out.weight, np.float32([0, 1, 0, 0, 2.0, 50.0]))
    np.testing.assert_array_equal(out.targets[:4], NATURAL_TARGETS)
    np.testing.assert_array_equal(out.targets[4], np.float32([1.5, -0.5, 0, 0]))
    np.testing.assert_array_equal(out.targets[5], np.float32([0.25, 0.75, -1.0, 0]))
    assert (out.boosted, out.skipped) == (2, 0)
    assert out.turned_down == 3  # the three natural rows at infosets 5 and 12
    assert out.rows.dtype == np.int32 and out.targets.dtype == np.float32 and out.weight.dtype == np.float32
    assert fake.calls == [("σ", 0, [5, 12], Sampling(), 7, 3)]

def test_alpha_half_leaves_half_on_the_natural_rows():
    out = injected(a_fake(arrival_5=0.04), alpha=0.5)
    np.testing.assert_array_equal(out.weight, np.float32([0.5, 1, 0.5, 0.5, 2.0, 25.0]))

def test_boosted_weight_is_one_minus_alpha_times_k_times_arrival():
    np.testing.assert_allclose(boosted_weight(np.array([0.02, 0.5]), alpha=0.25, walks=40), [0.6, 15.0])

def test_a_drawn_row_without_natural_rows_still_gets_its_boosted_row():
    out = injected(a_fake(), drawn=(5,), rows=np.array([9], dtype=np.int32))
    np.testing.assert_array_equal(out.rows, [9, 5])
    np.testing.assert_array_equal(out.weight, np.float32([1, 2.0]))
    assert (out.boosted, out.skipped) == (1, 0)

def test_a_zero_arrival_row_is_skipped_and_its_natural_rows_keep_weight_one():
    out = injected(a_fake(arrival_12=0.0))
    np.testing.assert_array_equal(out.rows, [5, 9, 5, 12, 5])
    np.testing.assert_array_equal(out.weight, np.float32([0, 1, 0, 1, 2.0]))
    assert (out.boosted, out.skipped, out.turned_down) == (1, 1, 2)

@pytest.mark.parametrize("alpha", [0.0, 0.5])
def test_a_row_whose_weight_would_read_as_a_walk_row_is_left_untreated(alpha):
    # PR 3's noise score tells walk rows from boosted rows by weight alone, so a
    # boosted row may never weigh exactly 1 or exactly α in float32. An arrival of
    # 1 / (K · (1 − α)) would make it 1; α / (K · (1 − α)) would make it α (at α = 0
    # that is the zero-arrival case). Such a row is not treated at all: no boosted
    # row, its natural rows at weight 1, and it is counted as skipped.
    walks = 100
    reads_as_one = 1.0 / (walks * (1.0 - alpha))
    reads_as_alpha = alpha / (walks * (1.0 - alpha))
    for arrival in {reads_as_one, reads_as_alpha} - {0.0}:
        out = injected(a_fake(arrival_5=arrival), alpha=alpha, walks=walks)
        np.testing.assert_array_equal(out.rows, [5, 9, 5, 12, 12])
        np.testing.assert_array_equal(out.weight, np.float32([1, 1, 1, alpha, (1 - alpha) * walks * 0.5]))
        assert (out.boosted, out.skipped) == (1, 1)

def test_an_exact_sampling_is_refused_before_any_target_is_computed():
    fake = a_fake()
    with pytest.raises(ValueError, match="extra sampling"):
        injected(fake, sampling=EXACT)
    # A sampling spelled with counts at or above every fan is exact too.
    with pytest.raises(ValueError, match="extra sampling"):
        injected(fake, sampling=Sampling(opponent_actions=None, board_cards=14, opponent_draws=12, hero_draws=12))
    assert fake.calls == []

@pytest.mark.parametrize(
    "drawn, match",
    [([5, 5], "drawn"), ([12, 5], "drawn"), ([[5]], "drawn"), ([5.0], "drawn")],
)
def test_repeated_unsorted_or_non_integer_drawn_rows_are_refused(drawn, match):
    with pytest.raises(ValueError, match=match):
        inject(
            NATURAL_ROWS,
            NATURAL_TARGETS,
            drawn=np.asarray(drawn),
            exact=a_fake(),
            sigma="σ",
            seat=0,
            t=3,
            seed=7,
            sampling=Sampling(),
            alpha=0.0,
            walks=100,
        )

@pytest.mark.parametrize(
    "field, value, match",
    [("alpha", 1.5, "alpha"), ("alpha", -0.1, "alpha"), ("alpha", 1.0, "alpha"), ("walks", 0, "walks"), ("walks", 2.5, "walks")],
)
def test_a_bad_alpha_or_walk_count_is_refused_by_name(field, value, match):
    kwargs = {"alpha": 0.0, "walks": 100} | {field: value}
    with pytest.raises(ValueError, match=match):
        injected(a_fake(), **kwargs)

def test_alpha_one_is_refused_before_any_target_is_computed():
    # At α = 1 every boosted row would weigh 0: B play-outs paid for rows the fit ignores.
    fake = a_fake()
    with pytest.raises(ValueError, match="alpha"):
        injected(fake, alpha=1.0)
    assert fake.calls == []

def test_fewer_drawn_rows_than_the_budget_are_simply_fewer():
    out = injected(a_fake(), drawn=(12,))
    assert out.boosted == 1 and out.rows.size == NATURAL_ROWS.size + 1

def test_inject_computed_is_the_injection_with_the_targets_given():
    fake = a_fake()
    through_inject = injected(fake)
    regret, arrival = fake.targets("σ", seat=0, rows=np.array([5, 12]), sampling=Sampling(), seed=7, t=3)
    direct = inject_computed(NATURAL_ROWS, NATURAL_TARGETS, drawn=np.array([5, 12]), regret=regret, arrival=arrival, alpha=0.0, walks=100)
    for field in ("rows", "targets", "weight"):
        assert np.array_equal(getattr(direct, field), getattr(through_inject, field))
    assert (direct.boosted, direct.skipped, direct.turned_down) == (through_inject.boosted, through_inject.skipped, through_inject.turned_down)
    with pytest.raises(ValueError, match="one entry per drawn row"):
        inject_computed(NATURAL_ROWS, NATURAL_TARGETS, drawn=np.array([5, 12]), regret=regret[:1], arrival=arrival, alpha=0.0, walks=100)
    with pytest.raises(ValueError, match="alpha"):
        inject_computed(NATURAL_ROWS, NATURAL_TARGETS, drawn=np.array([5, 12]), regret=regret, arrival=arrival, alpha=1.0, walks=100)

def test_the_module_imports_no_grader():
    # Restates test_targeting's import check for this module alone: the boost
    # feeds what the grader certifies, so it never imports the meter.
    path = Path(__file__).resolve().parents[2] / "src" / "drawmaha_solver" / "deepcfr" / "boost.py"
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    assert not {name for name in names if "exploitability" in name or "answer.analysis" in name}

# ---------------------------------------------------------------------------
# The stage's fixed parts: Boost
# ---------------------------------------------------------------------------

def round_two_rows(seat: int, count: int = 3) -> np.ndarray:
    """The first `count` rows of `seat`'s first round-2 point: real rows of the right seat, cheap to boost."""
    points = public_decision_points(POT_LIMIT_26)
    offsets = row_offsets()
    p = next(i for i, point in enumerate(points) if point.player == seat and point.board_cards == 2)
    return np.arange(offsets[p], offsets[p] + count)

SPEC = TargetSpec(granularity="infoset", alpha=0.0, budget=3, refresh=25)

def infoset_set(spec: TargetSpec = SPEC, *, built_at: int) -> TargetSet:
    rows = (round_two_rows(0), round_two_rows(1))
    return TargetSet(spec=spec, built_at=built_at, rows=rows, weight=tuple(np.ones(r.size) for r in rows), groups=rows)

class RecordingRefresher:
    def __init__(self, make):
        self.make = make
        self.calls = []

    def __call__(self, *, t, table, memories):
        self.calls.append((t, table, memories))
        return self.make(t)

class SigmaFake:
    """σ is the identity of the table it was read from; `targets` records its rows and arrives everywhere at 0.3."""

    def __init__(self) -> None:
        self.sigmas = []
        self.calls = []

    def sigma(self, table):
        self.sigmas.append(id(table))
        return ("σ of", id(table))

    def targets(self, sigma, *, seat, rows, sampling, seed, t):
        self.calls.append((sigma, seat, [int(r) for r in rows], sampling, seed, t))
        return np.zeros((len(rows), TARGET_WIDTH)), np.full(len(rows), 0.3)

class Offered:
    def __init__(self, rows, targets):
        self.advantage_rows = np.asarray(rows, dtype=np.int32)
        self.advantage_targets = np.asarray(targets, dtype=np.float32)

def test_due_when_there_is_no_set_or_its_window_has_ended():
    boost = Boost(RecordingRefresher(lambda t: infoset_set(built_at=t)), exact=SigmaFake())
    assert boost.due(None, 1)
    targets = infoset_set(built_at=1)
    assert not any(boost.due(targets, t) for t in range(1, 26))
    assert boost.due(targets, 26) and boost.due(targets, 40)

def test_refresh_hands_the_refresher_the_table_and_the_memories_and_keeps_its_set():
    refresher = RecordingRefresher(lambda t: infoset_set(built_at=t))
    boost = Boost(refresher, exact=SigmaFake())
    targets = boost.refresh(t=3, table="the table", memories=("m0", "m1"), spec=SPEC)
    assert targets.built_at == 3 and refresher.calls == [(3, "the table", ("m0", "m1"))]

def test_refresh_refuses_a_set_built_for_another_iteration_or_another_spec():
    boost = Boost(RecordingRefresher(lambda t: infoset_set(built_at=3)), exact=SigmaFake())
    with pytest.raises(ValueError, match="built_at"):
        boost.refresh(t=4, table=None, memories=(None, None), spec=SPEC)
    other = TargetSpec(granularity="infoset", alpha=0.0, budget=4, refresh=25)
    boost = Boost(RecordingRefresher(lambda t: infoset_set(other, built_at=t)), exact=SigmaFake())
    with pytest.raises(ValueError, match="spec"):
        boost.refresh(t=3, table=None, memories=(None, None), spec=SPEC)

def test_phase_reads_sigma_from_the_table_it_is_handed_and_draws_this_iterations_rows():
    fake = SigmaFake()
    boost = Boost(RecordingRefresher(lambda t: infoset_set(built_at=t)), exact=fake)
    table = object()
    offered = Offered([round_two_rows(1)[0], 14_060], np.zeros((2, TARGET_WIDTH)))
    out = boost.phase(
        infoset_set(built_at=1), offered, table=table, seat=1, t=2, seed=9, sampling=Sampling(playouts=2), alpha=0.0, walks=10
    )
    assert fake.sigmas == [id(table)]
    assert fake.calls == [(("σ of", id(table)), 1, round_two_rows(1).tolist(), Sampling(playouts=2), 9, 2)]
    np.testing.assert_array_equal(out.rows, [*offered.advantage_rows, *round_two_rows(1)])
    np.testing.assert_array_equal(out.weight, np.float32([0, 1, 3.0, 3.0, 3.0]))
    assert (out.boosted, out.skipped) == (3, 0)

def test_the_boost_builds_the_whole_games_oracle_only_when_first_asked():
    boost = Boost(RecordingRefresher(lambda t: infoset_set(built_at=t)))
    assert boost._exact is None
    from drawmaha_solver.minidrawmaha.solver.boost_target import BoostTargets

    assert isinstance(boost.exact, BoostTargets) and boost.exact is BoostTargets.build()

# ---------------------------------------------------------------------------
# The pcs phase: spots drawn, every row of each offered through the same injection
# ---------------------------------------------------------------------------

class SpotFake:
    """A stand-in for `BoostTargets` under pcs: σ a marker; `spot_targets` hands back the spot's real rows with made-up regret and arrival."""

    def __init__(self, arrival_of_row) -> None:
        self.arrival_of_row = arrival_of_row
        self.calls: list[tuple] = []

    def sigma(self, table):
        return ("σ of", table)

    def spot_targets(self, sigma, *, seat, spot, sampling, seed, t):
        self.calls.append((sigma, seat, spot, sampling, seed, t))
        rows = spots()[spot].rows
        regret = np.zeros((rows.size, TARGET_WIDTH))
        regret[:, 0] = rows % 3 - 1.0
        return rows.copy(), regret, np.array([self.arrival_of_row(int(r)) for r in rows])

    def targets(self, *args, **kwargs):
        raise AssertionError("the pcs phase computes spots, never rows one at a time")

def test_the_pcs_phase_draws_spots_and_offers_every_row_of_each_after_the_natural_rows():
    points = public_decision_points(POT_LIMIT_26)
    seat0 = [s for s in spots() if points[s.point].player == 0 and points[s.point].board_cards == 2][:3]
    pool = np.sort(np.concatenate([s.rows for s in seat0]))
    weight = np.ones(pool.size)
    weight[np.isin(pool, seat0[2].rows)] = 0.0  # the third spot has no arrival: never drawn
    spec = TargetSpec(granularity="pcs", alpha=0.0, budget=2, refresh=25)
    empty = np.zeros(0, dtype=np.int64)
    targets = TargetSet(spec=spec, built_at=1, rows=(pool, empty), weight=(weight, np.zeros(0)), groups=(np.array([s.index for s in seat0]), empty))
    # Under the phase's σ one row of the first spot is unreachable (arrival 0): skipped, its natural row kept at weight 1.
    dead = int(seat0[0].rows[4])
    fake = SpotFake(lambda row: 0.0 if row == dead else 0.001 * (1 + row % 5))
    boost = Boost(RecordingRefresher(lambda t: targets), exact=fake)
    natural = np.array([dead, int(seat0[0].rows[0]), int(seat0[1].rows[7]), int(seat0[2].rows[0])], dtype=np.int32)
    offered = Offered(natural, np.ones((4, TARGET_WIDTH), dtype=np.float32))
    injected = boost.phase(targets, offered, table="the table", seat=0, t=1, seed=0, sampling=Sampling(), alpha=0.0, walks=100)
    drawn = targets.spots_for(1, 0, 0)
    assert drawn.tolist() == sorted(s.index for s in seat0[:2])
    assert [call[2] for call in fake.calls] == drawn.tolist() and all(call[0] == ("σ of", "the table") for call in fake.calls)
    expected_rows = np.sort(np.concatenate([seat0[0].rows, seat0[1].rows]))
    expected_rows = expected_rows[expected_rows != dead]
    assert np.array_equal(injected.rows[:4], natural) and np.array_equal(injected.rows[4:], expected_rows)
    assert injected.boosted == expected_rows.size and injected.skipped == 1
    # Natural rows at treated infosets weigh α = 0; the dead row's and the undrawn spot's keep 1.
    assert injected.weight[:4].tolist() == [1.0, 0.0, 0.0, 1.0] and injected.turned_down == 2
    np.testing.assert_allclose(injected.weight[4:], np.float32(100 * 0.001) * (1 + expected_rows % 5), rtol=1e-6)
    assert np.array_equal(injected.targets[4:, 0], (expected_rows % 3 - 1.0).astype(np.float32))
    with pytest.raises(ValueError, match="EXACT"):
        boost.phase(targets, offered, table="the table", seat=0, t=1, seed=0, sampling=EXACT, alpha=0.0, walks=100)

# ---------------------------------------------------------------------------
# The gate: the stage is unbiased end to end
# ---------------------------------------------------------------------------
#
# A restricted deal the walks can sample and the boost oracle can be built
# for, restated from tests/minidrawmaha/test_boost_target.py (test modules
# never import one another). Seat 0 holds one hole, so its rows are reached
# often enough to compare over a few dozen seeds: the opening row every walk,
# the draw rows a few percent of walks.

WIDE = ([parse_cards("2c 3c 5d")], list(HOLES))
_ALLOWED: list[tuple[tuple, tuple]] = []

def restricted_deal(rng: np.random.Generator) -> MiniState:
    """Uniform over `_ALLOWED` (seat-0 hole, seat-1 hole) pairs; module-level so the collector may pickle it."""
    return MiniState(holes=_ALLOWED[int(rng.integers(len(_ALLOWED)))], settings=POT_LIMIT_26)

def allowed_pairs(seat0, seat1) -> list[tuple[tuple, tuple]]:
    return [(tuple(sorted(a)), tuple(sorted(b))) for a in seat0 for b in seat1 if not set(a) & set(b)]

class FixedRefresher:
    """The same set of seat-0 rows at every call: an `infoset` set of the rows, or a `pcs` set of their spots with the given weights."""

    def __init__(self, spec: TargetSpec, rows: np.ndarray, weight: np.ndarray | None = None) -> None:
        self.spec, self.rows = spec, rows
        self.weight = np.ones(rows.size) if weight is None else np.asarray(weight, dtype=np.float64)

    def __call__(self, *, t, table, memories):
        empty = np.zeros(0, dtype=np.int64)
        groups = self.rows if self.spec.granularity == "infoset" else np.unique(spot_of_row()[self.rows])
        return TargetSet(
            spec=self.spec, built_at=t, rows=(self.rows, empty), weight=(self.weight, np.zeros(0)), groups=(groups, empty)
        )

def banked_at(memory: Reservoir, row: int) -> tuple[np.ndarray, float]:
    """(Σ t · weight · target over the memory's rows at `row`, Σ t · weight there): what the oracle banks, and the weight it banks it with."""
    rows, t, targets, weight = memory.contents()
    at = rows == row
    scale = t[at].astype(np.float64) * weight[at].astype(np.float64)
    return (targets[at].astype(np.float64) * scale[:, None]).sum(axis=0), float(scale.sum())

def walked(
    seed: int, *, walks: int, spec: TargetSpec | None, rows: np.ndarray, exact: BoostTargets, weight=None, boosted: int | None = None
) -> Reservoir:
    """Seat 0's advantage memory after one oracle iteration at `seed`, boosted at `rows` when `spec` is given (`boosted` of them when not all)."""
    config = DeepConfig(seed=seed, walks=walks, workers=0, capacity=100_000, target=spec)
    run = new_run(config)
    boost = None if spec is None else Boost(FixedRefresher(spec, rows, weight), exact=exact)
    with Collector(seed=seed, workers=0, deal=restricted_deal) as collector:
        stats = step(run, collector, OracleLearner(), boost=boost)
    if spec is not None:
        expected = rows.size if boosted is None else boosted
        assert stats.boosted == (expected, 0) and stats.skipped == (rows.size - expected, 0)
    return run.advantage[0]

SEEDS = 50 if os.environ.get("MINIDRAWMAHA_FULL_TARGET") == "1" else 24

def test_the_boost_leaves_expected_banked_regret_and_weight_unchanged_at_every_targeted_row():
    # Plain sampling at seat 0's row r banks, per iteration, about K · arrival(r) rows of weight 1,
    # each one sample of the regret. The boost turns those down to 0 and adds one sampled row of
    # weight K · arrival(r). Over seeds, with the SAME walks in both runs (the boost draws on its
    # own stream), the paired difference of what the oracle banks must average zero at every legal
    # column, and so must the difference in banked weight. The boosted rows' own mean is checked
    # against EXACT too — the oracle, used here only — which catches a boost computed under the
    # wrong σ, seat or rows even if it happened to be unbiased for something else.
    #
    # 24 seeds take about 30 s on this Mac (50 under MINIDRAWMAHA_FULL_TARGET=1); a boosted
    # iteration costs ~0.8 s, most of it the two opening rows' play-outs. The 4 s.e. gate at
    # 24 seeds resolves a bias of about 0.8 standard deviations of one iteration's banked regret;
    # the weight itself is deterministic at α = 0 (the natural rows weigh 0) and is pinned exactly,
    # which is what catches a wrong factor in it — a 2.5% weight bias is far below the 4 s.e. gate.
    _ALLOWED[:] = allowed_pairs(*WIDE)
    exact = BoostTargets.build(holes=WIDE)
    walks = 40
    # The targeted rows, under the uniform σ of the first iteration: two of seat 0's opening rows
    # (one key per live first board card, arrival 1/12 each) and the four busiest later rows.
    with Collector(seed=99, workers=0, deal=restricted_deal) as pilot:
        sigma = exact.sigma(pilot.table)
        seen = np.unique(pilot.collect(seat=0, t=1, walks=400).advantage_rows).astype(np.int64)
        widths_of = pilot.table.widths()
    arrival = exact.arrivals(sigma, seat=0, rows=seen)
    busiest = seen[np.argsort(-arrival, kind="stable")]
    opening = busiest < row_offsets()[1]
    rows = np.sort(np.concatenate([busiest[opening][:2], busiest[~opening][:4]]))
    arrival = exact.arrivals(sigma, seat=0, rows=rows)
    assert rows.size == 6 and arrival.max() == pytest.approx(1 / 12) and arrival.min() > 0.0
    spec = TargetSpec(granularity="infoset", alpha=0.0, budget=rows.size, refresh=100)
    exact_regret, _ = exact.targets(sigma, seat=0, rows=rows, sampling=EXACT)

    plain = [walked(seed, walks=walks, spec=None, rows=rows, exact=exact) for seed in range(SEEDS)]
    boosted = [walked(seed, walks=walks, spec=spec, rows=rows, exact=exact) for seed in range(SEEDS)]
    widths = widths_of[rows]
    for row, width, expected in zip(rows.tolist(), widths.tolist(), exact_regret, strict=True):
        banked_plain = np.array([banked_at(memory, row)[0][:width] for memory in plain])
        weight_plain = np.array([banked_at(memory, row)[1] for memory in plain])
        banked_boost = np.array([banked_at(memory, row)[0][:width] for memory in boosted])
        weight_boost = np.array([banked_at(memory, row)[1] for memory in boosted])
        # The boosted weight is K · arrival every seed, exactly (float32); the plain one is the visit
        # count, whose mean is K · arrival, so the difference averages zero within 4 s.e.
        np.testing.assert_allclose(weight_boost, np.float32(walks * arrival[rows.tolist().index(row)]), rtol=1e-6)
        d_weight = weight_boost - weight_plain
        se = d_weight.std(ddof=1) / np.sqrt(SEEDS)
        assert abs(d_weight.mean()) <= 4 * se + 1e-9, (row, d_weight.mean(), se)
        # The regret: paired difference per column within 4 s.e. of zero.
        d = banked_boost - banked_plain
        se = d.std(axis=0, ddof=1) / np.sqrt(SEEDS)
        live = se > 0
        assert live.any(), row
        z = d.mean(axis=0)[live] / se[live]
        assert (np.abs(z) < 4).all(), (row, d.mean(axis=0), se)
        # The boosted rows alone, against the exact regret: their banked total over K · arrival is
        # one sample of the regret per seed.
        samples = banked_boost / (walks * arrival[rows.tolist().index(row)])
        se = samples.std(axis=0, ddof=1) / np.sqrt(SEEDS)
        live = se > 0
        z = (samples.mean(axis=0) - expected[:width])[live] / se[live]
        assert (np.abs(z) < 4).all(), (row, samples.mean(axis=0), expected[:width], se)
        # Not vacuous: the boosted row is a sample, not the exact value, and differs from the walk's sum.
        assert (d != 0).any()

def test_the_pcs_boost_leaves_expected_banked_regret_and_weight_unchanged_at_every_row_of_the_spot():
    # The same paired expectation as above for the pcs arm: seat 0's opening spot whose board is
    # the rank of 4c (three physical boards, 194 rows), of which the WIDE deal reaches the keys of
    # hero's one hole on each board — three rows at arrival 1/12 — and leaves the other 191 at
    # arrival 0, which the phase skips and counts. Over seeds, with the SAME walks in both runs,
    # the banked weight at every reached row is K · arrival exactly, the paired difference of the
    # banked regret averages zero, and the boosted rows alone average to EXACT.
    _ALLOWED[:] = allowed_pairs(*WIDE)
    exact = BoostTargets.build(holes=WIDE)
    walks = 40
    with Collector(seed=99, workers=0, deal=restricted_deal) as pilot:
        sigma = exact.sigma(pilot.table)
        widths_of = pilot.table.widths()
        points = public_decision_points(POT_LIMIT_26)
        hole, _, board = canonical_picture(tuple(sorted(WIDE[0][0])), (), parse_cards("4c"))
        key = InfoSet(player=0, hole=hole, discarded=(), board=board, draws=points[0].draws, betting=points[0].betting, settings=POT_LIMIT_26)
        row_of_key = pilot.table.row_of(key)
    spot = spots()[int(spot_of_row()[row_of_key])]
    rows, arrival = exact.spot_arrivals(sigma, seat=0, spot=spot.index)
    reached = arrival > 0.0
    assert reached.sum() == 3 and np.allclose(arrival[reached], 1 / 12) and rows.size == 194
    spec = TargetSpec(granularity="pcs", alpha=0.0, budget=1, refresh=100)
    exact_regret, _ = exact.targets(sigma, seat=0, rows=rows[reached], sampling=EXACT)
    width = int(widths_of[rows[0]])

    plain = [walked(seed, walks=walks, spec=None, rows=rows, exact=exact) for seed in range(SEEDS)]
    boosted = [
        walked(seed, walks=walks, spec=spec, rows=rows, exact=exact, weight=arrival, boosted=int(reached.sum()))
        for seed in range(SEEDS)
    ]
    for row, expected in zip(rows[reached].tolist(), exact_regret, strict=True):
        weight_boost = np.array([banked_at(memory, row)[1] for memory in boosted])
        np.testing.assert_allclose(weight_boost, np.float32(walks / 12), rtol=1e-6)
        banked_plain = np.array([banked_at(memory, row)[0][:width] for memory in plain])
        banked_boost = np.array([banked_at(memory, row)[0][:width] for memory in boosted])
        d = banked_boost - banked_plain
        se = d.std(axis=0, ddof=1) / np.sqrt(SEEDS)
        live = se > 0
        assert live.any(), row
        assert (np.abs(d.mean(axis=0)[live] / se[live]) < 4).all(), (row, d.mean(axis=0), se)
        samples = banked_boost / (walks / 12)
        se = samples.std(axis=0, ddof=1) / np.sqrt(SEEDS)
        live = se > 0
        z = (samples.mean(axis=0) - expected[:width])[live] / se[live]
        assert (np.abs(z) < 4).all(), (row, samples.mean(axis=0), expected[:width], se)
    # The 191 unreached rows of the spot got no boosted row: nothing is banked there in either run.
    for memory in boosted:
        assert not np.isin(memory.contents()[0], rows[~reached]).any()
