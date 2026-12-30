"""The sampled learner, pinned on three games: one scripted, one refereed, one real.

Mini-drawmaha has no referee — no engine plays it and no LP has solved it — so
the learner cannot be graded on the game it exists for. It is graded instead on
the two games that CAN say what is right, and the same `traverse()` is pointed
at all three, because a Leduc-specific copy would prove the copy and not the
file:

* **A scripted ten-node tree** pins the four branches exactly. Its states log
  every node they are asked about, so "the traverser walks every action, the
  opponent follows one, the deck follows one" is a count of log entries rather
  than an inference from ledger sums. It is also where the one real trap —
  reach multiplied into the regret weight — is pinned on a spot whose wrong
  weight can be computed by hand.
* **Leduc** grades the learner against the LP referee in `tests/leduc/`. The
  game value converges fast and cleanly under sampling; exploitability falls
  slowly and noisily, so it is held to a trend and a loose bound, never to
  rung 2's vanilla curve. Every bound was calibrated against this exact
  `traverse()`, and the measured numbers sit beside it — including the
  finding that short runs cannot tell a double-weighted walk from a correct
  one, which is why the weights are pinned directly.
* **Mini-drawmaha** is smoke-tested for the things only it has: a four-wide
  draw ledger and a root that is a chance node. On a lazy table, and for one
  iteration on the real packed table, which allocates in about a second.

The million-iteration Leduc run — the only convergence test long enough to
separate a double-weighted walk from a correct one — sits behind
`MINIDRAWMAHA_FULL_CALIBRATION=1`, so the default suite stays short.
"""

from __future__ import annotations

import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.leduc.exploitability import exploitability, expected_value
from drawmaha_solver.leduc.game import DEALS, LeducState
from drawmaha_solver.leduc.infoset_table import new_infoset_table as new_leduc_table
from drawmaha_solver.minidrawmaha.rules.game import (
    DRAW_ACTIONS,
    Action,
    Dealer,
    InfoSet,
    random_deal,
)
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver import regret_rules
from drawmaha_solver.minidrawmaha.solver.mccfr import (
    Solve,
    _pick,
    load_solve,
    new_solve,
    read_run,
    run_iteration,
    save_solve,
    train,
    traverse,
)
from drawmaha_solver.minidrawmaha.solver.regret_rules import (
    Average,
    RegretRule,
    bank_cfr_plus,
    bank_discounted,
    bank_vanilla,
    extra_weights,
)
from drawmaha_solver.regret_matching import RegretMatcher

REFEREE = json.loads(
    (Path(__file__).parents[1] / "leduc" / "referee.json").read_text()
)
LP_VALUE = REFEREE["lp_value_to_p0"]

FULL_CALIBRATION = os.environ.get("MINIDRAWMAHA_FULL_CALIBRATION") == "1"

def leduc_deal(rng: np.random.Generator) -> LeducState:
    """Leduc's root sampler: one of the 30 ordered deals, uniformly."""
    return LeducState(cards=DEALS[rng.integers(len(DEALS))])

BOTH_COLUMNS = (Average.UNIFORM, Average.QUADRATIC)

def new_leduc_table_with(extra_averages: int) -> dict:
    """Leduc's 288 ledgers, each carrying `extra_averages` averaging rows."""
    return {
        key: RegretMatcher(ledger.n_actions, extra_averages=extra_averages)
        for key, ledger in new_leduc_table().items()
    }

def leduc_solve(seed: int, *, table=None, rule=RegretRule.VANILLA, averages=()) -> Solve:
    return new_solve(
        seed,
        table=new_leduc_table_with(len(averages)) if table is None else table,
        deal=leduc_deal,
        rule=rule,
        averages=averages,
    )

@dataclass
class SpyBank:
    """A regret rule that records every bank it is handed, then banks it the vanilla way."""

    banked: list[tuple[RegretMatcher, np.ndarray, int]] = field(default_factory=list)

    def __call__(self, ledger: RegretMatcher, regret: np.ndarray, t: int) -> None:
        self.banked.append((ledger, regret.copy(), t))
        bank_vanilla(ledger, regret, t)

@pytest.fixture
def spy(monkeypatch) -> SpyBank:
    """Stand a SpyBank in for vanilla, so whole iterations bank through it."""
    bank = SpyBank()
    monkeypatch.setitem(regret_rules.RULES, RegretRule.VANILLA, bank)
    return bank

def ledgers_equal(first, second) -> bool:
    """Every slot of every ledger identical, bit for bit, in the same key order."""
    return list(first) == list(second) and all(
        first[key].cumulative_regret.tobytes() == second[key].cumulative_regret.tobytes()
        and first[key].strategy_sum.tobytes() == second[key].strategy_sum.tobytes()
        and first[key].extra_sums.tobytes() == second[key].extra_sums.tobytes()
        and first[key].stamp.tobytes() == second[key].stamp.tobytes()
        for key in first
    )

# ---------------------------------------------------------------------------
# A scripted tree: every branch of the walk, counted
# ---------------------------------------------------------------------------

# The deck picks a side; on the left P0 chooses between asking P1 (who has
# three answers) and ending the hand; on the right P0 has two ways to end it.
# Payoffs are chips to P0 and every terminal pays a different amount, so a
# returned value names the leaves it was built from.
_TREE = {
    "root": ("chance", (("L", 0.25), ("R", 0.75))),
    "L": ("decision", 0, "I-left", ("ask", "stop")),
    "L.ask": ("decision", 1, "J", ("c", "d", "e")),
    "L.ask.c": ("terminal", 1.0),
    "L.ask.d": ("terminal", 2.0),
    "L.ask.e": ("terminal", 4.0),
    "L.stop": ("terminal", 8.0),
    "R": ("decision", 0, "I-right", ("x", "y")),
    "R.x": ("terminal", 16.0),
    "R.y": ("terminal", -32.0),
    # A second tree, where P0's two actions lead to one row "K": what mini-
    # drawmaha's suit relabelling does to two throws from a pair followed by
    # two different draws. One traversal from "S" banks K twice.
    "S": ("decision", 0, "M", ("a", "b")),
    "S.a": ("decision", 0, "K", ("x", "y")),
    "S.b": ("decision", 0, "K", ("x", "y")),
    "S.a.x": ("terminal", 1.0),
    "S.a.y": ("terminal", 3.0),
    "S.b.x": ("terminal", 5.0),
    "S.b.y": ("terminal", -7.0),
}

@dataclass(frozen=True)
class ScriptedState:
    """One node of `_TREE`, logging every node the walk asks about."""

    node: str
    log: list[str] = field(default_factory=list, compare=False)

    def __post_init__(self) -> None:
        self.log.append(self.node)

    @property
    def _spec(self):
        return _TREE[self.node]

    def is_terminal(self) -> bool:
        return self._spec[0] == "terminal"

    def is_chance_node(self) -> bool:
        return self._spec[0] == "chance"

    def chance_outcomes(self):
        return self._spec[1]

    def apply_chance(self, outcome: str) -> ScriptedState:
        return ScriptedState(outcome, self.log)

    @property
    def current_player(self) -> int:
        return self._spec[1]

    def legal_actions(self):
        return self._spec[3]

    def apply(self, action: str) -> ScriptedState:
        return ScriptedState(f"{self.node}.{action}", self.log)

    def infoset(self) -> str:
        return self._spec[2]

    def returns(self) -> tuple[float, float]:
        return (self._spec[1], -self._spec[1])

def scripted_table(extra_averages: int = 0) -> dict[str, RegretMatcher]:
    return {
        key: RegretMatcher(width, extra_averages=extra_averages)
        for key, width in (("I-left", 2), ("J", 3), ("I-right", 2))
    }

def test_a_terminal_returns_the_traversers_chips():
    rng = np.random.default_rng(0)
    for traverser, chips in ((0, 8.0), (1, -8.0)):
        leaf = ScriptedState("L.stop")
        assert traverse(leaf, scripted_table(), traverser, rng, 1) == chips

def test_a_chance_node_follows_exactly_one_outcome():
    for seed in range(20):
        root = ScriptedState("root")
        traverse(root, scripted_table(), 0, np.random.default_rng(seed), 1)
        assert ("L" in root.log) != ("R" in root.log)

def test_the_deck_is_sampled_by_its_probabilities():
    # 0.25 left and 0.75 right: a uniform-index sampler would split them evenly
    # and pass every other test in this file.
    rng = np.random.default_rng(0)
    lefts = 0
    for _ in range(4_000):
        root = ScriptedState("root")
        traverse(root, scripted_table(), 0, rng, 1)
        lefts += "L" in root.log
    assert lefts / 4_000 == pytest.approx(0.25, abs=0.02)

def test_the_traverser_walks_every_action_and_the_opponent_one():
    for seed in range(20):
        start = ScriptedState("L")
        traverse(start, scripted_table(), 0, np.random.default_rng(seed), 1)
        assert {"L.ask", "L.stop"} <= set(start.log)
        answers = [node for node in start.log if node.startswith("L.ask.")]
        assert len(answers) == 1

def test_seated_the_other_way_the_same_spots_swap_roles():
    # With P1 traversing, P0's spot is the opponent's: one of its two actions
    # is followed, and only when that action is "ask" does P1 walk all three.
    for seed in range(20):
        start = ScriptedState("L")
        traverse(start, scripted_table(), 1, np.random.default_rng(seed), 1)
        followed = [node for node in start.log if node in ("L.ask", "L.stop")]
        assert len(followed) == 1
        if followed == ["L.ask"]:
            assert {"L.ask.c", "L.ask.d", "L.ask.e"} <= set(start.log)

def test_the_traverser_hands_the_rule_each_actions_regret_and_banks_no_strategy():
    table, spy = scripted_table(), SpyBank()
    value = traverse(ScriptedState("L"), table, 0, np.random.default_rng(3), 7, bank=spy)
    ((ledger, regret, t),) = spy.banked
    assert (ledger, t) == (table["I-left"], 7)
    # The regret is what each action earned minus the mix's value: "stop" pays
    # 8; "ask" pays whichever answer P1 was sampled into.
    utilities = regret + value
    assert utilities[1] == 8.0
    assert utilities[0] in (1.0, 2.0, 4.0)
    assert not table["I-left"].strategy_sum.any()

def test_regret_weight_is_one_however_rarely_the_spot_is_reached():
    # The gotcha, on a tree small enough to name the wrong answer: with P1
    # traversing, J sits behind the deck's 0.25 and P0's uniform 0.5, so a walk
    # threading reach down would bank it at 0.125. Sampling already charged
    # that probability — J is simply banked on one traversal in eight, and each
    # time at full weight: P1's answers pay −1, −2, −4 against a uniform mix.
    answers = np.array([-1.0, -2.0, -4.0])
    full_weight = answers - np.full(3, 1 / 3) @ answers
    banks = 0
    for seed in range(64):
        table, spy = scripted_table(), SpyBank()
        traverse(ScriptedState("root"), table, 1, np.random.default_rng(seed), 1, bank=spy)
        for ledger, regret, _ in spy.banked:
            if ledger is table["J"]:
                banks += 1
                assert regret.tobytes() == full_weight.tobytes()
                assert table["J"].cumulative_regret.tobytes() == full_weight.tobytes()
    assert banks

def test_the_opponents_bank_carries_the_iteration_and_no_regret():
    table, spy = scripted_table(), SpyBank()
    traverse(ScriptedState("L"), table, 0, np.random.default_rng(3), 7, bank=spy)
    assert all(ledger is not table["J"] for ledger, _, _ in spy.banked)
    assert table["J"].strategy_sum.tobytes() == (7 * np.full(3, 1 / 3)).tobytes()
    assert not table["J"].cumulative_regret.any()

def test_a_row_reached_twice_in_one_traversal_banks_both_regrets():
    # Through "a", K's regret is (1, 3) − 2 = (−1, 1). Through "b", K already
    # plays y, so it is (5, −7) − (−7) = (12, 0). Vanilla adds both; DCFR adds
    # both too and owes iteration 1's discount once, by the sign of the sum —
    # a DCFR that discounted at each bank would halve the −1 before the 12
    # arrived.
    tables = {
        bank: {"M": RegretMatcher(2), "K": RegretMatcher(2)}
        for bank in (bank_vanilla, bank_discounted)
    }
    for bank, table in tables.items():
        traverse(ScriptedState("S"), table, 0, np.random.default_rng(0), 1, bank=bank)
    assert tables[bank_vanilla]["K"].cumulative_regret.tolist() == [11.0, 1.0]
    assert tables[bank_discounted]["K"].cumulative_regret.tolist() == [11.0, 1.0]
    assert tables[bank_discounted]["K"].stamp[0] == 1

def test_cfr_plus_floors_a_row_reached_twice_after_each_bank():
    # The known approximation, pinned so it cannot change unnoticed: CFR+
    # floors after every bank, so K's −1 through "a" is floored to 0 before
    # "b"'s 12 arrives — (12, 1), where flooring the iteration's total once
    # would give (11, 1). About one mini-drawmaha traversal in a thousand;
    # never in Leduc.
    table = {"M": RegretMatcher(2), "K": RegretMatcher(2)}
    traverse(ScriptedState("S"), table, 0, np.random.default_rng(0), 1, bank=bank_cfr_plus)
    assert table["K"].cumulative_regret.tolist() == [12.0, 1.0]

def test_the_extra_columns_bank_the_same_mix_at_their_own_weights():
    table = scripted_table(extra_averages=2)
    weights = extra_weights(BOTH_COLUMNS, 7)
    traverse(ScriptedState("L"), table, 0, np.random.default_rng(3), 7, column_weights=weights)
    mix = np.full(3, 1 / 3)
    np.testing.assert_array_equal(table["J"].extra_sums, [mix, 49 * mix])
    # The traverser's own spot was enumerated, not played: no column banks it.
    assert not table["I-left"].extra_sums.any()

def test_the_value_is_the_traversers_mix_over_what_each_action_earned():
    # Fresh ledgers play uniformly, so the traverser's value at "L" is the plain
    # average of "stop" (8) and the one answer the opponent was sampled into.
    for seed in range(20):
        start = ScriptedState("L")
        value = traverse(start, scripted_table(), 0, np.random.default_rng(seed), 1)
        (answer,) = (node for node in start.log if node.startswith("L.ask."))
        assert value == pytest.approx((_TREE[answer][1] + 8.0) / 2)

def test_an_action_the_opponent_never_plays_is_never_followed():
    # Regret matching zeroes an action outright, and a sampler that fell back to
    # the last index on a rounding tail would still reach it occasionally.
    table = scripted_table()
    table["J"].cumulative_regret[:] = [1.0, 1.0, 0.0]
    rng = np.random.default_rng(0)
    for _ in range(2_000):
        start = ScriptedState("L")
        traverse(start, table, 0, rng, 1)
        assert "L.ask.e" not in start.log

# ---------------------------------------------------------------------------
# Training on Leduc: the weights, the seed, the chunks
# ---------------------------------------------------------------------------

def test_every_leduc_traversal_banks_regret_or_strategy_and_never_both():
    # Over whole traversals, every ledger touched is either the traverser's
    # (regret handed to the rule, strategy sum untouched) or the opponent's
    # (t·σ into the strategy sum, regret untouched) — the gotcha pinned at
    # every ledger, not just one spot. Per traversal, not per iteration: a
    # ledger is banked both ways in one iteration, once from each seat.
    # Iteration t runs at weight t.
    table, rng = new_leduc_table(), np.random.default_rng(5)
    for t in (1, 2, 3):
        for traverser in (0, 1):
            before = {
                key: (
                    ledger.cumulative_regret.copy(),
                    ledger.strategy_sum.copy(),
                    ledger.strategy(),
                )
                for key, ledger in table.items()
            }
            spy = SpyBank()
            traverse(leduc_deal(rng), table, traverser, rng, t, bank=spy)
            regret_banked = {id(ledger) for ledger, _, _ in spy.banked}
            assert regret_banked and all(bank_t == t for _, _, bank_t in spy.banked)
            opponents = 0
            for key, ledger in table.items():
                regret_before, sum_before, sigma = before[key]
                if id(ledger) in regret_banked:
                    assert ledger.strategy_sum.tobytes() == sum_before.tobytes()
                elif not np.array_equal(ledger.strategy_sum, sum_before):
                    opponents += 1
                    np.testing.assert_allclose(ledger.strategy_sum - sum_before, t * sigma)
                    assert ledger.cumulative_regret.tobytes() == regret_before.tobytes()
            assert opponents

def test_training_is_reproducible_at_a_seed():
    first, second = train(leduc_solve(3), 200), train(leduc_solve(3), 200)
    assert ledgers_equal(first.table, second.table)
    other = train(leduc_solve(4), 200)
    assert not ledgers_equal(first.table, other.table)

def test_chunked_training_equals_straight_training():
    chunked = train(train(leduc_solve(11), 10), 10)
    straight = train(leduc_solve(11), 20)
    assert chunked.iteration == straight.iteration == 20
    assert ledgers_equal(chunked.table, straight.table)

def test_zero_iterations_are_rejected():
    with pytest.raises(ValueError, match="at least 1"):
        train(leduc_solve(0), 0)

def test_every_leduc_ledger_is_reached(spy):
    # Reached means banked at all. A nonzero STRATEGY sum alone is the wrong
    # test: that is banked only when the owner is sampled into the spot, and a
    # spot behind the owner's own zero-probability action is never sampled —
    # its own-reach weight is genuinely 0 (8 of the 288 at this seed and
    # length). Those are reached as the traverser, and handed to the rule.
    solve = train(leduc_solve(2), 2_000)
    regret_banked = {id(ledger) for ledger, _, _ in spy.banked}
    assert all(
        id(ledger) in regret_banked or ledger.strategy_sum.any()
        for ledger in solve.table.values()
    )

# ---------------------------------------------------------------------------
# The rules on the walk: today's learner bit for bit, and the other three
# ---------------------------------------------------------------------------

def reference_traverse(state, table, traverser: int, rng, t: int) -> float:
    """The walk as it stood before regret rules: every bank through `RegretMatcher.update`.

    Kept verbatim as the regression oracle. The walk now banks straight into
    the ledger slots through a rule; under vanilla with no extra columns that
    must be the same floating-point arithmetic `update` did at weights (1, 0)
    and (0, t), so the two produce identical bytes, not merely close numbers.
    """
    if state.is_terminal():
        return state.returns()[traverser]
    if state.is_chance_node():
        outcomes = state.chance_outcomes()
        picked = _pick(rng, [probability for _, probability in outcomes])
        return reference_traverse(state.apply_chance(outcomes[picked][0]), table, traverser, rng, t)
    ledger = table[state.infoset()]
    actions = state.legal_actions()
    sigma = ledger.strategy()
    if state.current_player == traverser:
        utilities = np.array(
            [
                reference_traverse(state.apply(action), table, traverser, rng, t)
                for action in actions
            ]
        )
        ledger.update(utilities, regret_weight=1.0, strategy_weight=0.0)
        return float(sigma @ utilities)
    ledger.update(np.zeros(len(actions)), regret_weight=0.0, strategy_weight=float(t))
    return reference_traverse(state.apply(actions[_pick(rng, sigma)]), table, traverser, rng, t)

def reference_train(solve: Solve, iterations: int) -> Solve:
    for _ in range(iterations):
        t = solve.iteration + 1
        for traverser in (0, 1):
            reference_traverse(solve.deal(solve.rng), solve.table, traverser, solve.rng, t)
        solve.iteration = t
    return solve

@pytest.mark.parametrize(
    ("make", "iterations"),
    [
        (lambda: leduc_solve(3), 2_000),
        (lambda: new_solve(0, table=LazyTable(), deal=Dealer(POT_LIMIT_26)), 50),
    ],
    ids=["leduc", "minidrawmaha"],
)
def test_vanilla_without_columns_is_the_learner_before_rules_bit_for_bit(make, iterations):
    ruled, reference = train(make(), iterations), reference_train(make(), iterations)
    assert ledgers_equal(ruled.table, reference.table)
    assert ruled.rng.bit_generator.state == reference.rng.bit_generator.state

@pytest.mark.parametrize("rule", list(RegretRule))
def test_every_rule_is_reproducible_and_trains_the_same_in_chunks(rule):
    straight = train(leduc_solve(11, rule=rule, averages=BOTH_COLUMNS), 60)
    again = train(leduc_solve(11, rule=rule, averages=BOTH_COLUMNS), 60)
    chunked = train(train(leduc_solve(11, rule=rule, averages=BOTH_COLUMNS), 25), 35)
    assert chunked.iteration == 60
    assert ledgers_equal(straight.table, again.table)
    assert ledgers_equal(straight.table, chunked.table)

def test_the_four_rules_train_four_different_tables():
    tables = [train(leduc_solve(11, rule=rule), 60).table for rule in RegretRule]
    for first in range(4):
        for second in range(first + 1, 4):
            assert not ledgers_equal(tables[first], tables[second])

def test_the_rules_leave_their_marks():
    # CFR+ never holds a negative regret; DCFR stamps every row it banks, with
    # an iteration it has run; the others never stamp.
    for rule in RegretRule:
        table = train(leduc_solve(11, rule=rule), 60).table
        regrets = np.concatenate([ledger.cumulative_regret for ledger in table.values()])
        stamps = np.array([ledger.stamp[0] for ledger in table.values()])
        if rule is RegretRule.CFR_PLUS:
            assert regrets.min() == 0.0
        else:
            assert regrets.min() < 0.0
        if rule is RegretRule.DCFR:
            banked = [
                ledger.stamp[0] for ledger in table.values() if ledger.cumulative_regret.any()
            ]
            assert banked and all(1 <= stamp <= 60 for stamp in banked)
        else:
            assert not stamps.any()

def test_at_iteration_one_every_column_banks_the_same_numbers():
    # Weights 1, t and t² all equal 1 at t = 1, so one iteration pins that the
    # columns bank the primary's very strategies, in the primary's places.
    solve = train(leduc_solve(4, averages=BOTH_COLUMNS), 1)
    for ledger in solve.table.values():
        for row in ledger.extra_sums:
            assert row.tobytes() == ledger.strategy_sum.tobytes()

def test_a_run_refuses_a_rule_or_column_it_does_not_know():
    with pytest.raises(ValueError, match="'rm-plus'"):
        leduc_solve(0, rule="rm-plus")
    with pytest.raises(ValueError, match="'cubic'"):
        leduc_solve(0, averages=("cubic",))

def test_a_run_refuses_a_table_without_a_row_per_column():
    # A table one row short would crash on the first bank; one with a row too
    # many would broadcast a single column's weights into both rows silently.
    with pytest.raises(ValueError, match="1 extra averaging row"):
        leduc_solve(0, table=new_leduc_table_with(1), averages=BOTH_COLUMNS)
    with pytest.raises(ValueError, match="2 extra averaging rows"):
        leduc_solve(0, table=new_leduc_table_with(2), averages=(Average.UNIFORM,))

def test_rules_and_columns_are_accepted_by_name():
    solve = leduc_solve(0, rule="dcfr", averages=("uniform", "quadratic"))
    assert solve.rule is RegretRule.DCFR
    assert solve.averages == BOTH_COLUMNS

# ---------------------------------------------------------------------------
# Convergence on Leduc, against the LP referee
# ---------------------------------------------------------------------------

def grade(solve: Solve, column: Average = Average.LINEAR) -> tuple[float, float]:
    """(exploitability, P0's game value) of one of a solve's averages."""
    strategies = {
        key: regret_rules.column_average(ledger, column, solve.averages)
        for key, ledger in solve.table.items()
    }
    return exploitability(strategies), expected_value(strategies)[0]

def leduc_trajectory(rule: RegretRule, seed: int, marks: tuple[int, ...]) -> list[dict]:
    """Grades of every column of one run, at each of `marks` iterations.

    Module-level so a process pool can run the four rules side by side: each
    rule's trajectory is its own run, and four of them one after another
    would push the default suite past its minute.
    """
    solve, done, grades = leduc_solve(seed, rule=rule, averages=BOTH_COLUMNS), 0, []
    for mark in marks:
        train(solve, mark - done)
        done = mark
        grades.append({column: grade(solve, column) for column in Average})
    return grades

def trajectories_side_by_side(seed: int, marks: tuple[int, ...]) -> dict[RegretRule, list[dict]]:
    """`leduc_trajectory` for all four rules at once, one process each.

    Spawned workers import this module by its pytest name, `tests.minidrawmaha.
    test_mccfr`, which resolves only with the repo root on the path they
    inherit — hence the prepend, undone when the pool is.
    """
    rules = list(RegretRule)
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(Path(__file__).parents[2]))
        # Spawn on every platform: a fork would copy the parent whole, and a
        # forkserver started earlier would not have seen the prepend.
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=len(rules), mp_context=context) as pool:
            runs = pool.map(leduc_trajectory, rules, [seed] * len(rules), [marks] * len(rules))
            return dict(zip(rules, runs, strict=True))

# Calibrated against this traverse() on 2026-09-30, seeds 1-3, exploitability
# of each rule's columns (and the widest |value - LP| at 50k):
#
#                        10k                 50k                 200k
#   vanilla  linear   0.177-0.404  ->  0.148-0.257 (0.008) -> 0.101-0.132
#   vanilla  uniform  0.115-0.148  ->  0.058-0.074 (0.005) -> 0.030-0.039
#   CFR+     linear   0.177-0.196  ->  0.082-0.095 (0.012) -> 0.045-0.049
#   LCFR     linear   0.127-0.178  ->  0.053-0.070 (0.006) -> 0.026-0.042
#   DCFR     linear   0.174-0.186  ->  0.081-0.082 (0.010) -> 0.043-0.048
#   DCFR     quadratic 0.165-0.176 ->  0.077-0.085 (0.009) -> 0.043-0.050
#
# The finding in the second row: under sampling, vanilla's UNIFORM average
# beats the linear one it has always reported at every length — 1.5-2.7x at
# 10k, about 3x at 50k and 200k, about 4x at a million. Measured, not yet
# explained. It is consistent with vanilla CFR's regret bound, which is a
# bound on the UNIFORM average — linear averaging carries a guarantee only
# with regrets weighted to match, as in LCFR and CFR+ — and with a
# t-weighted average's smaller effective sample, hence more sampling noise.
# The three other rules are the ones whose linear column is the good one.
#
# Each bound sits 1.3-1.5x above the worst seed, and every new rule's bound
# sits below vanilla-linear's seed-1 0.257: a rule that silently fell back to
# vanilla fails its own gate. Seed 1 runs because the vanilla gate has always
# run on it; it is the slowest of the three for vanilla at 50k.
#
# The gates follow ONE deterministic trajectory per rule, so they are not
# flaky, but they are tied to it: anything that changes how the walk consumes
# the RNG (a change to `_pick`, the traversal order, the deal) moves seed 1 onto
# another trajectory and can trip a gate with no real regression. Re-measure
# the three seeds before reading a failure after such a change as a broken walk.
#
# What these gates do NOT do at 50k is catch a double-weighted walk. A walk
# that threads the opponent's reach into the regret weight measured 0.24-0.34
# at 50k with a value gap of 0.0002-0.0054 — inside vanilla's bound. The spy
# tests above are what catch it in the default run; only the million-iteration
# run below separates the two by convergence (the mutant stalls at 0.14-0.20).
# Threading the CHANCE reach in is not detectable at all on either game, and
# not wrong in effect: every chance probability at one public point is the
# same number, so it rescales a ledger's regrets uniformly and regret matching
# reads only their ratios.
GATES_AT_50K = [
    (RegretRule.VANILLA, Average.LINEAR, 0.35),
    (RegretRule.VANILLA, Average.UNIFORM, 0.10),
    (RegretRule.CFR_PLUS, Average.LINEAR, 0.13),
    (RegretRule.LCFR, Average.LINEAR, 0.10),
    (RegretRule.DCFR, Average.LINEAR, 0.12),
    (RegretRule.DCFR, Average.QUADRATIC, 0.12),
]
GATE_IDS = [f"{rule.value}-{column.value}" for rule, column, _ in GATES_AT_50K]

@pytest.fixture(scope="module")
def seed_one_trajectories():
    return trajectories_side_by_side(1, (10_000, 50_000))

@pytest.mark.parametrize(("rule", "column", "_"), GATES_AT_50K, ids=GATE_IDS)
def test_leduc_game_value_approaches_the_lp_value(seed_one_trajectories, rule, column, _):
    _, late = seed_one_trajectories[rule]
    _, value = late[column]
    assert abs(value - LP_VALUE) < 0.02

@pytest.mark.parametrize(("rule", "column", "bound"), GATES_AT_50K, ids=GATE_IDS)
def test_leduc_exploitability_falls_under_sampling(seed_one_trajectories, rule, column, bound):
    # The bounds are smoke tests, not targets: rung 2's vanilla walk reaches
    # 0.011 in 2,000 full-tree iterations, and a sampled walk is never judged
    # against that curve.
    early, late = seed_one_trajectories[rule]
    assert late[column][0] < early[column][0]
    assert late[column][0] < bound

# At a million iterations, seeds 1-3 (widest |value - LP| 0.0027 anywhere):
#
#   vanilla linear 0.046-0.055   vanilla uniform 0.012-0.013   CFR+ 0.020-0.022
#   LCFR linear    0.012-0.014   DCFR linear     0.020-0.020   DCFR quadratic 0.018-0.020
#
# Vanilla-linear's opponent-reach mutant stalls at 0.14-0.20, so its 0.10
# bound sits between the two with room on both sides; the others sit about
# 1.5x above their worst seed.
GATES_AT_1M = [
    (RegretRule.VANILLA, Average.LINEAR, 0.10),
    (RegretRule.VANILLA, Average.UNIFORM, 0.02),
    (RegretRule.CFR_PLUS, Average.LINEAR, 0.035),
    (RegretRule.LCFR, Average.LINEAR, 0.02),
    (RegretRule.DCFR, Average.LINEAR, 0.03),
    (RegretRule.DCFR, Average.QUADRATIC, 0.03),
]

@pytest.fixture(scope="module")
def seed_one_millions():
    return trajectories_side_by_side(1, (2_000, 1_000_000))

@pytest.mark.skipif(
    not FULL_CALIBRATION,
    reason="a million Leduc iterations per rule is ~6 min; set MINIDRAWMAHA_FULL_CALIBRATION=1",
)
@pytest.mark.parametrize(
    ("rule", "column", "bound"),
    GATES_AT_1M,
    ids=[f"{rule.value}-{column.value}" for rule, column, _ in GATES_AT_1M],
)
def test_a_million_iterations_converge_under_every_rule(seed_one_millions, rule, column, bound):
    start, final = (grades[column] for grades in seed_one_millions[rule])
    assert final[0] < bound
    assert final[0] < start[0] / 5
    assert abs(final[1] - LP_VALUE) < 0.005

# ---------------------------------------------------------------------------
# Mini-drawmaha: the draw, and a root that is a chance node
# ---------------------------------------------------------------------------

class LazyTable(dict):
    """A ledger table that allocates on first touch — a test double only.

    The real table refuses unknown keys on purpose; this one exists so the
    walk can run on mini-drawmaha on a dict of ledgers, the kind of table
    Leduc uses, without allocating keys it will mostly never reach.
    """

    def __init__(self, extra_averages: int = 0):
        super().__init__()
        self.extra_averages = extra_averages

    def __missing__(self, infoset: InfoSet) -> RegretMatcher:
        width = len(infoset.legal_actions())
        ledger = self[infoset] = RegretMatcher(width, extra_averages=self.extra_averages)
        return ledger

def test_draw_spots_bank_four_wide_regrets(spy):
    table = LazyTable()
    solve = train(new_solve(0, table=table, deal=Dealer(POT_LIMIT_26)), 20)
    draws = [key for key in table if key.is_draw_decision()]
    assert draws
    assert all(table[key].n_actions == len(DRAW_ACTIONS) == 4 for key in draws)
    assert {key.player for key in table} == {0, 1}
    draw_ledgers = {id(table[key]) for key in draws}
    assert any(id(ledger) in draw_ledgers for ledger, _, _ in spy.banked)
    for ledger, regret, _ in spy.banked:
        assert regret.shape == (ledger.n_actions,)
        assert np.all(np.isfinite(regret))
    assert solve.iteration == 20

@pytest.mark.parametrize("rule", list(RegretRule))
def test_every_rule_trains_on_mini_drawmaha(rule):
    # Every rule and both columns through the draw's four-wide rows. Thirty
    # iterations are too few to reach a row twice in one traversal (about one
    # traversal in a thousand does); the scripted tree above pins that case,
    # and the calibration run below meets it on the real game.
    table = LazyTable(extra_averages=2)
    solve = train(new_solve(0, table=table, deal=Dealer(POT_LIMIT_26), rule=rule, averages=BOTH_COLUMNS), 30)
    assert solve.iteration == 30
    assert any(ledger.extra_sums.any() for ledger in table.values())
    if rule is RegretRule.DCFR:
        assert any(ledger.stamp[0] for ledger in table.values())

@pytest.mark.skipif(
    not FULL_CALIBRATION,
    reason="3,000 mini-drawmaha iterations is ~15 s; set MINIDRAWMAHA_FULL_CALIBRATION=1",
)
def test_dcfr_trains_through_the_rows_mini_drawmaha_reaches_twice(monkeypatch):
    # Seed 0 reaches a row twice in one traversal a few times in 3,000 DCFR
    # iterations. Before the discount was deferred to the next visit, DCFR
    # raised at the first repeat; now the run must meet repeats, survive them,
    # and leave every regret finite once settled.
    banked = []

    def recording(ledger, regret, t):
        banked.append((ledger, t))
        bank_discounted(ledger, regret, t)

    monkeypatch.setitem(regret_rules.RULES, RegretRule.DCFR, recording)
    solve = train(new_solve(0, table=LazyTable(), deal=Dealer(POT_LIMIT_26), rule="dcfr"), 3_000)
    # A row belongs to one seat and is banked only in that seat's traversal,
    # so a (row, iteration) pair seen twice is a repeat within one traversal.
    pairs = [(id(ledger), t) for ledger, t in banked]
    assert len(pairs) > len(set(pairs))
    for ledger, _ in banked:
        assert np.all(np.isfinite(regret_rules.settled_regret(ledger, solve.iteration)))

def test_mini_drawmahas_root_is_dealt_by_the_deck_first():
    # `random_deal` hands back a state with no board card: the walk's first act
    # is a chance sample, so the first key it reaches already holds one card.
    table = LazyTable()
    train(new_solve(0, table=table, deal=Dealer(POT_LIMIT_26)), 1)
    assert all(len(key.board) >= 1 for key in table)

def test_mini_drawmahas_deck_deals_one_probability_per_public_point():
    # The claim that makes threading the chance reach inert: at one public
    # point every world sees the same chance probabilities, because the deck
    # deals combinations of the stub uniformly and the stub's size is public.
    # Many deals walked down one public line — call every bet, throw one card
    # at every draw — must meet the same probabilities at every chance node.
    rng = np.random.default_rng(0)
    lines = set()
    for _ in range(200):
        state, line = random_deal(rng, POT_LIMIT_26), []
        while not state.is_terminal():
            if state.is_chance_node():
                outcomes = state.chance_outcomes()
                probabilities = {probability for _, probability in outcomes}
                assert len(probabilities) == 1
                line.append((len(outcomes), probabilities.pop()))
                state = state.apply_chance(outcomes[rng.integers(len(outcomes))][0])
            elif state.is_draw_decision():
                state = state.apply(Action.THROW_LOW)
            else:
                state = state.apply(Action.CHECK_CALL)
        lines.add(tuple(line))
    assert len(lines) == 1
    assert len(next(iter(lines))) >= 4

def test_one_iteration_on_the_real_table():
    # The whole packed table, read row by row from its arrays: walking 6.2
    # million windows to count the touched ledgers would cost more than the
    # iteration.
    table = train(new_solve(0, deal=Dealer(POT_LIMIT_26)), 1).table
    starts = np.cumsum(table.widths()) - table.widths()
    touched = np.abs(table.strategy_sum) + np.abs(table.cumulative_regret)
    changed = np.count_nonzero(np.add.reduceat(touched, starts))
    assert 0 < changed <= 200

# ---------------------------------------------------------------------------
# Checkpoints
# ---------------------------------------------------------------------------

def test_save_load_round_trip_is_exact(tmp_path):
    solve = train(leduc_solve(9), 100)
    path = tmp_path / "solve.npz"
    save_solve(solve, path)
    loaded = load_solve(path, table=new_leduc_table(), deal=leduc_deal)
    assert ledgers_equal(solve.table, loaded.table)
    assert (loaded.iteration, loaded.seed) == (100, 9)
    assert loaded.rng.bit_generator.state == solve.rng.bit_generator.state

def test_a_resumed_solve_matches_an_uninterrupted_one(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(train(leduc_solve(9), 100), path)
    resumed = train(load_solve(path, table=new_leduc_table(), deal=leduc_deal), 100)
    straight = train(leduc_solve(9), 200)
    assert resumed.iteration == 200
    assert ledgers_equal(resumed.table, straight.table)

def test_load_refuses_a_table_of_another_shape(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(train(leduc_solve(9), 10), path)
    table = new_leduc_table()
    last = list(table)[-1]
    table[last] = RegretMatcher(table[last].n_actions + 1)
    with pytest.raises(ValueError, match="width"):
        load_solve(path, table=table, deal=leduc_deal)

def test_save_refuses_an_empty_table(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        save_solve(new_solve(0, table={}, deal=leduc_deal), tmp_path / "solve.npz")

def test_save_refuses_a_stream_it_cannot_restore(tmp_path):
    solve = leduc_solve(9)
    solve.rng = np.random.Generator(np.random.Philox(9))
    with pytest.raises(ValueError, match="PCG64"):
        save_solve(solve, tmp_path / "solve.npz")

def test_load_refuses_an_unrestorable_stream_before_touching_the_table(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(train(leduc_solve(9), 10), path)
    with np.load(path) as saved:
        arrays = dict(saved)
    state = json.loads(str(arrays["rng_state"]))
    state["bit_generator"] = "Philox"
    arrays["rng_state"] = np.str_(json.dumps(state))
    np.savez(path, **arrays)
    table = new_leduc_table()
    with pytest.raises(ValueError, match="PCG64"):
        load_solve(path, table=table, deal=leduc_deal)
    assert not any(
        ledger.cumulative_regret.any() or ledger.strategy_sum.any()
        for ledger in table.values()
    )

def test_load_refuses_a_table_of_another_size(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(train(leduc_solve(9), 10), path)
    table = new_leduc_table()
    del table[list(table)[-1]]
    with pytest.raises(ValueError, match="ledgers"):
        load_solve(path, table=table, deal=leduc_deal)

def ruled_run(iterations: int, *, rule=RegretRule.DCFR, averages=BOTH_COLUMNS) -> Solve:
    return train(leduc_solve(9, rule=rule, averages=averages), iterations)

def untouched(table) -> bool:
    return not any(
        ledger.cumulative_regret.any()
        or ledger.strategy_sum.any()
        or ledger.extra_sums.any()
        or ledger.stamp.any()
        for ledger in table.values()
    )

def test_a_ruled_run_round_trips_exactly(tmp_path):
    # Every slot: DCFR's stamps and both columns ride along with the sums.
    solve = ruled_run(100)
    path = tmp_path / "solve.npz"
    save_solve(solve, path)
    loaded = load_solve(
        path, table=new_leduc_table_with(2), deal=leduc_deal, rule="dcfr", averages=BOTH_COLUMNS
    )
    assert ledgers_equal(solve.table, loaded.table)
    assert (loaded.rule, loaded.averages, loaded.iteration) == (RegretRule.DCFR, BOTH_COLUMNS, 100)
    assert any(ledger.stamp[0] for ledger in loaded.table.values())
    assert loaded.rng.bit_generator.state == solve.rng.bit_generator.state

@pytest.mark.parametrize("rule", list(RegretRule))
def test_a_resumed_ruled_run_matches_an_uninterrupted_one(tmp_path, rule):
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(50, rule=rule), path)
    resumed = train(
        load_solve(
            path, table=new_leduc_table_with(2), deal=leduc_deal, rule=rule, averages=BOTH_COLUMNS
        ),
        50,
    )
    assert ledgers_equal(resumed.table, ruled_run(100, rule=rule).table)

def test_load_refuses_another_rule_before_touching_the_table(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(10), path)
    table = new_leduc_table_with(2)
    with pytest.raises(ValueError, match="'dcfr'.*'lcfr'"):
        load_solve(path, table=table, deal=leduc_deal, rule="lcfr", averages=BOTH_COLUMNS)
    assert untouched(table)

def test_load_refuses_other_columns_before_touching_the_table(tmp_path):
    # Order counts: the same two names in the other order would pour the
    # uniform sums into the quadratic row.
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(10), path)
    table = new_leduc_table_with(2)
    with pytest.raises(ValueError, match="columns"):
        load_solve(
            path, table=table, deal=leduc_deal, rule="dcfr", averages=("quadratic", "uniform")
        )
    assert untouched(table)

def test_load_refuses_a_table_without_a_row_per_column(tmp_path):
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(10), path)
    table = new_leduc_table_with(1)
    with pytest.raises(ValueError, match="1 extra averaging row"):
        load_solve(path, table=table, deal=leduc_deal, rule="dcfr", averages=BOTH_COLUMNS)
    assert untouched(table)

def test_a_checkpoint_from_before_rules_loads_as_vanilla(tmp_path):
    # A file saved before this change has no rule, columns, extra sums or
    # stamps; it was a vanilla run with none of them, and loads as one.
    path = tmp_path / "solve.npz"
    solve = train(leduc_solve(9), 100)
    save_solve(solve, path)
    with np.load(path) as saved:
        new_keys = ("rule", "averages", "extra_sums", "stamps")
        arrays = {key: saved[key] for key in saved.files if key not in new_keys}
    np.savez(path, **arrays)
    loaded = load_solve(path, table=new_leduc_table(), deal=leduc_deal)
    assert ledgers_equal(solve.table, loaded.table)
    assert (loaded.rule, loaded.averages) == (RegretRule.VANILLA, ())
    with pytest.raises(ValueError, match="'vanilla'.*'dcfr'"):
        load_solve(path, table=new_leduc_table(), deal=leduc_deal, rule="dcfr")

def test_a_checkpoint_says_what_run_it_holds_before_anything_is_allocated(tmp_path):
    # What a grader needs first: the rule and the columns, to size the table
    # it will pour the checkpoint into.
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(10), path)
    assert read_run(path) == (RegretRule.DCFR, BOTH_COLUMNS)
    save_solve(train(leduc_solve(9), 10), path)
    assert read_run(path) == (RegretRule.VANILLA, ())

def test_load_refuses_a_corrupt_column_block_before_touching_the_table(tmp_path):
    # The stamps and the extra sums are checked against the widths up front;
    # zip(strict=True) alone would notice a short array only after writing
    # every ledger before it.
    path = tmp_path / "solve.npz"
    save_solve(ruled_run(10), path)
    for key in ("stamps", "extra_sums"):
        with np.load(path) as saved:
            arrays = dict(saved)
        arrays[key] = arrays[key][..., :-1]
        corrupt = tmp_path / f"corrupt-{key}.npz"
        np.savez(corrupt, **arrays)
        table = new_leduc_table_with(2)
        with pytest.raises(ValueError, match=key):
            load_solve(corrupt, table=table, deal=leduc_deal, rule="dcfr", averages=BOTH_COLUMNS)
        assert untouched(table)
