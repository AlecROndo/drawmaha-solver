"""The friction sweep's dynamics readouts and its script's schedule.

* **Average readout.** `packed_average_strategy` gives every row's strategy sum
  normalised, uniform where the row was never averaged — the numbers
  `RegretMatcher.average_strategy` gives row by row.
* **Row distance.** `row_total_variation` is half the L1 distance per row, so two
  identical strategies are 0 apart and two disjoint ones are 1.
* **Dynamics line.** One line per log point: how far play moved since the last
  point, how far it sits from the average and from the reference, each over
  visited rows and weighted by the row's averaging mass.
* **Sweep.** Sixteen arms with unique names; μ = 10 at half, base and double
  reset; μ = 0 and μ = 10 repeated on seed 1.
* **Schedule.** Every reset, mark, log point and save lands on its own
  iteration; a hand count that is not a whole iteration is refused.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.rules.enumeration import all_infosets
from drawmaha_solver.minidrawmaha.solver.friction import (
    packed_average_strategy,
    packed_current_strategy,
    row_total_variation,
)
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "minidrawmaha" / "friction_experiment.py"

def load_script():
    spec = importlib.util.spec_from_file_location("friction_experiment", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def small_table(seed: int = 0) -> PackedTable:
    keys = [key for _, key in zip(range(40), all_infosets())]
    table = PackedTable.listed(keys)
    rng = np.random.default_rng(seed)
    table.cumulative_regret[:] = rng.normal(size=table.cumulative_regret.size)
    table.strategy_sum[:] = np.abs(rng.normal(size=table.strategy_sum.size))
    start, width = table.slot_of(keys[3])[1:]
    table.strategy_sum[start : start + width] = 0.0  # one row never averaged
    return table

def test_the_average_readout_matches_each_ledger():
    table = small_table()
    flat = packed_average_strategy(table)
    for key, ledger in table.items():
        _, start, width = table.slot_of(key)
        np.testing.assert_allclose(flat[start : start + width], ledger.average_strategy())

def test_row_total_variation_is_half_the_l1_per_row():
    widths = np.array([2, 3])
    a = np.array([1.0, 0.0, 0.2, 0.3, 0.5])
    b = np.array([0.0, 1.0, 0.2, 0.3, 0.5])
    np.testing.assert_allclose(row_total_variation(a, b, widths), [1.0, 0.0])

def test_the_dynamics_line_reads_movement_and_gaps():
    script = load_script()
    table = small_table()
    current = packed_current_strategy(table)
    line = script.dynamics_line(table, previous=current, reference=current)
    assert line["move_rows"] == 0.0 and line["move_weighted"] == 0.0
    assert line["ref_gap_rows"] == 0.0
    assert 0.0 < line["avg_gap_rows"] <= 1.0
    assert line["visited_rows"] == pytest.approx(39 / 40)
    shifted = np.roll(current, 1)
    moved = script.dynamics_line(table, previous=shifted, reference=shifted)
    assert moved["move_rows"] > 0.0 and moved["ref_gap_weighted"] > 0.0

def test_the_schedule_holds_every_event_and_refuses_partial_iterations():
    script = load_script()
    events = script.events(reset_every=3, marks=[5, 10], logs=[4], saves=[10])
    assert events == [3, 4, 5, 6, 9, 10]
    with pytest.raises(SystemExit):
        script.iterations(15, 10, "--marks")

def test_the_sweep_holds_half_and_double_resets_paired_seeds_and_unique_names():
    spec = importlib.util.spec_from_file_location(
        "friction_sweep", ROOT / "scripts" / "minidrawmaha" / "friction_sweep.py")
    sweep = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = sweep  # dataclasses look their module up by name
    spec.loader.exec_module(sweep)
    arms = sweep.arms()
    assert len(arms) == 16 and len({arm.name for arm in arms}) == 16
    for rule in ("cfr+", "lcfr"):
        resets = {a.reset_hands for a in arms if a.rule == rule and a.mu == 10.0}
        assert resets == {5_000, 10_000, 20_000}
        assert {(a.mu, a.seed) for a in arms if a.rule == rule and a.seed == 1} == {(0.0, 1), (10.0, 1)}
    cmd = sweep.command(arms[0], Path("out"))
    assert cmd[cmd.index("--marks") + 1:cmd.index("--out")][-1] == "10000000"
