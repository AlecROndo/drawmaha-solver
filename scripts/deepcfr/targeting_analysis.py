"""The race's verdict, read from the committed grade files and nothing else.

    uv run python scripts/deepcfr/targeting_analysis.py --tier table
    uv run python scripts/deepcfr/targeting_analysis.py --tier net --grades figures/rung4/targeting --target 200

Writes `verdict-<tier>.json`, `curves-<tier>.png`, `curves_clock-<tier>.png` and
`by_line-<tier>.png` into the grades directory (one set a tier, so the net
tier's verdict never overwrites the table tier's) and prints the verdict table. Every number comes
from the files `scripts/deepcfr/targeting_experiment.py` wrote, one per run,
named `<tier>-<arm>-s<seed>.json` and keyed `deep/<t>/<column>` as
`figures/rung4/grades.json` is; nothing is typed in, and nothing here runs a
grader, so the verdict is reproducible from the committed directory alone.

**The question** (`docs/notes/targeting-preregistration.md`): does aiming
the boost at the leaks lower the exact average's exploitability faster than
plain sampling, and does the aim matter beyond boosting anywhere? Each
boosted arm is therefore judged twice at the target mark: against `none`,
the baseline, and against `random`, the control that boosts unaimed rows.

**The win rule, and why "every pair and 10%".** Seeds are paired: seed s of
every arm walks the same hands until the strategies drift, so the honest
comparison is seed s against seed s, not mean against mean. Arm A beats B
when A is lower in every seed pair and the mean of the relative gains
(B − A) / B is at least `WIN_MARGIN`. "Every pair" guards against one lucky
seed carrying the mean; the 10% is the bar the run log and the size sweep
already use for a one-seed difference, and three seeds are the fewest that
make "every pair" mean anything, so a comparison with fewer, or with a seed
graded on one side only, reads `incomplete` and is never computed from the
seeds present as if they were three.

**The equal-clock reading, and why it is secondary.** A boosted table
iteration costs about 3.2× a plain one, so an equal-iteration win can be an
equal-time loss. For each seed the boosted arm's exact average is read at
the training clock the baseline took to reach the target, by log-linear
interpolation between the two marks that bracket that clock:

    log e(τ) = log e(tₖ) + (log e(tₖ₊₁) − log e(tₖ)) · (τ − cₖ) / (cₖ₊₁ − cₖ)

Log-linear in the clock — exponential decay between marks — because the
curve is closer to a straight line in log e than in e: linear in e would
read every mid-point too high. It is a local stand-in for the power law
exploitability roughly follows, e ∝ t^(−γ), which is straight in log e
against log t, not against t. Over the grid's gaps the two readings stay
close, and the stand-in always reads high: log t is concave, so the chord
of −γ log t between two marks lies above it, by at most 3% over a 2× gap
and 5% over the 2.5× gap from 20 to 50 when γ = ½ (twice that at γ = 1).
A reading that errs high never flatters the arm it is taken on. (The
chord argument is in t and the interpolation runs in the clock; a boosted
arm's clock is linear in t between marks up to the refreshes inside the
gap, about 206 s each against 25 iterations of 90 s, so the ordering holds
up to that small departure.) Past the
last mark the arm reached its last mark inside the baseline's clock; its
last value is the reading, a floor on what the unspent clock would have
bought it, and the seed is flagged. The reading is reported beside the primary
and is not the verdict unless Alec promotes it (open item 3 of the
pre-registration): the clock depends on this Mac's load (the
pre-registration's amendment measured a refresh and a grade a third to
several-fold slower beside other work), while the mark does not.

**The seed-swap placebo.** The win rule leans on the seed pairing, so a
reader should know how much of a reported gain the pairing itself could
manufacture. `seed_swap` rotates the reference's seeds by one (arm seed
sᵢ against reference seed sᵢ₊₁, the last against the first) and applies
the same rule to those unpaired pairs; the result sits beside each
comparison as `placebo_vs_none` and `placebo_vs_random`. What the swap
tests is the rule's every-pair-lower condition: with the pairing broken,
the arm's seeds are lower than the reference's in every pair only when
the two seed sets are separated — every arm seed under the reference seed
it is now matched with — and not merely when each arm seed sat under its
own paired seed, which one lucky walk against one unlucky walk can
arrange. The mean gain barely moves under the swap (the same three
reference values enter it, weighted a little differently), so it is
reported for completeness and discriminates nothing; `lower_pairs` is the
reading. The placebo is read, not ruled on: it never decides a win.

**Qualifiers.** `none`, `random`, and the boosted arms that beat `none` by
the rule, ranked by mean gain, at most two; these are the net tier's arms.

**The figures and the three-ink constraint.** The house palette validates
three categorical inks and no fourth, so no figure puts more than three
arms in one panel. `curves` stacks one panel per boosted arm on a shared
hands axis (`curves_clock`: the training clock), each panel holding `none`
in ink, `random` in the muted grey and the arm in the first categorical
ink, thin per seed and bold for the mean, so a reader sees the arm against
both references without a legend of five colours. `by_line` takes `none`'s
twenty leakiest betting lines at the target and sets each boosted arm's
leak on the same lines beside it, three arms a panel, a second panel for
the rest: a win can then be read as "the targeted lines got quieter", or
not. Every title states the finding it draws.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedFormatter, FixedLocator, FormatStrFormatter, NullLocator

from drawmaha_solver.plotting import (
    BASELINE,
    CATEGORICAL,
    GRID,
    INK,
    MUTED,
    SECONDARY,
    SURFACE,
    legend,
    save,
)

GRADES = Path("figures/rung4/targeting")
TIERS = ("table", "net")
TARGET = 200
PRIMARY = "exact"
BASELINE_ARM = "none"
CONTROL_ARM = "random"
# The boosted arms in the order the pre-registration lists them; an arm the
# files hold under another name is appended after these, sorted.
BOOSTED_ARMS = ("infoset", "line", "line_class", "line_r2", "pcs")
WIN_MARGIN = 0.10
MIN_SEEDS = 3
TOP_LINES = 20
ARMS_PER_PANEL = len(CATEGORICAL)

_FILE = re.compile(r"^(?P<tier>table|net)-(?P<arm>[a-z0-9_]+)-s(?P<seed>\d+)\.json$")
_KEY = re.compile(r"^deep/(?P<t>\d{5})/(?P<column>exact|pi|current)$")

Grades = dict[str, dict[str, dict[int, dict[int, dict[str, dict]]]]]
Runs = Mapping[int, Mapping[int, Mapping[str, dict]]]

# ---------------------------------------------------------------------------
# Reading the directory
# ---------------------------------------------------------------------------

def read_grades(directory: Path) -> Grades:
    """The grade files of `directory` → tier → arm → seed → t → column → entry.

    One file per run, `<tier>-<arm>-s<seed>.json`; any other file (the
    verdict, the variance check) is left alone. An entry whose `run` record
    disagrees with the file it sits in is refused by name: a hand-renamed
    file would otherwise pair one arm's seed with another's.
    """
    grades: Grades = {}
    for path in sorted(Path(directory).glob("*.json")):
        match = _FILE.match(path.name)
        if match is None:
            continue
        named = {"tier": match["tier"], "arm": match["arm"], "seed": int(match["seed"])}
        for key, entry in json.loads(path.read_text()).items():
            parsed = _KEY.match(key)
            if parsed is None:
                raise ValueError(f"{path.name}: {key!r} is not a deep/<t>/<column> key")
            run = entry.get("run") or {}
            if any(run.get(field) != value for field, value in named.items()):
                raise ValueError(
                    f"{path.name}: entry {key} records run {run!r}, the file name says {named!r}"
                )
            grades.setdefault(named["tier"], {}).setdefault(named["arm"], {}).setdefault(
                named["seed"], {}
            ).setdefault(int(parsed["t"]), {})[parsed["column"]] = entry
    return grades

def _tier(grades: Grades, tier: str) -> dict[str, dict[int, dict[int, dict[str, dict]]]]:
    """`grades[tier]`, refusing by name a tier the directory holds no run of."""
    if tier not in grades:
        raise ValueError(f"no {tier!r} grades; the directory holds {sorted(grades) or 'no run'}")
    return grades[tier]

def _boosted(arms: Mapping[str, object]) -> list[str]:
    """The boosted arms present, the pre-registration's order first, then any other name sorted."""
    known = [arm for arm in BOOSTED_ARMS if arm in arms]
    other = sorted(arm for arm in arms if arm not in BOOSTED_ARMS and arm not in (BASELINE_ARM, CONTROL_ARM))
    return known + other

def _at_mark(runs: Runs, t: int, column: str = PRIMARY) -> dict[int, float]:
    """seed → the column's exploitability at mark t, over the seeds graded there."""
    return {
        seed: float(marks[t][column]["exploitability"])
        for seed, marks in runs.items()
        if t in marks and column in marks[t]
    }

def _curve(marks: Mapping[int, Mapping[str, dict]], column: str = PRIMARY) -> dict[int, tuple[float, float]]:
    """One run's t → (training clock in seconds, exploitability) for the column, every mark graded."""
    return {
        t: (float(columns[column]["wall_clock_s"]), float(columns[column]["exploitability"]))
        for t, columns in marks.items()
        if column in columns
    }

# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------

def pairwise(a: Mapping[int, float], b: Mapping[int, float]) -> dict:
    """Seed-paired comparison of challenger `a` against reference `b`, both seed → exploitability.

    Complete: `gains` per seed as (b − a) / b, their mean, whether `a` is
    lower in every pair, and `wins` = lower everywhere and `mean_gain` at
    least `WIN_MARGIN`. Incomplete (`status`, `missing`, `wins` False) when
    a seed is graded on one side only or fewer than `MIN_SEEDS` are paired:
    the rule is never applied to the seeds present as if they were three.
    Refuses a reference of zero or negative exploitability by name: the
    relative gain divides by it, and a graded exact average is never zero.
    """
    seeds = sorted(set(a) & set(b))
    missing = sorted(set(a) ^ set(b))
    if missing or len(seeds) < MIN_SEEDS:
        reason = (
            f"seeds {missing} graded on one side only" if missing
            else f"{len(seeds)} seeds paired; {MIN_SEEDS} are the fewest"
        )
        return {"status": "incomplete", "missing": missing, "seeds": seeds, "wins": False, "reason": reason}
    if any(b[seed] <= 0 for seed in seeds):
        raise ValueError(
            f"the reference's exploitability must be positive to read a relative gain; got {dict((s, b[s]) for s in seeds)}"
        )
    gains = {seed: (b[seed] - a[seed]) / b[seed] for seed in seeds}
    lower_pairs = sum(a[seed] < b[seed] for seed in seeds)
    mean_gain = float(np.mean(list(gains.values())))
    lower_in_every_pair = lower_pairs == len(seeds)
    return {
        "status": "complete",
        "seeds": seeds,
        "a": {seed: float(a[seed]) for seed in seeds},
        "b": {seed: float(b[seed]) for seed in seeds},
        "gains": gains,
        "mean_gain": mean_gain,
        "lower_pairs": lower_pairs,
        "lower_in_every_pair": lower_in_every_pair,
        "wins": bool(lower_in_every_pair and mean_gain >= WIN_MARGIN),
    }

def seed_swap(a: Mapping[int, float], b: Mapping[int, float]) -> dict:
    """`pairwise` with the reference's seeds rotated by one: the placebo for a gain the seed pairing could manufacture.

    Over the sorted common seeds s₀ … sₙ₋₁, arm seed sᵢ is read against
    reference seed sᵢ₊₁ and the last against the first, so no pair walked
    the same hands. The result is `pairwise`'s over those pairs, keyed by
    the arm's seed, plus `pairing`, the (arm seed, reference seed) pairs
    used. A seed graded on one side only stays missing, so the placebo is
    incomplete exactly when the paired reading is; with fewer than two
    common seeds there is nothing to rotate and it reads incomplete with
    an empty pairing. Read `lower_pairs`: the every-pair-lower condition
    held under unpaired seeds, or not. The mean gain is nearly invariant
    to the rotation (the same reference values enter it, reweighted by
    1/b) and discriminates nothing.
    """
    common = sorted(set(a) & set(b))
    if len(common) < 2:
        return {
            "status": "incomplete", "missing": sorted(set(a) ^ set(b)), "seeds": common, "wins": False,
            "reason": f"{len(common)} common seeds; two are the fewest the swap can rotate", "pairing": [],
        }
    pairing = [(seed, common[(i + 1) % len(common)]) for i, seed in enumerate(common)]
    rotated = {arm_seed: b[reference_seed] for arm_seed, reference_seed in pairing}
    rotated.update({seed: b[seed] for seed in b if seed not in rotated})
    return {**pairwise(a, rotated), "pairing": pairing}

def at_clock(curve: Mapping[int, tuple[float, float]], clock_s: float) -> float | None:
    """The curve's exploitability at training clock `clock_s`, log-linear between the bracketing marks.

    `curve` is t → (clock through mark t, exploitability there). None before
    the first mark (nothing to read); past the last mark, the last value —
    the arm finished inside that clock, so its last value is a floor on the
    reading — and the caller flags that seed. Log-linear in the clock is a
    local stand-in for the power law in t that exploitability roughly
    follows (straight in log e against log t); the module docstring says
    why it reads a few percent high and so never flatters the arm. Refuses
    an exploitability that is not positive: there is no log to interpolate,
    and a graded exact average of a finite run is never zero.
    """
    marks = sorted(curve)
    clocks = [float(curve[t][0]) for t in marks]
    values = [float(curve[t][1]) for t in marks]
    if any(later <= earlier for earlier, later in zip(clocks, clocks[1:])):
        raise ValueError(f"the training clock does not increase mark by mark: {dict(zip(marks, clocks))}")
    if any(value <= 0 for value in values):
        raise ValueError(f"exploitability must be positive to interpolate in log e; the curve holds {dict(zip(marks, values))}")
    if not marks or clock_s < clocks[0]:
        return None
    if clock_s >= clocks[-1]:
        return values[-1]
    k = bisect_right(clocks, clock_s) - 1
    share = (clock_s - clocks[k]) / (clocks[k + 1] - clocks[k])
    return math.exp(math.log(values[k]) + (math.log(values[k + 1]) - math.log(values[k])) * share)

# ---------------------------------------------------------------------------
# The verdict
# ---------------------------------------------------------------------------

def _mean(values: Sequence[float]) -> float | None:
    """The arithmetic mean, or None when there is nothing to average (an arm not yet graded)."""
    return float(np.mean(values)) if len(values) else None

def _equal_clock(arm_runs: Runs, none_runs: Runs, *, target: int) -> dict:
    """The arm against `none` at equal training clock: each seed's arm read at that seed's `none` clock at `target`.

    A `pairwise` result with the clocks, the readings and the seeds flagged
    past the arm's last mark (read as the last value, a floor: the arm
    finished inside that clock) or before its first (unreadable, so left
    out and reported missing).
    """
    none_values = _at_mark(none_runs, target)
    clocks: dict[int, float] = {}
    readings: dict[int, float] = {}
    past_last_mark: list[int] = []
    before_first_mark: list[int] = []
    for seed in sorted(set(none_values) & set(arm_runs)):
        clock = float(none_runs[seed][target][PRIMARY]["wall_clock_s"])
        curve = _curve(arm_runs[seed])
        clocks[seed] = clock
        reading = at_clock(curve, clock)
        if reading is None:
            before_first_mark.append(seed)
            continue
        readings[seed] = reading
        if clock > max(c for c, _ in curve.values()):
            past_last_mark.append(seed)
    return {
        "clock_s": clocks,
        "readings": readings,
        "past_last_mark": past_last_mark,
        "before_first_mark": before_first_mark,
        **pairwise(readings, none_values),
    }

def _target(entry: Mapping, arm: str) -> Mapping:
    """The arm's saved TargetSpec (granularity, B, …) from the mark's config; refused by name when the arm has no aim."""
    target = (entry.get("config") or {}).get("target")
    if not target or "budget" not in target:
        raise ValueError(f"arm {arm!r} is graded with no target in its config; B cannot be read")
    return target

def _skipped_share(entry: Mapping, rows: Mapping[str, Sequence[int]], arm: str, *, target: int) -> float:
    """Cumulative skipped rows over the rows the boost set out to draw through mark `target`, both seats.

    For a row budget the boost offers B rows a seat an iteration, so the
    denominator is 2 · B · t whether or not a row was skipped. A `pcs`
    budget counts public spots, not rows: each drawn spot yields a boosted
    row for every hero row at it, hundreds to thousands, so B spots say
    nothing about rows and 2 · B · t would read the share hundreds of times
    too large. There the rows drawn are the ones the record kept, boosted
    plus skipped (both cumulative), and a run that drew none has skipped
    none of them: 0.0, never a division by zero. It is a different quantity
    from the row arms' share, so the pre-registration's 1% abort threshold
    is not read against it: the amendment of 2026-12-18 reports it (a
    `pcs` skip is a zero-arrival row of a drawn spot, expected once σ has
    moved since the refresh) and aborts on nothing.
    """
    spec = _target(entry, arm)
    skipped = float(sum(rows["skipped"]))
    if spec.get("granularity") == "pcs":
        drawn = float(sum(rows["boosted"])) + skipped
        return skipped / drawn if drawn else 0.0
    return skipped / (2 * int(spec["budget"]) * target)

def _boost_record(arm_runs: Runs, arm: str, *, target: int) -> dict:
    """The boost's cost and diagnostics at `target`, per seed and averaged, from the `boost` record beside the grade.

    `cost.share` is boost + refresh seconds over the training clock;
    `skipped_share` is cumulative skipped rows over the rows the boost set
    out to draw (2 · B · t for a row budget, boosted + skipped for a `pcs`
    spot budget; `_skipped_share` says why), the pre-registration's 1%
    diagnostic; `turned_down` is the walk's rows
    held at weight 0, cumulative per seat, read against capacity. A grade
    with no `boost` record is refused by name: the launcher writes one
    beside every grade, so its absence means another writer.
    """
    per_seed: dict[int, dict] = {}
    for seed in sorted(arm_runs):
        marks = arm_runs[seed]
        if target not in marks or PRIMARY not in marks[target]:
            continue
        entry = marks[target][PRIMARY]
        if "boost" not in entry:
            raise ValueError(
                f"arm {arm!r} seed {seed} at t = {target} carries no boost record; targeting_experiment.py writes one "
                "beside every grade, so this file came from another writer"
            )
        rows, seconds = entry["boost"]["rows"], entry["boost"]["seconds"]
        boost_s = float(sum(seconds["boost"]))
        refresh_s = float(seconds["refresh"])
        clock_s = float(seconds["iteration"])
        per_seed[seed] = {
            "boost_s": boost_s,
            "refresh_s": refresh_s,
            "clock_s": clock_s,
            "share": (boost_s + refresh_s) / clock_s,
            "refreshes": int(seconds["refreshes"]),
            "skipped_share": _skipped_share(entry, rows, arm, target=target),
            "turned_down": [int(n) for n in rows["turned_down"]],
        }
    seeds = list(per_seed.values())
    return {
        "cost": {
            "share": _mean([s["share"] for s in seeds]),
            "boost_s": _mean([s["boost_s"] for s in seeds]),
            "refresh_s": _mean([s["refresh_s"] for s in seeds]),
            "clock_s": _mean([s["clock_s"] for s in seeds]),
            "refreshes": _mean([s["refreshes"] for s in seeds]),
            "per_seed": {seed: {k: v for k, v in s.items() if k not in ("skipped_share", "turned_down")} for seed, s in per_seed.items()},
        },
        "skipped_share": {
            "mean": _mean([s["skipped_share"] for s in seeds]),
            "per_seed": {seed: s["skipped_share"] for seed, s in per_seed.items()},
        },
        "turned_down": {
            "mean": [_mean([s["turned_down"][seat] for s in seeds]) for seat in (0, 1)] if seeds else None,
            "per_seed": {seed: s["turned_down"] for seed, s in per_seed.items()},
        },
    }

def _finding(arm: str, comparison: Mapping, *, against: str, when: str) -> str:
    """One comparison in plain words: pairs lower, mean gain and the rule's call, or why it is incomplete."""
    if comparison["status"] == "incomplete":
        return f"{arm} against {against} {when}: incomplete ({comparison['reason']})"
    gain = comparison["mean_gain"]
    direction = "lower" if gain >= 0 else "higher"
    call = "a win" if comparison["wins"] else "not a win"
    return (
        f"{arm} against {against} {when}: lower in {comparison['lower_pairs']} of "
        f"{len(comparison['seeds'])} seeds, {abs(gain):.1%} {direction} on average — {call}"
    )

def _placebo_size(placebo: Mapping) -> str:
    """A seed-swap placebo in words: pairs lower under the swap, and the (nearly pairing-invariant) mean gain; or why it is incomplete."""
    if placebo["status"] == "incomplete":
        return f"incomplete ({placebo['reason']})"
    gain = placebo["mean_gain"]
    return f"lower in {placebo['lower_pairs']} of {len(placebo['seeds'])} unpaired seeds, {abs(gain):.1%} {'lower' if gain >= 0 else 'higher'} on average"

def _summary(arm: str, report: Mapping, *, target: int) -> str:
    """The arm's verdict as one paragraph: both comparisons, the seed-swap placebo, the equal-clock reading, the cost."""
    when = f"at t = {target}"
    parts = [
        _finding(arm, report["vs_none"], against=BASELINE_ARM, when=when),
        _finding(arm, report["vs_random"], against=CONTROL_ARM, when=when),
    ]
    if report["vs_none"]["wins"] and report["vs_random"]["status"] == "complete" and not report["vs_random"]["wins"]:
        parts.append("boosted rows help wherever they land")
    parts.append(
        f"the seed-swap placebo reads {_placebo_size(report['placebo_vs_none'])} against {BASELINE_ARM} and "
        f"{_placebo_size(report['placebo_vs_random'])} against {CONTROL_ARM} "
        "(every pair still lower with the pairing broken means the seed sets are separated; the mean gain barely moves under a swap)"
    )
    clock = report["equal_clock"]
    parts.append(_finding(arm, clock, against=BASELINE_ARM, when=f"at {BASELINE_ARM}'s clock to t = {target}"))
    if clock["past_last_mark"]:
        parts.append(f"read past the last mark in seeds {clock['past_last_mark']}")
    cost = report["cost"]
    if cost["share"] is not None:
        parts.append(
            f"the boost and its {cost['refreshes']:.0f} refreshes took {cost['share']:.0%} of the training clock"
        )
    return "; ".join(parts)

def verdict(grades: Grades, *, tier: str, target: int = TARGET) -> dict:
    """The pre-registered verdict of one tier at mark `target`, as plain JSON.

    Per boosted arm: `vs_none` and `vs_random` by `pairwise` on the exact
    average at `target`, `placebo_vs_none` and `placebo_vs_random` the same
    pairs by `seed_swap` (read, never ruled on), `equal_clock` the same
    against `none` at equal training clock, the boost's `cost`,
    `skipped_share` and `turned_down`, and a `summary` in words. `qualifiers` are the net tier's arms: `none`,
    `random`, and the arms that beat `none`, by mean gain, at most two.
    """
    arms = _tier(grades, tier)
    none_runs = arms.get(BASELINE_ARM, {})
    none = _at_mark(none_runs, target)
    random = _at_mark(arms.get(CONTROL_ARM, {}), target)
    report: dict[str, dict] = {}
    for arm in _boosted(arms):
        own = _at_mark(arms[arm], target)
        result = {
            "exploitability": own,
            "vs_none": pairwise(own, none),
            "vs_random": pairwise(own, random),
            "placebo_vs_none": seed_swap(own, none),
            "placebo_vs_random": seed_swap(own, random),
            "equal_clock": _equal_clock(arms[arm], none_runs, target=target),
            **_boost_record(arms[arm], arm, target=target),
        }
        result["summary"] = _summary(arm, result, target=target)
        report[arm] = result
    winners = sorted(
        (arm for arm in report if report[arm]["vs_none"]["wins"]),
        key=lambda arm: -report[arm]["vs_none"]["mean_gain"],
    )
    return {
        "tier": tier,
        "target": target,
        "column": PRIMARY,
        "win_margin": WIN_MARGIN,
        "baseline": none,
        "control": random,
        "arms": report,
        "qualifiers": [BASELINE_ARM, CONTROL_ARM, *winners[:2]],
    }

def print_verdict(result: Mapping) -> None:
    """The verdict as a terminal table: one row per boosted arm (the placebo column is the seed swap against `none`), the qualifiers last."""
    def cell(comparison: Mapping) -> str:
        if comparison["status"] == "incomplete":
            return "incomplete"
        mark = "WIN" if comparison["wins"] else "no"
        return f"{comparison['mean_gain']:+6.1%} {comparison['lower_pairs']}/{len(comparison['seeds'])} {mark}"

    def placebo(comparison: Mapping) -> str:
        if comparison["status"] == "incomplete":
            return "incomplete"
        return f"{comparison['mean_gain']:+6.1%} {comparison['lower_pairs']}/{len(comparison['seeds'])}"

    print(f"\n{result['tier']} tier, exact average at t = {result['target']}, win = lower in every seed pair "
          f"and ≥ {result['win_margin']:.0%} on average")
    print(f"{'arm':<11}{'vs none':>18}{'vs random':>18}{'placebo':>12}{'equal clock':>18}{'cost':>8}{'refr':>6}{'skipped':>9}{'turned down':>24}")
    for arm, report in result["arms"].items():
        cost = report["cost"]
        share = f"{cost['share']:.0%}" if cost["share"] is not None else "-"
        refreshes = f"{cost['refreshes']:.0f}" if cost["refreshes"] is not None else "-"
        skipped = f"{report['skipped_share']['mean']:.2%}" if report["skipped_share"]["mean"] is not None else "-"
        turned = report["turned_down"]["mean"]
        turned = f"{turned[0]:,.0f} / {turned[1]:,.0f}" if turned else "-"
        print(f"{arm:<11}{cell(report['vs_none']):>18}{cell(report['vs_random']):>18}"
              f"{placebo(report['placebo_vs_none']):>12}{cell(report['equal_clock']):>18}"
              f"{share:>8}{refreshes:>6}{skipped:>9}{turned:>24}")
    for arm, report in result["arms"].items():
        print(f"  {report['summary']}")
    print(f"qualifiers: {', '.join(result['qualifiers'])}")

# ---------------------------------------------------------------------------
# The figures
# ---------------------------------------------------------------------------

def _style(ax: plt.Axes) -> None:
    """The house axes chrome of `plotting.new_axes` on an axes that already exists (a stacked panel)."""
    ax.set_facecolor(SURFACE)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(BASELINE)
    ax.tick_params(colors=MUTED, labelsize=8.5)

def _stacked(n: int, *, figsize: tuple[float, float], hspace: float) -> tuple[plt.Figure, list[plt.Axes]]:
    """`n` panels stacked on one shared x axis, each styled as the house axes are; `hspace` is the gap in panel heights."""
    fig, axes = plt.subplots(n, 1, figsize=figsize, dpi=150, sharex=True, squeeze=False,
                             gridspec_kw={"hspace": hspace})
    fig.set_facecolor(SURFACE)
    panels = list(axes[:, 0])
    for ax in panels:
        _style(ax)
    return fig, panels

def _series(runs: Runs, *, x: str) -> dict[int, tuple[list[float], list[float]]]:
    """seed → (x values, exploitabilities) of the exact average in training order; x in hands per seat or clock hours."""
    out = {}
    for seed, marks in runs.items():
        points = sorted(
            (t, columns[PRIMARY]) for t, columns in marks.items() if PRIMARY in columns
        )
        xs = [
            float(entry["hands_per_seat"]) if x == "hands" else float(entry["wall_clock_s"]) / 3600.0
            for _, entry in points
        ]
        out[seed] = (xs, [float(entry["exploitability"]) for _, entry in points])
    return out

def _mean_curve(runs: Runs, *, x: str) -> tuple[list[float], list[float]]:
    """The seeds' mean curve over the marks every seed reached: mean x (clocks differ) against mean exploitability."""
    common = sorted(set.intersection(*(set(marks) for marks in runs.values()))) if runs else []
    xs, ys = [], []
    for t in common:
        entries = [marks[t][PRIMARY] for marks in runs.values() if PRIMARY in marks[t]]
        if len(entries) != len(runs):
            continue
        xs.append(float(np.mean([e["hands_per_seat"] if x == "hands" else e["wall_clock_s"] / 3600.0 for e in entries])))
        ys.append(float(np.mean([e["exploitability"] for e in entries])))
    return xs, ys

def _draw_arm(ax: plt.Axes, runs: Runs, *, x: str, colour: str, label: str) -> None:
    """One arm into a panel: every seed thin and translucent, the mean bold with markers."""
    for xs, ys in _series(runs, x=x).values():
        ax.plot(xs, ys, color=colour, linewidth=0.8, alpha=0.45)
    xs, ys = _mean_curve(runs, x=x)
    ax.plot(xs, ys, color=colour, linewidth=2.0, marker="o", markersize=3.5,
            label=f"{label}, mean of {len(runs)} seed{'s' if len(runs) != 1 else ''}")

def fig_curves(grades: Grades, tier: str, out: Path, *, x: str, target: int = TARGET) -> None:
    """Exploitability of the exact average against hands (`x="hands"`) or the training clock (`x="clock"`), one panel per boosted arm.

    Panels share the x axis; each holds `none` in ink, `random` muted and
    the arm in the first categorical ink, so no panel needs a fourth colour.
    Titles state the verdict's finding for that arm — at the target mark
    for hands, at `none`'s clock for the clock figure. With no boosted arm
    graded yet, one panel shows the two references.
    """
    if x not in ("hands", "clock"):
        raise ValueError(f"x must be 'hands' or 'clock', not {x!r}")
    arms = _tier(grades, tier)
    result = verdict(grades, tier=tier, target=target)
    panels = _boosted(arms) or [None]
    fig, axes = _stacked(len(panels), figsize=(8.5, 1.2 + 3.2 * len(panels)), hspace=0.38)
    none_clock = _at_clock_mark(arms.get(BASELINE_ARM, {}), target)
    marks = sorted({
        float(entry["hands_per_seat"])
        for runs in arms.values() for seed_marks in runs.values()
        for columns in seed_marks.values() for entry in columns.values()
    })
    for ax, arm in zip(axes, panels, strict=True):
        if BASELINE_ARM in arms:
            _draw_arm(ax, arms[BASELINE_ARM], x=x, colour=INK, label=BASELINE_ARM)
        if CONTROL_ARM in arms:
            _draw_arm(ax, arms[CONTROL_ARM], x=x, colour=MUTED, label=CONTROL_ARM)
        if arm is None:
            title = f"{tier} tier: no boosted arm graded yet; {BASELINE_ARM} and {CONTROL_ARM} only"
        else:
            _draw_arm(ax, arms[arm], x=x, colour=CATEGORICAL[0], label=arm)
            report = result["arms"][arm]
            hands = _hands_at(arms[arm], target)
            title = (
                _finding(arm, report["vs_none"], against=BASELINE_ARM,
                         when=f"at t = {target}" + (f" ({hands / 1e6:.0f}M hands per seat)" if hands else ""))
                if x == "hands" else
                _finding(arm, report["equal_clock"], against=BASELINE_ARM,
                         when=f"at {BASELINE_ARM}'s clock to t = {target}")
            )
        if x == "clock" and none_clock is not None:
            ax.axvline(none_clock / 3600.0, color=BASELINE, linewidth=1.0, linestyle="--")
            ax.annotate(f"{BASELINE_ARM} reaches t = {target}", (none_clock / 3600.0, 1.0),
                        xycoords=("data", "axes fraction"), textcoords="offset points", xytext=(4, -2),
                        va="top", fontsize=7.5, color=SECONDARY)
        ax.set_title(title, color=INK, fontsize=9.5, loc="left", pad=8)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FormatStrFormatter("%g"))
        ax.yaxis.set_minor_formatter(FormatStrFormatter("%g"))
        if x == "hands":
            # The grid's marks as plain counts (100k … 2M), never 1e+06.
            ax.xaxis.set_major_locator(FixedLocator(marks))
            ax.xaxis.set_major_formatter(FixedFormatter([_hands_label(h) for h in marks]))
            ax.xaxis.set_minor_locator(NullLocator())
        else:
            ax.xaxis.set_major_formatter(FormatStrFormatter("%g"))
        ax.set_ylabel("exploitability of the\nexact average (chips per hand)", color=MUTED, fontsize=8.5)
        legend(ax, loc="lower left")
    axes[-1].set_xlabel(
        "hands sampled per seat (K = 10,000 a mark)" if x == "hands"
        else "training clock, hours (iterations and refreshes; saves excluded)",
        color=MUTED, fontsize=9,
    )
    save(fig, out)

def _hands_label(hands: float) -> str:
    """Hands per seat as an axis tick: 100k, 500k, 1M, 2M."""
    return f"{hands / 1e6:g}M" if hands >= 1e6 else f"{hands / 1e3:g}k"

def _at_clock_mark(runs: Runs, target: int) -> float | None:
    """The seeds' mean training clock at mark `target` in seconds, or None when no seed has reached it."""
    clocks = [float(marks[target][PRIMARY]["wall_clock_s"]) for marks in runs.values()
              if target in marks and PRIMARY in marks[target]]
    return _mean(clocks)

def _hands_at(runs: Runs, target: int) -> int | None:
    """Hands per seat at mark `target`, read off the first seed graded there (every seed samples the same)."""
    for marks in runs.values():
        if target in marks and PRIMARY in marks[target]:
            return int(marks[target][PRIMARY]["hands_per_seat"])
    return None

def _line_leaks(runs: Runs, *, target: int) -> dict[int, dict]:
    """point → {line, stage, mean, seeds}: the exact average's leak per betting line at `target`, mean over the seeds that carry one."""
    acc: dict[int, dict] = {}
    for marks in runs.values():
        entry = marks.get(target, {}).get(PRIMARY)
        leak = entry.get("leak") if entry else None
        if not leak:
            continue
        for line in leak["lines"]:
            slot = acc.setdefault(line["point"], {"line": line["line"], "stage": line["stage"], "values": []})
            slot["values"].append(float(line["exploitability"]))
    return {
        point: {"line": slot["line"], "stage": slot["stage"],
                "mean": float(np.mean(slot["values"])), "seeds": len(slot["values"])}
        for point, slot in acc.items()
    }

def _panels_of(arms: Sequence[str]) -> list[list[str]]:
    """The boosted arms cut into panels of at most three (two and two when there are four), the three-ink constraint."""
    if len(arms) == 4:
        return [list(arms[:2]), list(arms[2:])]
    return [list(arms[i:i + ARMS_PER_PANEL]) for i in range(0, len(arms), ARMS_PER_PANEL)] or [[]]

def fig_by_line(grades: Grades, tier: str, out: Path, *, target: int = TARGET) -> None:
    """`none`'s twenty leakiest betting lines at `target` with each boosted arm's leak on the same lines beside them.

    Horizontal bars in chips per hundred hands, the baseline in the neutral
    grey and up to three arms a panel in the categorical inks; the title
    reads how much of `none`'s exploitability the lines hold and by how much
    each arm moved them in sum. Refuses by name a baseline with no leak at
    the target (the leak is written at the last mark only).
    """
    arms = _tier(grades, tier)
    base = _line_leaks(arms.get(BASELINE_ARM, {}), target=target)
    if not base:
        raise ValueError(f"{BASELINE_ARM} carries no leak by line at t = {target} in the {tier} tier")
    top = sorted(base, key=lambda point: -base[point]["mean"])[:TOP_LINES]
    base_total = sum(slot["mean"] for slot in base.values())
    top_total = sum(base[point]["mean"] for point in top)
    boosted = {arm: _line_leaks(arms[arm], target=target) for arm in _boosted(arms)}
    boosted = {arm: leaks for arm, leaks in boosted.items() if leaks}
    panels = _panels_of(list(boosted))
    fig, axes = _stacked(len(panels), figsize=(9.0, 0.8 + 6.4 * len(panels)), hspace=0.12)
    y = np.arange(len(top))
    labels = [base[point]["line"] for point in top]
    for ax, panel in zip(axes, panels, strict=True):
        width = 0.8 / (1 + len(panel))
        offsets = (np.arange(1 + len(panel)) - len(panel) / 2) * width
        ax.barh(y + offsets[0], [100 * base[point]["mean"] for point in top], height=width * 0.92,
                color=BASELINE, label=f"{BASELINE_ARM}, mean of {base[top[0]]['seeds']} seeds")
        moved = []
        for slot, (arm, colour) in enumerate(zip(panel, CATEGORICAL, strict=False), start=1):
            values = [100 * boosted[arm][point]["mean"] if point in boosted[arm] else 0.0 for point in top]
            ax.barh(y + offsets[slot], values, height=width * 0.92, color=colour,
                    label=f"{arm}, mean of {max(s['seeds'] for s in boosted[arm].values())} seeds")
            moved.append(f"{arm} {sum(values) / (100 * top_total) - 1:+.0%}")
        ax.set_yticks(y, labels, fontsize=8)
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=BASELINE, linewidth=0.5)
        ax.set_title(
            f"{BASELINE_ARM}'s {len(top)} leakiest of {len(base)} lines hold {top_total / base_total:.0%} of its "
            f"exploitability at t = {target}"
            + (f"; over them: {', '.join(moved)}" if moved else "; no boosted arm carries a leak yet"),
            color=INK, fontsize=9.5, loc="left", pad=8,
        )
        legend(ax, loc="lower right")
    axes[-1].set_xlabel("exploitability held by the line, chips per 100 hands · "
                        "X check, B bet, C call, R raise, F fold", color=MUTED, fontsize=9)
    save(fig, out)

# ---------------------------------------------------------------------------

def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="The targeted-sampling race's verdict from its grade files.")
    parser.add_argument("--grades", type=Path, default=GRADES, help=f"the grade directory (default {GRADES})")
    parser.add_argument("--tier", choices=TIERS, required=True)
    parser.add_argument("--target", type=int, default=TARGET, help=f"the mark the verdict is read at (default {TARGET})")
    return parser.parse_args(argv)

def main(argv: Sequence[str] | None = None) -> None:
    """Read the grades, write `verdict-<tier>.json` and the three figures into the grades directory, print the table.

    The leak-by-line figure needs `none`'s last mark; until that run is
    graded the other outputs are still written and the figure is reported
    as not drawn.
    """
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    grades = read_grades(args.grades)
    result = verdict(grades, tier=args.tier, target=args.target)
    verdict_path = args.grades / f"verdict-{args.tier}.json"
    verdict_path.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {verdict_path.resolve()}")
    print_verdict(result)
    fig_curves(grades, args.tier, args.grades / f"curves-{args.tier}.png", x="hands", target=args.target)
    fig_curves(grades, args.tier, args.grades / f"curves_clock-{args.tier}.png", x="clock", target=args.target)
    try:
        fig_by_line(grades, args.tier, args.grades / f"by_line-{args.tier}.png", target=args.target)
    except ValueError as reason:
        print(f"by_line-{args.tier}.png not drawn: {reason}")

if __name__ == "__main__":
    main()
