"""The race's launcher: the matrix, the per-tier configs, the train wiring, the grade file, the budget.

The script is loaded by path, as the other script tests do. Training runs
here are tiny table runs of the plain arm (a few walks, two iterations); the
grader and the leak are stand-ins, since the real ones are minutes a call.
The whole-game smoke at K = 10,000 sits behind MINIDRAWMAHA_FULL_DEEP.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.boost import Boost
from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.targeting import TargetSpec
from drawmaha_solver.deepcfr.train import PROGRESS, DeepConfig, saved_config
from drawmaha_solver.deepcfr.train import MARKS, mark_name
from drawmaha_solver.minidrawmaha.answer.analysis import DEEP_COLUMNS

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deepcfr" / "targeting_experiment.py"

@pytest.fixture(scope="module")
def experiment():
    spec = importlib.util.spec_from_file_location("targeting_experiment", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # Registered before it runs: the script's dataclass resolves its string
    # annotations through sys.modules, and a path-loaded module is not there.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

TINY = dict(walks=4, workers=0, capacity=100_000, grid=(1, 2))

def fake_grader():
    graded = []

    def grade(strategy):
        graded.append(strategy)
        return {"br0": 0.0, "br1": 0.0, "exploitability": float(len(graded)), "value_p0": 0.0}

    return graded, grade

def fake_leak(strategy):
    return {"exploitability": 0.5, "by_stage": {"round 1": 0.1, "draw": 0.1, "round 2": 0.3}, "lines": []}

# ---------------------------------------------------------------------------
# The arms, the tiers, the matrix
# ---------------------------------------------------------------------------

def test_the_arms_are_the_plans_five_plus_the_round_two_line_and_pcs(experiment):
    assert experiment.DEFAULT_ARMS == ("none", "random", "infoset", "line", "line_class")
    assert set(experiment.ARMS) == {*experiment.DEFAULT_ARMS, "line_r2", "pcs", *experiment.PCS_DOSE_ARMS}
    assert experiment.ARMS["none"] is None
    for arm in ("random", "infoset", "line", "line_class"):
        assert experiment.ARMS[arm] == TargetSpec(granularity=arm, alpha=0.0)
    assert experiment.ARMS["line_r2"] == TargetSpec(granularity="line", alpha=0.0, round_two_only=True)
    assert experiment.ARMS["pcs"] == TargetSpec(granularity="pcs", alpha=0.0, budget=experiment.PCS_BUDGET)
    assert experiment.RACE_GRID == (10, 20, 50, 100, 200) and experiment.TARGET == 200

def test_the_pcs_dose_arms_vary_only_the_spot_budget_and_round_two_only(experiment):
    # pcs itself is the dose curve's B = 490, round-two-off cell, so its grades are reused, not re-run.
    expected = {
        "pcs_b250": (250, False), "pcs_b100": (100, False),
        "pcs_r2": (experiment.PCS_BUDGET, True), "pcs_b250_r2": (250, True), "pcs_b100_r2": (100, True),
    }
    assert set(experiment.PCS_DOSE_ARMS) == set(expected)
    for arm, (budget, round_two_only) in expected.items():
        assert experiment.ARMS[arm] == TargetSpec(granularity="pcs", alpha=0.0, budget=budget, round_two_only=round_two_only)
    assert experiment.PCS_DOSE_ARMS[0] == "pcs_b250" and "pcs" not in experiment.PCS_DOSE_ARMS
    assert experiment.PCS_BUDGET == 490
    # The default race never runs them; they are launched by name, as pcs is.
    assert not set(experiment.PCS_DOSE_ARMS) & set(experiment.DEFAULT_ARMS)

@pytest.mark.parametrize("arm", ["pcs", "pcs_b100", "pcs_b250_r2"])
def test_every_pcs_arm_gets_the_capacity_floor_and_its_boosted_offers(experiment, arm):
    assert experiment.run_config("table", arm, 0, workers=1).capacity == experiment.PCS_CAPACITY
    budget = experiment.budget(experiment.matrix("table", (arm,), (0,), workers=1), target=200)
    assert budget["offers_per_seat"] == 200 * (experiment.OFFERS_PER_ITERATION + experiment.PCS_ROWS_PER_ITERATION)

def test_the_pcs_arms_memories_are_at_least_its_capacity_floor(experiment):
    assert experiment.run_config("table", "pcs", 0, workers=1).capacity == experiment.PCS_CAPACITY
    assert experiment.run_config("table", "pcs", 0, workers=1, capacity=2 * experiment.PCS_CAPACITY).capacity == 2 * experiment.PCS_CAPACITY
    assert experiment.run_config("table", "line", 0, workers=1).capacity == 50_000_000
    with_pcs = experiment.budget(experiment.matrix("table", ("pcs",), (0,), workers=1), target=200)
    without = experiment.budget(experiment.matrix("table", ("line",), (0,), workers=1), target=200)
    assert with_pcs["offers_per_seat"] == 200 * (experiment.OFFERS_PER_ITERATION + experiment.PCS_ROWS_PER_ITERATION)
    assert without["offers_per_seat"] == 200 * experiment.OFFERS_PER_ITERATION
    assert with_pcs["capacity"] == experiment.PCS_CAPACITY and with_pcs["offers_share_of_capacity"] < 1.0

def test_run_names_and_the_seed_major_order(experiment):
    runs = experiment.matrix("table", ("none", "line"), (0, 1), workers=2)
    assert [run.name for run in runs] == ["table-none-s0", "table-line-s0", "table-none-s1", "table-line-s1"]
    assert [run.seed for run in runs] == [0, 0, 1, 1]

def test_the_table_tier_is_a_table_run_and_the_net_tier_is_the_pot_arms_config(experiment):
    table = experiment.run_config("table", "line", 2, workers=5)
    assert table == DeepConfig(seed=2, walks=10_000, workers=5, capacity=50_000_000, grid=experiment.RACE_GRID, target=experiment.ARMS["line"])
    net = experiment.run_config("net", "none", 1, workers=16, device="mps")
    assert net == DeepConfig(
        seed=1, walks=10_000, workers=16, capacity=50_000_000, width=256, depth=4, steps=16_000, lr=5e-4,
        pot_power=0.5, device="mps", grid=experiment.RACE_GRID, target=None,
    )
    assert isinstance(experiment.learner_for(experiment.matrix("table", ("none",), (0,), workers=1)[0]), TableLearner)
    assert experiment.columns_for("table") == ("exact", "current") and experiment.columns_for("net") == DEEP_COLUMNS

@pytest.mark.parametrize("bad", [("table", "exact"), ("oracle", "line")])
def test_an_unknown_arm_or_tier_is_refused_by_name(experiment, bad):
    tier, arm = bad
    with pytest.raises(ValueError, match="arm|tier"):
        experiment.run_config(tier, arm, 0, workers=1)

# ---------------------------------------------------------------------------
# Training: what the loop is handed
# ---------------------------------------------------------------------------

def test_train_hands_the_loop_a_boost_only_for_an_aimed_arm(experiment, monkeypatch, tmp_path):
    calls = []

    def fake_run_deep(out, config, *, target, learner, observers, boost, keep_nets, log, deadline_s, commit):
        calls.append(dict(out=out, config=config, target=target, learner=learner, observers=observers, boost=boost, keep_nets=keep_nets))
        return "the run"

    monkeypatch.setattr(experiment, "run_deep", fake_run_deep)
    plain, aimed = experiment.matrix("table", ("none", "line"), (0,), **TINY)
    assert experiment.train(plain, tmp_path, target=2, log=lambda _: None) == "the run"
    assert experiment.train(aimed, tmp_path, target=2, log=lambda _: None) == "the run"
    first, second = calls
    assert first["out"] == tmp_path / "table-none-s0" and first["boost"] is None and first["keep_nets"] is False
    assert isinstance(first["learner"], TableLearner) and first["learner"].capacity == TINY["capacity"]
    assert second["out"] == tmp_path / "table-line-s0" and isinstance(second["boost"], Boost)
    refresher = second["boost"].refresher
    assert refresher.spec == experiment.ARMS["line"] and refresher.walks == TINY["walks"] and refresher.seed == 0
    assert refresher.average is second["observers"][0]  # the leak is measured on the run's own exact average
    assert second["keep_nets"] is False

def test_train_hands_the_deadline_and_the_commit_to_the_loop_and_defaults_to_neither(experiment, monkeypatch, tmp_path):
    """The Modal launcher stops a run before the 24-hour cap and commits its Volume at each save; a Mac run does neither."""
    calls = []
    monkeypatch.setattr(experiment, "run_deep", lambda out, config, **kw: calls.append(kw))
    run = experiment.matrix("table", ("none",), (0,), **TINY)[0]
    experiment.train(run, tmp_path, target=2, log=lambda _: None)
    commit = lambda: None  # noqa: E731
    experiment.train(run, tmp_path, target=2, log=lambda _: None, deadline_s=60.0, commit=commit)
    assert calls[0]["deadline_s"] is None
    assert calls[1]["deadline_s"] == 60.0 and calls[1]["commit"] is commit

def test_the_net_tier_keeps_every_net(experiment, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(experiment, "run_deep", lambda out, config, **kw: calls.append(kw))
    monkeypatch.setattr(experiment, "learner_for", lambda run: "a net learner")
    experiment.train(experiment.matrix("net", ("none",), (0,), **TINY)[0], tmp_path, target=2, log=lambda _: None)
    assert calls[0]["keep_nets"] is True and calls[0]["learner"] == "a net learner"

# ---------------------------------------------------------------------------
# Grading: the file beside the run
# ---------------------------------------------------------------------------

def a_plain_run(experiment, tmp_path, *, seed=0):
    run = experiment.matrix("table", ("none",), (seed,), **TINY)[0]
    experiment.train(run, tmp_path, target=2, log=lambda _: None)
    return run, tmp_path / run.name

def test_grade_writes_one_file_per_run_keyed_like_grades_json_with_the_run_the_boost_and_the_leak(experiment, tmp_path):
    run, run_dir = a_plain_run(experiment, tmp_path)
    graded, grade = fake_grader()
    path = tmp_path / "grades" / f"{run.name}.json"
    written = experiment.grade(run, run_dir, path, grade=grade, leak=fake_leak, leak_at=2)
    held = json.loads(path.read_text())
    assert written == held
    assert list(held) == ["deep/00001/current", "deep/00001/exact", "deep/00002/current", "deep/00002/exact"]
    for key, entry in held.items():
        assert entry["run"] == {"tier": "table", "arm": "none", "seed": 0, "name": "table-none-s0"}
        assert entry["boost"]["rows"]["boosted"] == [0, 0] and entry["boost"]["rows"]["skipped"] == [0, 0]
        assert entry["boost"]["seconds"]["refreshes"] == 0 and entry["boost"]["seconds"]["refresh"] == 0.0
        assert entry["boost"]["seconds"]["iteration"] == pytest.approx(entry["wall_clock_s"])
        assert entry["hands_per_seat"] == 4 * int(key.split("/")[1])
    assert "leak" in held["deep/00002/exact"] and held["deep/00002/exact"]["leak"] == fake_leak(None)
    assert all("leak" not in held[k] for k in held if k != "deep/00002/exact")
    assert [s.info.column for s in graded] == ["exact", "current", "exact", "current"]

def test_grade_skips_marks_already_in_the_file_and_grades_the_new_one(experiment, tmp_path):
    run, run_dir = a_plain_run(experiment, tmp_path)
    graded, grade = fake_grader()
    path = tmp_path / "g.json"
    experiment.grade(run, run_dir, path, grade=grade, leak=fake_leak, marks=[1], leak_at=2)
    assert len(graded) == 2
    experiment.grade(run, run_dir, path, grade=grade, leak=fake_leak, leak_at=2)
    assert len(graded) == 4  # mark 2 only; mark 1 was in the file
    held = json.loads(path.read_text())
    assert held["deep/00001/exact"]["exploitability"] == 1.0 and held["deep/00002/exact"]["exploitability"] == 3.0
    experiment.grade(run, run_dir, path, grade=grade, leak=fake_leak, leak_at=2)
    assert len(graded) == 4  # nothing new

def test_grade_refuses_a_mark_the_run_has_not_kept(experiment, tmp_path):
    run, run_dir = a_plain_run(experiment, tmp_path)
    with pytest.raises(ValueError, match="kept no mark"):
        experiment.grade(run, run_dir, tmp_path / "g.json", grade=lambda s: pytest.fail("graded"), marks=[7])

def test_grade_refuses_a_run_directory_whose_saved_aim_or_seed_disagrees(experiment, tmp_path):
    run, run_dir = a_plain_run(experiment, tmp_path)
    assert saved_config(run_dir / MARKS / mark_name(2)).target is None
    other_arm = replace(run, arm="line")
    with pytest.raises(ValueError, match="arm"):
        experiment.grade(other_arm, run_dir, tmp_path / "g.json", grade=lambda s: pytest.fail("graded"))
    other_seed = replace(run, seed=3)
    with pytest.raises(ValueError, match="seed"):
        experiment.grade(other_seed, run_dir, tmp_path / "g.json", grade=lambda s: pytest.fail("graded"))

def test_boost_summary_sums_the_last_line_per_iteration_through_t(experiment, tmp_path):
    progress = tmp_path / PROGRESS
    line = lambda t, boost, refresh, boosted, skipped, turned, adv, it: json.dumps({  # noqa: E731
        "t": t,
        "seconds": {"boost": boost, "refresh": refresh, "iteration": it},
        "rows": {"advantage": adv, "boosted": boosted, "skipped": skipped, "turned_down": turned},
    })
    progress.write_text("\n".join([
        line(1, [2.0, 1.0], 100.0, [500, 499], [0, 1], [30, 20], [1000, 900], 60.0),
        line(2, [2.5, 1.0], 0.0, [500, 500], [0, 0], [40, 25], [2000, 1800], 50.0),
        json.dumps({"t": 2, "stopped": "signal"}),
        line(2, [2.0, 1.5], 0.0, [500, 500], [0, 0], [35, 25], [2000, 1800], 55.0),  # re-run after a resume replaces the first
        line(3, [2.0, 1.0], 100.0, [500, 500], [0, 0], [30, 20], [3000, 2700], 70.0),
    ]) + "\n")
    through_two = experiment.boost_summary(progress, 2)
    assert through_two == {
        "rows": {"boosted": [1000, 999], "skipped": [0, 1], "turned_down": [65, 45], "advantage": [2000, 1800]},
        "seconds": {"boost": [4.0, 2.5], "refresh": 100.0, "refreshes": 1, "iteration": 115.0},
    }
    assert experiment.boost_summary(progress, 3)["seconds"]["refreshes"] == 2
    with pytest.raises(ValueError, match="no iteration 4"):
        experiment.boost_summary(progress, 4)

# ---------------------------------------------------------------------------
# The budget and the dry run
# ---------------------------------------------------------------------------

def test_the_budget_counts_refreshes_and_offers_against_capacity(experiment):
    runs = experiment.matrix("table", ("none", "line", "random"), (0,), workers=1)
    budget = experiment.budget(runs, target=200)
    spi, first, every = experiment.SECONDS_PER_ITERATION["table"], experiment.FIRST_REFRESH_S, experiment.REFRESH_S
    assert budget["runs"]["table-none-s0"]["hours"] == pytest.approx(200 * spi["plain"] / 3600)
    refreshes = len(range(1, 201, 25))  # t = 1, 26, …, 176
    assert refreshes == 8
    assert budget["runs"]["table-line-s0"]["refreshes"] == refreshes
    assert budget["runs"]["table-line-s0"]["hours"] == pytest.approx((200 * spi["boosted"] + first + (refreshes - 1) * every["other"]) / 3600)
    assert budget["runs"]["table-random-s0"]["hours"] == pytest.approx((200 * spi["boosted"] + refreshes * every["random"]) / 3600)
    assert budget["hours"] == pytest.approx(sum(r["hours"] for r in budget["runs"].values()))
    grading = 5 * 2 * experiment.GRADE_S + experiment.LEAK_S  # five marks, two columns at the table tier, the leak once
    assert budget["runs"]["table-line-s0"]["grading_hours"] == pytest.approx(grading / 3600)
    assert budget["grading_hours"] == pytest.approx(3 * grading / 3600)
    assert budget["offers_per_seat"] == 200 * experiment.OFFERS_PER_ITERATION
    assert budget["capacity"] == 50_000_000 and budget["offers_share_of_capacity"] == pytest.approx(200 * experiment.OFFERS_PER_ITERATION / 50e6)

def test_dry_run_prints_the_matrix_and_starts_nothing(experiment, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(experiment, "run_deep", lambda *a, **k: pytest.fail("a dry run trained"))
    experiment.main(["--tier", "table", "--arms", "none,line", "--seeds", "0,1", "--dry-run", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "table-line-s1" in out and "hours training" in out and "grading" in out and "capacity" in out
    assert not any(tmp_path.iterdir())

def test_main_trains_then_grades_each_run_in_order(experiment, monkeypatch, tmp_path):
    order = []
    monkeypatch.setattr(experiment, "train", lambda run, out, *, target, log: order.append(("train", run.name, target)))
    monkeypatch.setattr(experiment, "grade", lambda run, run_dir, path, **kw: order.append(("grade", run.name, path.name)))
    experiment.main(["--tier", "table", "--arms", "none,line", "--seeds", "0", "--out", str(tmp_path), "--grades", str(tmp_path / "g"), "--target", "3"])
    assert order == [
        ("train", "table-none-s0", 3), ("grade", "table-none-s0", "table-none-s0.json"),
        ("train", "table-line-s0", 3), ("grade", "table-line-s0", "table-line-s0.json"),
    ]
    order.clear()
    experiment.main(["--tier", "table", "--arms", "line", "--seeds", "0", "--out", str(tmp_path), "--grades", str(tmp_path / "g"), "--grade-only"])
    assert order == [("grade", "table-line-s0", "table-line-s0.json")]

def test_cli_refuses_the_net_tier_without_torch_before_any_run(experiment, monkeypatch):
    monkeypatch.setattr(experiment, "torch_available", lambda: False)
    with pytest.raises(SystemExit):
        experiment.parse(["--tier", "net", "--dry-run"])

def test_cli_refuses_an_unknown_arm_by_name(experiment):
    with pytest.raises(SystemExit):
        experiment.parse(["--tier", "table", "--arms", "none,exact"])

# ---------------------------------------------------------------------------
# The whole game at the race's K
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not os.environ.get("MINIDRAWMAHA_FULL_DEEP"),
    reason="two boosted table iterations at K = 10,000 with the real refresher, two real grades and the leak by line (~15 min); set MINIDRAWMAHA_FULL_DEEP=1",
)
def test_two_iterations_of_the_line_arm_on_the_whole_game_grade_into_the_file(experiment, tmp_path):
    experiment.main([
        "--tier", "table", "--arms", "line", "--seeds", "0", "--target", "2", "--grid", "1,2",
        "--walks", "10000", "--workers", "8", "--capacity", "5000000",
        "--out", str(tmp_path / "runs"), "--grades", str(tmp_path / "grades"),
    ])
    held = json.loads((tmp_path / "grades" / "table-line-s0.json").read_text())
    exact = held["deep/00002/exact"]
    assert 0.0 < exact["exploitability"] < 4.9 and exact["hands_per_seat"] == 20_000
    assert sum(exact["boost"]["rows"]["boosted"]) >= 2 * 2 * 500 - 10 and sum(exact["boost"]["rows"]["skipped"]) <= 10
    assert exact["boost"]["seconds"]["refreshes"] == 1 and exact["boost"]["seconds"]["refresh"] > 0
    assert set(exact["leak"]["by_stage"]) == {"round 1", "draw", "round 2"} and len(exact["leak"]["lines"]) == 141
    print(
        f"\nwhole-game smoke, line arm, K = 10,000: refresh {exact['boost']['seconds']['refresh']:.0f} s; "
        f"boost {exact['boost']['seconds']['boost']} s over two iterations; clock {exact['wall_clock_s']:.0f} s; "
        f"turned down {exact['boost']['rows']['turned_down']}; offers {exact['boost']['rows']['advantage']}; "
        f"exact {exact['exploitability']:.4f}, current {held['deep/00002/current']['exploitability']:.4f}"
    )
