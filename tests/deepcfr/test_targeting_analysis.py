"""`scripts/deepcfr/targeting_analysis.py`: the win rule, the equal-clock reading, the reader and the figures.

The script is loaded by path, as the other script tests do. The grade files
are synthetic, written here in the launcher's layout (`<tier>-<arm>-s<seed>.json`,
keyed `deep/<t>/<column>`, the `run`, `boost` and `leak` records beside each
grade), so the suite runs no trainer and no grader: the rule is pinned on
the pre-registration's hand-worked case and on cases built to miss it one
condition at a time.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib
import numpy as np
import pytest

matplotlib.use("Agg")

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deepcfr" / "targeting_analysis.py"

# The pre-registration's check case: lower in every pair, gains 13.95%, 12.09%
# and 9.64% (one pair alone under the 10% bar), 11.9% on average.
WORKED_NONE = {0: 0.086, 1: 0.091, 2: 0.083}
WORKED_ARM = {0: 0.074, 1: 0.080, 2: 0.075}

GRID = (10, 20, 50, 100, 200)
B = 500
R = 25

@pytest.fixture(scope="module")
def analysis():
    spec = importlib.util.spec_from_file_location("targeting_analysis", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def leak_lines(scale: float, points: int = 24) -> dict:
    """A `line_profile`-shaped leak: `points` lines whose exploitability falls with the point index, scaled."""
    lines = [
        {"point": p, "seat": p % 2, "stage": ("round 1", "draw", "round 2")[p % 3],
         "line": f"line {p}", "infosets": 100, "reached": 50,
         "exploitability": scale * (1.0 / (1 + p)), "frequency": 0.01, "classes": 3}
        for p in range(points)
    ]
    return {
        "exploitability": sum(line["exploitability"] for line in lines),
        "gain": [0.0, 0.0], "infosets": 100 * points, "reached": 50 * points,
        "groups": {"line": points, "line_class": 3 * points},
        "lines": lines,
        "by_stage": {"round 1": 0.0, "draw": 0.0, "round 2": 0.0},
    }

def write_run(
    directory: Path, tier: str, arm: str, seed: int, curve: dict[int, float], *,
    seconds_per_t: float = 22.0, boost_s_per_t: tuple[float, float] = (0.0, 0.0),
    refresh_s: float = 0.0, skipped_per_t: int = 0, turned_down_per_t: int = 0, boosted_per_t: int = B,
    target: dict | None = None,
    leak_scale: float | None = None, run: dict | None = None, columns: tuple[str, ...] = ("exact", "current"),
) -> Path:
    """One grade file in the launcher's layout: `curve` is t → exact exploitability; the current iterate reads 10% above.

    The boost record is cumulative through t, as the launcher writes it; the
    leak sits on the exact column of the last mark only. `run` overrides the
    record the file name implies (to build the mismatch the reader refuses).
    `boosted_per_t` is the boosted rows a seat an iteration (B for a row
    budget; a pcs arm's spots yield many more) and `target` overrides the
    saved TargetSpec, which otherwise names the arm as its granularity.
    """
    boosted = arm != "none"
    last = max(curve)
    file: dict[str, dict] = {}
    for t, value in sorted(curve.items()):
        refreshes = (1 + (t - 1) // R) if boosted else 0
        boost = {
            "rows": {
                "boosted": [boosted_per_t * t, boosted_per_t * t] if boosted else [0, 0],
                "skipped": [skipped_per_t * t, skipped_per_t * t],
                "turned_down": [turned_down_per_t * t, turned_down_per_t * t],
                "advantage": [1000 * t, 1000 * t],
            },
            "seconds": {
                "boost": [boost_s_per_t[0] * t, boost_s_per_t[1] * t],
                "refresh": refresh_s * refreshes,
                "refreshes": refreshes,
                "iteration": seconds_per_t * t,
            },
        }
        config = {
            "walks": 10_000,
            "target": (target or {"granularity": "line" if arm == "line_r2" else arm, "alpha": 0.0,
                                  "budget": B, "refresh": R}) if boosted else None,
        }
        for column in columns:
            e = value if column == "exact" else value * 1.1
            entry = {
                "br0": e, "br1": e, "exploitability": e, "value_p0": 0.0,
                "hands_per_seat": 10_000 * t, "wall_clock_s": seconds_per_t * t,
                "config": config, "grade_s": 120.0,
                "run": run or {"tier": tier, "arm": arm, "seed": seed, "name": f"{tier}-{arm}-s{seed}"},
                "boost": boost,
            }
            if column == "exact" and t == last and leak_scale is not None:
                entry["leak"] = leak_lines(leak_scale)
            file[f"deep/{t:05d}/{column}"] = entry
    path = directory / f"{tier}-{arm}-s{seed}.json"
    path.write_text(json.dumps(file, indent=1))
    return path

def power_curve(final: float, *, grid=GRID, target: int = 200) -> dict[int, float]:
    """A curve that ends at `final` at the target and falls as (t / target)^-0.5 before it, a power law in the hands seen."""
    return {t: final * (t / target) ** -0.5 for t in grid}

def write_race(directory: Path, finals: dict[str, dict[int, float]], *, tier: str = "table", **per_arm) -> None:
    """A whole tier: `finals` is arm → seed → the exact average at t = 200; boosted arms get the 3.2× clock and a leak."""
    for arm, seeds in finals.items():
        for seed, final in seeds.items():
            boosted = arm != "none"
            settings = {
                "seconds_per_t": 71.0 if boosted else 22.0,
                "boost_s_per_t": (22.7, 12.3) if boosted else (0.0, 0.0),
                "refresh_s": 300.0 if boosted else 0.0,
                "leak_scale": final,
                **per_arm.get(arm, {}),
            }
            write_run(directory, tier, arm, seed, power_curve(final), **settings)

# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------

def test_the_plans_worked_case_is_a_win(analysis):
    result = analysis.pairwise(WORKED_ARM, WORKED_NONE)
    assert result["status"] == "complete"
    assert result["seeds"] == [0, 1, 2]
    assert result["lower_in_every_pair"] and result["lower_pairs"] == 3
    # (0.086 − 0.074) / 0.086 = 0.1395, (0.091 − 0.080) / 0.091 = 0.1209, (0.083 − 0.075) / 0.083 = 0.0964
    assert result["gains"][2] == pytest.approx(0.0964, abs=5e-4)
    assert result["mean_gain"] == pytest.approx(0.1189, abs=5e-4)
    assert result["wins"] is True

def test_lower_in_two_pairs_of_three_is_not_a_win(analysis):
    # Seeds 0 and 1 gain 30.2% and 23.1%; seed 2 reads above the baseline's 0.083, so the mean (17.4%)
    # clears the bar and only "every pair" stops the win.
    arm = {0: 0.060, 1: 0.070, 2: 0.084}
    result = analysis.pairwise(arm, WORKED_NONE)
    assert result["lower_pairs"] == 2 and not result["lower_in_every_pair"]
    assert result["mean_gain"] > analysis.WIN_MARGIN   # the mean alone would have passed
    assert result["wins"] is False

def test_a_mean_gain_under_ten_percent_is_not_a_win_even_when_lower_everywhere(analysis):
    arm = {seed: value * 0.92 for seed, value in WORKED_NONE.items()}   # 8% lower in every pair
    result = analysis.pairwise(arm, WORKED_NONE)
    assert result["lower_in_every_pair"]
    assert result["mean_gain"] == pytest.approx(0.08)
    assert result["wins"] is False

def test_a_reference_of_zero_exploitability_is_refused_rather_than_divided_by(analysis):
    with pytest.raises(ValueError, match="positive"):
        analysis.pairwise(WORKED_ARM, {0: 0.086, 1: 0.0, 2: 0.083})

def test_a_missing_seed_reads_incomplete_and_never_as_a_win(analysis):
    short = {0: 0.074, 1: 0.080}                          # seed 2 not graded on the arm's side
    result = analysis.pairwise(short, WORKED_NONE)
    assert result == {"status": "incomplete", "missing": [2], "seeds": [0, 1], "wins": False,
                      "reason": result["reason"]}
    assert "2" in result["reason"]
    # Two seeds on both sides pair, but three are the fewest the rule accepts.
    both_short = analysis.pairwise(short, {0: 0.086, 1: 0.091})
    assert both_short["status"] == "incomplete" and both_short["missing"] == [] and both_short["wins"] is False
    # A seed graded on the baseline's side only is missing too.
    extra = analysis.pairwise({**WORKED_ARM, 3: 0.070}, WORKED_NONE)
    assert extra["status"] == "incomplete" and extra["missing"] == [3]

# ---------------------------------------------------------------------------
# The seed-swap placebo
# ---------------------------------------------------------------------------

def test_the_seed_swap_rotates_the_reference_by_one_seed_and_reports_the_pairs(analysis):
    result = analysis.seed_swap(WORKED_ARM, WORKED_NONE)
    assert result["status"] == "complete"
    assert result["pairing"] == [(0, 1), (1, 2), (2, 0)]
    # Arm seed 0 reads against none's seed 1, 1 against 2, 2 against 0: the arm's own values stay put.
    assert result["a"] == WORKED_ARM
    assert result["b"] == {0: 0.091, 1: 0.083, 2: 0.086}
    # (0.091 − 0.074) / 0.091 = 0.1868, (0.083 − 0.080) / 0.083 = 0.0361, (0.086 − 0.075) / 0.086 = 0.1279
    assert result["gains"][0] == pytest.approx(0.1868, abs=5e-4)
    assert result["gains"][1] == pytest.approx(0.0361, abs=5e-4)
    assert result["gains"][2] == pytest.approx(0.1279, abs=5e-4)
    assert result["mean_gain"] == pytest.approx(np.mean([0.1868, 0.0361, 0.1279]), abs=5e-4)
    # The paired comparison on the same numbers is the worked case; the swap is a different reading of it.
    assert result["mean_gain"] != pytest.approx(analysis.pairwise(WORKED_ARM, WORKED_NONE)["mean_gain"])

def test_the_seed_swap_with_fewer_than_two_common_seeds_is_incomplete(analysis):
    one = analysis.seed_swap({0: 0.074}, {0: 0.086})
    assert one["status"] == "incomplete" and one["wins"] is False and one["pairing"] == []
    none_common = analysis.seed_swap({0: 0.074}, {1: 0.086})
    assert none_common["status"] == "incomplete" and none_common["pairing"] == []
    # A seed graded on one side only is missing from the placebo as it is from the paired reading.
    extra = analysis.seed_swap({**WORKED_ARM, 3: 0.070}, WORKED_NONE)
    assert extra["status"] == "incomplete" and extra["missing"] == [3]
    assert extra["pairing"] == [(0, 1), (1, 2), (2, 0)]

# ---------------------------------------------------------------------------
# The equal-clock reading
# ---------------------------------------------------------------------------

def test_the_equal_clock_reading_interpolates_log_linearly_between_marks(analysis):
    curve = {50: (1000.0, 0.4), 100: (2000.0, 0.1)}
    # Half way in clock: log e = (log 0.4 + log 0.1) / 2, so e = √(0.4 · 0.1) = 0.2; linear would read 0.25.
    assert analysis.at_clock(curve, 1500.0) == pytest.approx(0.2)
    assert analysis.at_clock(curve, 1000.0) == pytest.approx(0.4)      # at a mark, the mark's value
    assert analysis.at_clock(curve, 2000.0) == pytest.approx(0.1)
    assert analysis.at_clock(curve, 999.0) is None                     # before the first mark: nothing to read
    assert analysis.at_clock(curve, 5000.0) == pytest.approx(0.1)      # past the last: the last value, flagged by the caller
    assert analysis.at_clock({}, 1.0) is None
    with pytest.raises(ValueError, match="clock"):
        analysis.at_clock({50: (2000.0, 0.4), 100: (1000.0, 0.1)}, 1500.0)
    with pytest.raises(ValueError, match="positive"):                  # a zero has no log to interpolate
        analysis.at_clock({50: (1000.0, 0.4), 100: (2000.0, 0.0)}, 1500.0)

def test_the_log_linear_reading_sits_above_the_power_law_it_stands_in_for(analysis):
    # e = 0.1 · (t / 200)^-0.5 at 22 s an iteration. Between the marks at 100 and 200 the chord in log e
    # against the clock lies above the power law (log t is concave): the reading errs high, by 3% here,
    # and so never flatters the arm it is taken on.
    curve = {100: (2200.0, 0.1 * 2 ** 0.5), 200: (4400.0, 0.1)}
    exact = 0.1 * (150 / 200) ** -0.5
    reading = analysis.at_clock(curve, 3300.0)
    assert exact < reading < exact * 1.035

def test_the_verdict_reads_each_seed_at_its_own_baseline_clock(analysis, tmp_path):
    # none's clock to t = 200 is 4,400 s; the boosted arm, at 71 s an iteration, is between its marks 50
    # (3,550 s) and 100 (7,100 s) then, so the reading lies between those two marks' values.
    write_race(tmp_path, {"none": {0: 0.086, 1: 0.091, 2: 0.083}, "line": {0: 0.074, 1: 0.080, 2: 0.075}})
    grades = analysis.read_grades(tmp_path)
    clock = analysis.verdict(grades, tier="table")["arms"]["line"]["equal_clock"]
    assert clock["status"] == "complete" and clock["past_last_mark"] == [] and clock["before_first_mark"] == []
    for seed in (0, 1, 2):
        assert clock["clock_s"][seed] == pytest.approx(4400.0)
        curve = {t: (71.0 * t, 0.074 * (t / 200) ** -0.5) for t in GRID} if seed == 0 else None
        if curve:
            assert clock["readings"][seed] == pytest.approx(analysis.at_clock(curve, 4400.0))
        at_50, at_100 = grades["table"]["line"][seed][50]["exact"]["exploitability"], grades["table"]["line"][seed][100]["exact"]["exploitability"]
        assert at_100 < clock["readings"][seed] < at_50
    # Read at a third of its iterations, the arm is far above the baseline: the equal-clock rule says no win.
    assert clock["wins"] is False and clock["mean_gain"] < 0

def test_a_baseline_clock_past_the_arms_last_mark_is_read_as_the_last_value_and_flagged(analysis, tmp_path):
    write_race(tmp_path, {"none": {0: 0.086, 1: 0.091, 2: 0.083}, "line": {0: 0.074, 1: 0.080, 2: 0.075}},
               none={"seconds_per_t": 1000.0})
    result = analysis.verdict(analysis.read_grades(tmp_path), tier="table")
    clock = result["arms"]["line"]["equal_clock"]
    assert clock["past_last_mark"] == [0, 1, 2]
    assert clock["readings"] == pytest.approx(result["arms"]["line"]["exploitability"])
    assert "past the last mark" in result["arms"]["line"]["summary"]

# ---------------------------------------------------------------------------
# The verdict
# ---------------------------------------------------------------------------

def test_the_verdict_names_the_qualifiers_in_gain_order_at_most_two(analysis, tmp_path):
    none = {0: 0.086, 1: 0.091, 2: 0.083}
    write_race(tmp_path, {
        "none": none,
        "random": {s: v * 0.95 for s, v in none.items()},       # 5%: the control does not win
        "line": {s: v * 0.80 for s, v in none.items()},         # 20%
        "infoset": {s: v * 0.70 for s, v in none.items()},      # 30%
        "line_class": {s: v * 0.85 for s, v in none.items()},   # 15%: wins, but third
    })
    result = analysis.verdict(analysis.read_grades(tmp_path), tier="table")
    assert all(result["arms"][arm]["vs_none"]["wins"] for arm in ("line", "infoset", "line_class"))
    assert result["qualifiers"] == ["none", "random", "infoset", "line"]
    assert result["arms"]["infoset"]["vs_none"]["mean_gain"] == pytest.approx(0.30)
    assert result["arms"]["infoset"]["vs_random"]["mean_gain"] == pytest.approx(1 - 0.70 / 0.95)
    assert list(result["arms"]) == ["infoset", "line", "line_class"]   # the pre-registration's order

def test_an_arm_that_beats_none_but_not_random_is_reported_as_help_wherever_rows_land(analysis, tmp_path):
    none = {0: 0.086, 1: 0.091, 2: 0.083}
    write_race(tmp_path, {
        "none": none,
        "random": {s: v * 0.80 for s, v in none.items()},
        "line": {s: v * 0.78 for s, v in none.items()},
    })
    report = analysis.verdict(analysis.read_grades(tmp_path), tier="table")["arms"]["line"]
    assert report["vs_none"]["wins"] and not report["vs_random"]["wins"]
    assert "wherever they land" in report["summary"]
    assert "a win" in report["summary"]

def test_a_seed_missing_from_one_arm_makes_that_pair_incomplete_and_the_arm_no_qualifier(analysis, tmp_path):
    write_race(tmp_path, {
        "none": {0: 0.086, 1: 0.091, 2: 0.083},
        "random": {0: 0.085, 1: 0.090, 2: 0.082},
        "line": {0: 0.060, 1: 0.060},                 # seed 2 not finished; the two present would win by 30%
    })
    result = analysis.verdict(analysis.read_grades(tmp_path), tier="table")
    line = result["arms"]["line"]
    assert line["vs_none"] == {"status": "incomplete", "missing": [2], "seeds": [0, 1], "wins": False,
                               "reason": line["vs_none"]["reason"]}
    assert line["equal_clock"]["status"] == "incomplete"
    assert result["qualifiers"] == ["none", "random"]
    assert "incomplete" in line["summary"]

def test_the_cost_and_the_diagnostics_are_read_from_the_boost_record(analysis, tmp_path):
    write_race(tmp_path, {"none": {0: 0.086, 1: 0.091, 2: 0.083}, "line": {0: 0.074, 1: 0.080, 2: 0.075}},
               line={"skipped_per_t": 2, "turned_down_per_t": 1_500})
    report = analysis.verdict(analysis.read_grades(tmp_path), tier="table")["arms"]["line"]
    # Through t = 200: boost 35 s × 200 = 7,000 s, 8 refreshes × 300 s = 2,400 s, clock 71 × 200 = 14,200 s.
    assert report["cost"]["refreshes"] == 8
    assert report["cost"]["boost_s"] == pytest.approx(7000.0)
    assert report["cost"]["refresh_s"] == pytest.approx(2400.0)
    assert report["cost"]["share"] == pytest.approx(9400.0 / 14200.0)
    # 2 skipped a seat an iteration: 800 of 2 · 500 · 200 = 200,000 rows, 0.4%, under the 1% abort line.
    assert report["skipped_share"]["mean"] == pytest.approx(0.004)
    assert report["turned_down"]["mean"] == [300_000, 300_000]
    assert report["turned_down"]["per_seed"][1] == [300_000, 300_000]

def test_a_pcs_arms_skipped_share_is_over_the_rows_of_its_drawn_spots_not_two_b_t(analysis, tmp_path):
    # A pcs budget counts public spots a seat an iteration, and every hero row at a drawn spot is
    # boosted, so B = 8 spots yield 3,000 boosted rows a seat an iteration here, 30 of them skipped.
    pcs_target = {"granularity": "pcs", "alpha": 0.0, "budget": 8, "refresh": R}
    write_race(tmp_path, {"none": {0: 0.086, 1: 0.091, 2: 0.083},
                          "pcs": {0: 0.074, 1: 0.080, 2: 0.075},
                          "line": {0: 0.074, 1: 0.080, 2: 0.075}},
               pcs={"target": pcs_target, "boosted_per_t": 3000, "skipped_per_t": 30},
               line={"skipped_per_t": 2})
    arms = analysis.verdict(analysis.read_grades(tmp_path), tier="table")["arms"]
    # pcs: 2 · 30 · 200 skipped over 2 · (3,000 + 30) · 200 drawn rows = 30 / 3,030, not 6,000 / (2 · 8 · 200) = 1.875.
    assert arms["pcs"]["skipped_share"]["mean"] == pytest.approx(30 / 3030)
    assert arms["pcs"]["skipped_share"]["per_seed"][2] == pytest.approx(30 / 3030)
    # The row-budget arm still reads skipped over 2 · B · t: 800 / 200,000.
    assert arms["line"]["skipped_share"]["mean"] == pytest.approx(0.004)

def test_a_pcs_arm_that_drew_no_rows_has_a_skipped_share_of_zero(analysis, tmp_path):
    pcs_target = {"granularity": "pcs", "alpha": 0.0, "budget": 8, "refresh": R}
    write_race(tmp_path, {"none": {0: 0.086, 1: 0.091, 2: 0.083}, "pcs": {0: 0.074, 1: 0.080, 2: 0.075}},
               pcs={"target": pcs_target, "boosted_per_t": 0, "skipped_per_t": 0})
    report = analysis.verdict(analysis.read_grades(tmp_path), tier="table")["arms"]["pcs"]
    assert report["skipped_share"]["mean"] == 0.0

def test_the_verdict_carries_the_seed_swap_placebo_and_the_summary_names_it(analysis, tmp_path, capsys):
    none = {0: 0.086, 1: 0.091, 2: 0.083}
    write_race(tmp_path, {
        "none": none,
        "random": {s: v * 0.95 for s, v in none.items()},
        "line": {0: 0.074, 1: 0.080, 2: 0.075},
    })
    result = analysis.verdict(analysis.read_grades(tmp_path), tier="table")
    report = result["arms"]["line"]
    assert report["placebo_vs_none"] == analysis.seed_swap(report["exploitability"], none)
    assert report["placebo_vs_none"]["pairing"] == [(0, 1), (1, 2), (2, 0)]
    assert report["placebo_vs_random"]["status"] == "complete"
    assert report["placebo_vs_random"]["b"] == pytest.approx({0: 0.091 * 0.95, 1: 0.083 * 0.95, 2: 0.086 * 0.95})
    assert "placebo" in report["summary"] and "swap" in report["summary"]
    assert f"{report['placebo_vs_none']['mean_gain']:.1%}" in report["summary"]
    analysis.print_verdict(result)
    out = capsys.readouterr().out
    assert "placebo" in out.splitlines()[2]      # one more column in the table's header
    assert f"{report['placebo_vs_none']['mean_gain']:+6.1%}" in out

def test_a_boosted_arm_graded_without_a_target_in_its_config_is_refused(analysis, tmp_path):
    for seed in (0, 1, 2):
        write_run(tmp_path, "table", "none", seed, power_curve(0.086))
        path = write_run(tmp_path, "table", "line", seed, power_curve(0.074))
        file = json.loads(path.read_text())
        for entry in file.values():
            entry["config"]["target"] = None
        path.write_text(json.dumps(file))
    with pytest.raises(ValueError, match="line.*target"):
        analysis.verdict(analysis.read_grades(tmp_path), tier="table")

def test_a_grade_without_a_boost_record_is_refused_by_name(analysis, tmp_path):
    for seed in (0, 1, 2):
        write_run(tmp_path, "table", "none", seed, power_curve(0.086))
        path = write_run(tmp_path, "table", "line", seed, power_curve(0.074))
        file = json.loads(path.read_text())
        for entry in file.values():
            del entry["boost"]
        path.write_text(json.dumps(file))
    with pytest.raises(ValueError, match="boost record"):
        analysis.verdict(analysis.read_grades(tmp_path), tier="table")

def test_a_tier_with_no_run_is_refused_by_name(analysis, tmp_path):
    write_run(tmp_path, "table", "none", 0, power_curve(0.086))
    with pytest.raises(ValueError, match="net"):
        analysis.verdict(analysis.read_grades(tmp_path), tier="net")

# ---------------------------------------------------------------------------
# The reader
# ---------------------------------------------------------------------------

def test_read_grades_nests_tier_arm_seed_mark_column_and_skips_the_verdict_file(analysis, tmp_path):
    write_run(tmp_path, "table", "none", 0, power_curve(0.086))
    write_run(tmp_path, "table", "line", 1, power_curve(0.074))
    write_run(tmp_path, "net", "none", 0, power_curve(0.070), columns=("exact", "pi", "current"))
    (tmp_path / "verdict-table.json").write_text("{}")
    (tmp_path / "variance-table-line-s0.json").write_text("{}")
    grades = analysis.read_grades(tmp_path)
    assert sorted(grades) == ["net", "table"]
    assert sorted(grades["table"]) == ["line", "none"]
    assert list(grades["table"]["line"]) == [1]
    assert sorted(grades["table"]["line"][1]) == list(GRID)
    assert sorted(grades["table"]["line"][1][200]) == ["current", "exact"]
    assert sorted(grades["net"]["none"][0][200]) == ["current", "exact", "pi"]
    assert grades["table"]["none"][0][200]["exact"]["hands_per_seat"] == 2_000_000

def test_read_grades_refuses_a_file_whose_run_disagrees_with_its_name(analysis, tmp_path):
    write_run(tmp_path, "table", "line", 0, power_curve(0.074),
              run={"tier": "table", "arm": "line", "seed": 1, "name": "table-line-s1"})
    with pytest.raises(ValueError, match="table-line-s0.json"):
        analysis.read_grades(tmp_path)
    (tmp_path / "table-line-s0.json").unlink()
    write_run(tmp_path, "table", "line", 0, power_curve(0.074),
              run={"tier": "table", "arm": "random", "seed": 0, "name": "table-random-s0"})
    with pytest.raises(ValueError, match="random"):
        analysis.read_grades(tmp_path)

def test_read_grades_refuses_a_key_that_is_not_a_mark(analysis, tmp_path):
    path = write_run(tmp_path, "table", "none", 0, power_curve(0.086))
    file = json.loads(path.read_text())
    file["uniform_random"] = file["deep/00200/exact"]
    path.write_text(json.dumps(file))
    with pytest.raises(ValueError, match="uniform_random"):
        analysis.read_grades(tmp_path)

# ---------------------------------------------------------------------------
# The figures and the entry point
# ---------------------------------------------------------------------------

def test_main_writes_the_verdict_and_the_three_figures(analysis, tmp_path, capsys):
    none = {0: 0.086, 1: 0.091, 2: 0.083}
    write_race(tmp_path, {
        "none": none,
        "random": {s: v * 0.95 for s, v in none.items()},
        "infoset": {s: v * 0.70 for s, v in none.items()},
        "line": {s: v * 0.80 for s, v in none.items()},
        "line_class": {s: v * 0.85 for s, v in none.items()},
        "line_r2": {s: v * 0.97 for s, v in none.items()},    # four boosted arms: two panels of two in by_line
    })
    analysis.main(["--grades", str(tmp_path), "--tier", "table"])
    for name in ("curves-table.png", "curves_clock-table.png", "by_line-table.png"):
        assert (tmp_path / name).exists(), name
        assert (tmp_path / name).stat().st_size > 20_000, name
    written = json.loads((tmp_path / "verdict-table.json").read_text())
    assert written["tier"] == "table" and written["target"] == 200
    assert written["qualifiers"] == ["none", "random", "infoset", "line"]
    assert written["arms"]["line_r2"]["vs_none"]["wins"] is False
    out = capsys.readouterr().out
    assert "qualifiers: none, random, infoset, line" in out
    assert "verdict-table.json" in out
    # A second read of the directory ignores the verdict it just wrote.
    assert sorted(analysis.read_grades(tmp_path)["table"]) == ["infoset", "line", "line_class", "line_r2", "none", "random"]

def test_the_curves_stack_one_panel_per_boosted_arm_and_the_leak_figure_needs_the_baselines_last_mark(analysis, tmp_path, monkeypatch):
    none = {0: 0.086, 1: 0.091, 2: 0.083}
    write_race(tmp_path, {"none": none, "line": {s: v * 0.80 for s, v in none.items()},
                          "infoset": {s: v * 0.70 for s, v in none.items()}},
               none={"leak_scale": None})
    grades = analysis.read_grades(tmp_path)
    panels = []
    real = analysis._stacked

    def counting(n, **kw):
        panels.append(n)
        return real(n, **kw)

    monkeypatch.setattr(analysis, "_stacked", counting)
    analysis.fig_curves(grades, "table", tmp_path / "c.png", x="hands")
    analysis.fig_curves(grades, "table", tmp_path / "cc.png", x="clock")
    assert panels == [2, 2]
    with pytest.raises(ValueError, match="x must be"):
        analysis.fig_curves(grades, "table", tmp_path / "x.png", x="iterations")
    with pytest.raises(ValueError, match="no leak by line"):
        analysis.fig_by_line(grades, "table", tmp_path / "b.png")
    analysis.main(["--grades", str(tmp_path), "--tier", "table"])      # still writes the rest
    assert (tmp_path / "curves-table.png").exists() and not (tmp_path / "by_line-table.png").exists()

def test_the_leak_figure_puts_at_most_three_arms_in_a_panel(analysis):
    assert analysis._panels_of([]) == [[]]
    assert analysis._panels_of(["line"]) == [["line"]]
    assert analysis._panels_of(["infoset", "line", "line_class"]) == [["infoset", "line", "line_class"]]
    assert analysis._panels_of(["infoset", "line", "line_class", "line_r2"]) == [["infoset", "line"], ["line_class", "line_r2"]]
    assert analysis._panels_of(list("abcde")) == [["a", "b", "c"], ["d", "e"]]
    assert analysis.ARMS_PER_PANEL == len(analysis.CATEGORICAL) == 3

def test_the_line_leaks_average_over_the_seeds_that_carry_one(analysis, tmp_path):
    write_run(tmp_path, "table", "none", 0, power_curve(0.080), leak_scale=1.0)
    write_run(tmp_path, "table", "none", 1, power_curve(0.080), leak_scale=3.0)
    write_run(tmp_path, "table", "none", 2, power_curve(0.080))           # no leak yet
    runs = analysis.read_grades(tmp_path)["table"]["none"]
    leaks = analysis._line_leaks(runs, target=200)
    assert len(leaks) == 24
    assert leaks[0] == {"line": "line 0", "stage": "round 1", "mean": pytest.approx(2.0), "seeds": 2}
    assert leaks[3]["mean"] == pytest.approx(np.mean([1.0 / 4, 3.0 / 4]))
