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
* **The run loop.** Each log line comes before the drift taken at the same
  reset and reads the same snapshot, for a friction arm and a control alike; a
  rerun into existing files, a negative μ and a save past the last mark are refused.
* **Schedule.** Every reset, mark, log point and save lands on its own
  iteration; a hand count that is not a whole iteration is refused.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.minidrawmaha.rules.enumeration import all_infosets
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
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
    keys = [key for _, key in zip(range(40), all_infosets(POT_LIMIT_26))]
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
    moved = current.copy()
    key = next(iter(table))
    _, start, width = table.slot_of(key)
    moved[start : start + width] = np.eye(width)[0]  # one row moved, every other row still
    expected_tv = 0.5 * np.abs(current[start : start + width] - moved[start : start + width]).sum()
    mass = np.array([table.strategy_sum[table.slot_of(k)[1] : table.slot_of(k)[1] + table.slot_of(k)[2]].sum()
                     for k in table])
    line = script.dynamics_line(table, previous=moved, reference=moved)
    assert line["move_rows"] == pytest.approx(expected_tv / 39, abs=1e-6)
    assert line["move_weighted"] == pytest.approx(expected_tv * mass[0] / mass.sum(), abs=1e-6)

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
    assert cmd[cmd.index("--marks") + 1:cmd.index("--out")][-1] == "5000000"


def run_main(script, monkeypatch, tmp_path, *extra):
    monkeypatch.setattr(script, "exploitability", lambda strategy, game: 1.0)
    monkeypatch.setattr(script, "minidrawmaha_game", lambda settings: None)
    monkeypatch.setattr("sys.argv", ["friction_experiment.py", "--rule", "cfr+", "--marks", "400",
                                     "--reset-hands", "200", "--log-hands", "200",
                                     "--out", str(tmp_path / "a.jsonl"),
                                     "--dynamics", str(tmp_path / "a.dyn.jsonl"), *extra])
    script.main()
    return [json.loads(line) for line in (tmp_path / "a.dyn.jsonl").read_text().splitlines()]

@pytest.mark.parametrize("mu", ["0", "5"])
def test_main_logs_then_takes_the_drift_before_each_reset(monkeypatch, tmp_path, mu):
    script = load_script()
    lines = run_main(script, monkeypatch, tmp_path, "--mu", mu)
    assert [line["kind"] for line in lines] == ["log", "reset", "log", "reset"]
    for log, reset in zip(lines[0::2], lines[1::2]):  # same table, same snapshot
        assert log["ref_gap_rows"] == reset["drift_rows"]
    assert lines[2]["move_rows"] > 0.0
    with pytest.raises(SystemExit):  # a rerun never appends to the first run's files
        run_main(script, monkeypatch, tmp_path, "--mu", mu)

def test_a_negative_mu_or_a_save_past_the_last_mark_is_refused(monkeypatch, tmp_path):
    script = load_script()
    with pytest.raises(SystemExit):
        run_main(script, monkeypatch, tmp_path, "--mu", "-1")
    with pytest.raises(SystemExit):
        run_main(script, monkeypatch, tmp_path / "b", "--save-table", str(tmp_path / "t.npz"),
                 "--save-at", "600")


def run_arm(script, monkeypatch, out: Path, *args):
    """One stubbed-grade run of the script with `args`, its records under `out`."""
    monkeypatch.setattr(script, "exploitability", lambda strategy, game: 1.0)
    monkeypatch.setattr(script, "minidrawmaha_game", lambda settings: None)
    monkeypatch.setattr("sys.argv", ["friction_experiment.py", "--rule", "cfr+",
                                     "--reset-hands", "200", "--log-hands", "200",
                                     "--out", str(out / "a.jsonl"),
                                     "--dynamics", str(out / "a.dyn.jsonl"), *args])
    script.main()
    return [json.loads(line) for line in (out / "a.dyn.jsonl").read_text().splitlines()]

def _without_clock(lines):
    return [{k: v for k, v in line.items() if k not in ("seconds", "resumed_from_hands")}
            for line in lines]

@pytest.mark.parametrize("mu", ["0", "5"])
def test_a_resumed_run_continues_the_uninterrupted_one_exactly(monkeypatch, tmp_path, mu):
    script = load_script()
    whole, rest = tmp_path / "whole", tmp_path / "rest"
    lines = run_arm(script, monkeypatch, whole, "--mu", mu, "--marks", "200", "400",
                    "--save-table", str(whole / "t.npz"), "--save-at", "200", "400")
    resumed = run_arm(script, monkeypatch, rest, "--mu", mu, "--marks", "400",
                      "--resume-from", str(whole / "t-200h.npz"), "--resume-hands", "200",
                      "--save-table", str(rest / "t.npz"))
    assert _without_clock(resumed) == _without_clock([l for l in lines if l["iteration"] > 20])
    assert all(line["resumed_from_hands"] == 200 for line in resumed)
    with np.load(whole / "t-400h.npz") as a, np.load(rest / "t.npz") as b:
        assert sorted(a.files) == sorted(b.files)
        for name in a.files:
            np.testing.assert_array_equal(a[name], b[name])

def test_a_resume_off_a_reset_or_log_point_or_past_the_marks_is_refused(monkeypatch, tmp_path):
    script = load_script()
    whole = tmp_path / "whole"
    run_arm(script, monkeypatch, whole, "--marks", "200", "--save-table", str(whole / "t.npz"))
    for hands, marks in (("100", "400"), ("200", "200")):
        with pytest.raises(SystemExit):
            run_arm(script, monkeypatch, tmp_path / f"r{hands}-{marks}", "--marks", marks,
                    "--resume-from", str(whole / "t.npz"), "--resume-hands", hands)

def test_a_resume_that_disagrees_with_the_saved_run_is_refused(monkeypatch, tmp_path):
    script = load_script()
    whole = tmp_path / "whole"
    run_arm(script, monkeypatch, whole, "--marks", "200", "400", "--mu", "5",
            "--save-table", str(whole / "t.npz"), "--save-at", "200", "400")
    with np.load(whole / "t-200h.npz") as saved:
        assert int(saved["iteration"]) == 20 and float(saved["mu"]) == 5.0
    unrecorded = tmp_path / "old.npz"
    with np.load(whole / "t-200h.npz") as saved:
        np.savez(unrecorded, **{k: saved[k] for k in
                                ("cumulative_regret", "strategy_sum", "widths", "reference")})
    with pytest.raises(SystemExit, match="does not record"):
        run_arm(script, monkeypatch, tmp_path / "old", "--mu", "5", "--marks", "400",
                "--resume-from", str(unrecorded), "--resume-hands", "200")
    run_arm(script, monkeypatch, tmp_path / "trusted", "--mu", "5", "--marks", "400",
            "--resume-from", str(unrecorded), "--resume-hands", "200", "--trust-unrecorded")
    for wrong in (["--mu", "5", "--resume-hands", "400", "--marks", "600"],
                  ["--mu", "3", "--resume-hands", "200", "--marks", "400"],
                  ["--mu", "5", "--seed", "1", "--resume-hands", "200", "--marks", "400"]):
        with pytest.raises(SystemExit, match="saved"):
            run_arm(script, monkeypatch, tmp_path / "-".join(wrong), "--resume-from",
                    str(whole / "t-200h.npz"), *wrong)
