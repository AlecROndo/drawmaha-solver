"""The VR verdict and figures, read from the grade files, the ceiling records and the label study alone.

Synthetic inputs in the real files' shapes: two grade directories (the race's
marks and the early marks) merged per seed, the pre-registered rule applied
at every mark both arms have three seeds at, and every figure written.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "minidrawmaha" / "vr_analysis.py"

@pytest.fixture(scope="module")
def vr():
    spec = importlib.util.spec_from_file_location("vr_analysis", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def entry(arm: str, seed: int, t: int, column: str, exploitability: float, clock: float) -> dict:
    return {
        "exploitability": exploitability, "br0": 0.0, "br1": 0.0, "value_p0": 0.0,
        "hands_per_seat": 10_000 * t, "wall_clock_s": clock, "grade_s": 1.0, "config": {"walks": 10_000},
        "run": {"tier": "table", "arm": arm, "seed": seed, "name": f"table-{arm}-s{seed}"},
    }

def write_grades(directory: Path, arm: str, seed: int, marks: dict[int, float], *, seconds_per_iteration: float) -> None:
    held = {}
    for t, e in marks.items():
        for column, scale in (("exact", 1.0), ("current", 0.7)):
            held[f"deep/{t:05d}/{column}"] = entry(arm, seed, t, column, e * scale, seconds_per_iteration * t)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"table-{arm}-s{seed}.json").write_text(json.dumps(held))

@pytest.fixture
def grade_dirs(tmp_path):
    race, early, mine = tmp_path / "race", tmp_path / "early", tmp_path / "vr"
    for seed, bump in ((0, 0.00), (1, 0.01), (2, -0.01)):
        write_grades(race, "none", seed, {10: 3.0 + bump, 20: 2.6 + bump, 50: 1.8 + bump, 100: 1.1 + bump}, seconds_per_iteration=8.0)
        write_grades(early, "none", seed, {1: 6.0 + bump, 2: 5.0 + bump, 5: 4.0 + bump, 10: 3.0 + bump}, seconds_per_iteration=9.0)
        # The baselined arm: 20% better early, 5% better at the end, 10% slower an iteration.
        write_grades(mine, "vr_row", seed, {1: 4.8 + bump, 2: 4.0 + bump, 5: 3.4 + bump, 10: 2.7 + bump, 20: 2.4 + bump, 50: 1.7 + bump, 100: 1.045 + bump}, seconds_per_iteration=9.9)
    return race, early, mine

def test_runs_are_merged_across_directories_per_seed_and_mark(vr, grade_dirs):
    runs = vr.read_runs(*grade_dirs)
    assert set(runs) == {"none", "vr_row"}
    assert sorted(runs["none"][0]) == [1, 2, 5, 10, 20, 50, 100]
    # The early directory's t = 10 is the same run re-walked; the race's entry stands.
    assert runs["none"][0][10]["exact"]["wall_clock_s"] == 80.0

def test_the_rule_is_applied_at_every_mark_both_arms_have_three_seeds_at(vr, grade_dirs):
    runs = vr.read_runs(*grade_dirs)
    result = vr.compare(runs, arm="vr_row", against="none")
    assert sorted(result["by_mark"]) == [1, 2, 5, 10, 20, 50, 100]
    assert result["by_mark"][1]["wins"] is True and result["by_mark"][1]["mean_gain"] == pytest.approx(0.2, abs=1e-3)
    assert result["by_mark"][100]["wins"] is False and result["by_mark"][100]["lower_in_every_pair"] is True
    assert result["primary"]["t"] == 100 and result["primary"]["wins"] is False
    # Equal clock: the arm's seconds an iteration against the plain one's, from the early marks they share.
    assert result["seconds_per_iteration"]["vr_row"] == pytest.approx(9.9)
    assert result["seconds_per_iteration"]["none"] == pytest.approx(9.0)
    assert result["equal_clock"]["status"] == "complete"

def test_every_figure_is_written(vr, grade_dirs, tmp_path):
    runs = vr.read_runs(*grade_dirs)
    out = tmp_path / "figs"
    vr.fig_curves(runs, out / "curves.png", x="hands")
    vr.fig_gain(vr.compare(runs, arm="vr_row", against="none"), out / "gain.png")
    ceiling = {
        "lcfr": {"sigma": {"kind": "lcfr"}, "by_stage": {
            "round 1": {"n": 4, "mean_total": 2.0, "mean_hand": 0.2, "mean_removable": 1.8, "share_removable": 0.9, "median_share_removable": 0.9, "source_shares": {"board_card": 0.4}},
            "draw": {"n": 4, "mean_total": 30.0, "mean_hand": 0.5, "mean_removable": 29.5, "share_removable": 0.98, "median_share_removable": 0.98, "source_shares": {"board_card": 0.5}},
            "round 2": {"n": 4, "mean_total": 4.7, "mean_hand": 4.4, "mean_removable": 0.3, "share_removable": 0.06, "median_share_removable": 0.05, "source_shares": {"board_card": 0.0}},
        }, "share_removable_leak_weighted": 0.41},
    }
    vr.fig_ceiling(ceiling, out / "ceiling.png")
    schemes = {"t10": {"by_stage": {
        "round 1": {"n": 10, "mean_plain": 60.0, "residual_share": {"row": 0.9, "class": 0.5, "both": 0.45}},
        "draw": {"n": 10, "mean_plain": 200.0, "residual_share": {"row": 0.95, "class": 0.6, "both": 0.5}},
        "round 2": {"n": 0},
    }, "residual_share_leak_weighted": {"row": 0.9, "class": 0.5, "both": 0.45}}}
    vr.fig_schemes(schemes, out / "schemes.png")
    for name in ("curves", "gain", "ceiling", "schemes"):
        assert (out / f"{name}.png").exists()

def test_a_measured_clock_scale_overrides_the_one_read_from_the_marks(vr, grade_dirs):
    runs = vr.read_runs(*grade_dirs)
    result = vr.compare(runs, arm="vr_row", against="none", clock_scale=0.5)
    # The arm reads at half the plain arm's last mark: t = 50 of its own curve.
    assert result["equal_clock"]["scale"] == 0.5 and result["equal_clock"]["t_equal"] == pytest.approx(50.0)
    assert result["equal_clock"]["status"] == "complete"
    for seed, reading in result["equal_clock"]["readings"].items():
        assert reading == pytest.approx(runs["vr_row"][seed][50]["exact"]["exploitability"])

def test_the_primary_mark_can_be_pinned_to_the_pre_registered_one(vr, grade_dirs):
    runs = vr.read_runs(*grade_dirs)
    result = vr.compare(runs, arm="vr_row", against="none", primary_t=50, clock_scale=0.5)
    assert result["primary"]["t"] == 50 and result["primary"]["mean_gain"] == pytest.approx((1.8 - 1.7) / 1.8, abs=1e-3)
    assert result["equal_clock"]["t_equal"] == pytest.approx(25.0)
    # A mark no run has falls back to the last common one.
    assert vr.compare(runs, arm="vr_row", against="none", primary_t=7)["primary"]["t"] == 100

