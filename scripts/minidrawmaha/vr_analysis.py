"""The VR-MCCFR verdict and figures, read from the grade files, the ceiling records and the label study alone.

    uv run python scripts/minidrawmaha/vr_analysis.py --arm vr_row \\
        --grades /Users/alec/drawmaha-race/figures/rung4/pcs /Users/alec/drawmaha-vr/grades \\
        --ceiling figures/rung3/vr/ceiling-*.json --schemes figures/rung3/vr/schemes-*.json \\
        --labels figures/rung3/vr/labels-*.json --out figures/rung3/vr

The rule is the race's (`docs/notes/vr-preregistration.md`, Stage 1): the
baselined arm beats the plain one at a mark when it is lower in every seed
pair and the mean relative gain is at least 10%; the primary reading is the
exact average at the last mark both arms reach, every other mark is
secondary, and the equal-clock reading scales the plain arm's iterations by
the two arms' seconds an iteration measured under the same load (the early
marks both arms were re-run through on this Mac), since the race's plain
clocks were partly another machine's. The pairwise comparison itself is
`targeting_analysis.pairwise`, loaded by path so the two experiments share
one rule.

Figures, all in the house style (`drawmaha_solver.plotting`): the exact
average against hands for both arms, seeds thin and the mean thick; the
mean gain by mark with every seed's gain beside it; the ceiling by stage —
how much of the walk's noise sits below the row — for each frozen σ; each
bucket scheme's residual by stage; the label study's refit grades.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from drawmaha_solver.plotting import BASELINE, CATEGORICAL, MUTED, SECONDARY, legend, new_axes, save

STAGES = ("round 1", "draw", "round 2")
WIN_MARGIN = 0.10
# The frozen strategies Stage 0 measured under, by their record's file-stem tail, in hands order.
SIGMA_NAMES = {
    "t10-100k-hands": "σ at t = 10 (100k hands)",
    "t200-2m-hands": "σ at t = 200 (2M hands)",
    "lcfr-20m-hands": "LCFR at 2M × 10 (20M hands)",
}
SCHEME_ORDER = ("row", "class", "both", "hero")

def _race_analysis():
    """`scripts/deepcfr/targeting_analysis.py`, loaded by path: its `read_grades` and `pairwise` are the rule this test shares."""
    path = Path(__file__).resolve().parents[1] / "deepcfr" / "targeting_analysis.py"
    spec = importlib.util.spec_from_file_location("targeting_analysis", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

Runs = dict[str, dict[int, dict[int, dict[str, dict]]]]  # arm → seed → t → column → entry

# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def read_runs(*directories: Path) -> Runs:
    """Every table-tier grade file under the directories, merged arm → seed → t → column; an earlier directory's mark stands where a later one repeats it.

    The race's plain seeds live in one directory (marks 10 to 200), the
    early re-runs and the baselined runs in another; one run per seed per
    arm, whatever file its marks came from.
    """
    race = _race_analysis()
    runs: Runs = {}
    for directory in directories:
        for arm, seeds in race.read_grades(Path(directory)).get("table", {}).items():
            for seed, marks in seeds.items():
                held = runs.setdefault(arm, {}).setdefault(seed, {})
                for t, columns in marks.items():
                    held.setdefault(t, {})
                    for column, entry in columns.items():
                        held[t].setdefault(column, entry)
    return runs

def _at(runs: Runs, arm: str, t: int, column: str = "exact") -> dict[int, float]:
    """seed → exploitability of `arm`'s `column` at mark t, over the seeds graded there."""
    return {seed: float(m[t][column]["exploitability"]) for seed, m in runs.get(arm, {}).items() if t in m and column in m[t]}

def seconds_per_iteration(runs: Runs, arm: str) -> float | None:
    """The arm's training clock per iteration, the mean over seeds of its LAST graded mark's clock over t, from the exact column.

    The plain arm's early re-runs on this Mac (to t = 10) and the baselined
    runs share the machine and the load, so their ratio is the equal-clock
    scale; the race's own plain marks, partly another machine's, never enter
    this number because the early directory's marks are read first.
    """
    per_seed = []
    for marks in runs.get(arm, {}).values():
        graded = [t for t in marks if "exact" in marks[t] and "wall_clock_s" in marks[t]["exact"]]
        if graded:
            t = max(graded)
            per_seed.append(float(marks[t]["exact"]["wall_clock_s"]) / t)
    return float(np.mean(per_seed)) if per_seed else None

# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------

def compare(runs: Runs, *, arm: str, against: str = "none", min_seeds: int = 3, clock_scale: float | None = None, primary_t: int | None = None) -> dict:
    """The arm against the plain one by the pre-registered rule at every mark both have `min_seeds` seeds at, the primary at the last, and at equal clock.

    `by_mark[t]` is `pairwise`'s record (gains per seed, the mean, lower in
    every pair, wins); `primary` is the pre-registered mark's (`primary_t`,
    else the last mark both arms reach) with its t; `equal_clock`
    reads the arm at the plain arm's iteration count scaled by the two
    arms' seconds an iteration — `clock_scale` = plain seconds ÷ arm seconds
    when measured apart (the dedicated timing), else read from the marks —
    by log-linear interpolation between the arm's bracketing marks (a floor
    past its last mark, flagged).
    """
    race = _race_analysis()
    marks = sorted(
        t for t in set().union(*(set(m) for m in runs.get(arm, {}).values()), *(set(m) for m in runs.get(against, {}).values()))
        if len(_at(runs, arm, t)) >= min_seeds and len(_at(runs, against, t)) >= min_seeds
    )
    by_mark = {t: race.pairwise(_at(runs, arm, t), _at(runs, against, t)) for t in marks}
    at = primary_t if primary_t is not None and primary_t in by_mark else (marks[-1] if marks else None)
    primary = {"t": at, **by_mark[at]} if at is not None else {"t": None, "status": "incomplete", "wins": False}
    seconds = {arm: seconds_per_iteration(runs, arm), against: seconds_per_iteration(_early_only(runs, against), against)}
    equal_clock: dict = {"status": "incomplete", "wins": False}
    if marks and (clock_scale is not None or (seconds[arm] and seconds[against])):
        # The plain arm's primary mark's iterations, bought at the baselined arm's price.
        scale = clock_scale if clock_scale is not None else seconds[against] / seconds[arm]
        t_equal = at * scale
        readings, floors = {}, []
        for seed in by_mark[at]["seeds"]:
            curve = {t: (float(t), float(runs[arm][seed][t]["exact"]["exploitability"])) for t in runs[arm][seed] if "exact" in runs[arm][seed][t]}
            reading = race.at_clock(curve, t_equal)
            if reading is not None:
                readings[seed] = reading
                if t_equal > max(curve):
                    floors.append(seed)
        equal_clock = {"t_equal": t_equal, "scale": scale, "readings": readings, "past_last_mark": floors, **race.pairwise(readings, _at(runs, against, at))}
    return {"arm": arm, "against": against, "marks": marks, "by_mark": by_mark, "primary": primary, "seconds_per_iteration": seconds, "equal_clock": equal_clock}

# The race's first mark; the plain arm's clocks below it come from the early re-runs on this Mac.
FIRST_RACE_MARK = 10

def _early_only(runs: Runs, arm: str) -> Runs:
    """The arm's runs cut to the marks whose clock was measured on this Mac: those below the race's first mark."""
    return {arm: {seed: {t: c for t, c in marks.items() if t < FIRST_RACE_MARK} for seed, marks in runs.get(arm, {}).items()}}

# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _arm_curves(runs: Runs, arm: str, *, x: str) -> dict[int, tuple[list[float], list[float]]]:
    """seed → (x values, exploitability) over the arm's exact marks, x `hands` (per seat) or `t`."""
    out = {}
    for seed, marks in runs.get(arm, {}).items():
        ts = sorted(t for t in marks if "exact" in marks[t])
        xs = [float(marks[t]["exact"]["hands_per_seat"]) if x == "hands" else float(t) for t in ts]
        out[seed] = (xs, [float(marks[t]["exact"]["exploitability"]) for t in ts])
    return out

def fig_curves(runs: Runs, out: Path, *, x: str = "hands", arms: Sequence[str] | None = None) -> None:
    """The exact average against hands a seat (or t), log-log, one ink an arm, every seed thin and the seed mean thick."""
    arms = list(arms or [a for a in ("none", "vr_row", "vr_class", "vr_both") if a in runs])[: len(CATEGORICAL)]
    fig, ax = new_axes("Exact average by hands: plain sampling against the baselined walk, three seeds each", figsize=(8, 5))
    for ink, arm in zip(CATEGORICAL, arms, strict=False):
        curves = _arm_curves(runs, arm, x=x)
        for xs, ys in curves.values():
            ax.plot(xs, ys, color=ink, linewidth=0.8, alpha=0.45)
        common = sorted(set.intersection(*(set(xs) for xs, _ in curves.values()))) if curves else []
        if common:
            mean = [float(np.mean([ys[xs.index(v)] for xs, ys in curves.values()])) for v in common]
            ax.plot(common, mean, color=ink, linewidth=2.0, label=f"{arm} (mean of {len(curves)} seeds)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("hands per seat" if x == "hands" else "iterations", color=MUTED, fontsize=9)
    ax.set_ylabel("exploitability, chips a hand", color=MUTED, fontsize=9)
    legend(ax, loc="upper right")
    save(fig, out)

def fig_gain(comparison: Mapping, out: Path) -> None:
    """The baselined arm's relative gain over plain by mark: every seed a dot, the mean a line, the 10% bar and zero as rules."""
    marks = comparison["marks"]
    fig, ax = new_axes(f"Gain of {comparison['arm']} over {comparison['against']} by mark, three seeds and their mean", figsize=(8, 4.5))
    means = [100 * comparison["by_mark"][t]["mean_gain"] for t in marks]
    ax.axhline(0.0, color=BASELINE, linewidth=0.8)
    ax.axhline(100 * WIN_MARGIN, color=MUTED, linewidth=0.8, linestyle="--", label="the 10% bar")
    for t in marks:
        gains = comparison["by_mark"][t]["gains"]
        ax.scatter([t] * len(gains), [100 * g for g in gains.values()], s=18, color=CATEGORICAL[1], alpha=0.8, linewidths=0)
    ax.plot(marks, means, color=CATEGORICAL[1], linewidth=2.0, label="mean gain")
    ax.set_xscale("log")
    ax.set_xlabel("iteration (10,000 hands a seat each)", color=MUTED, fontsize=9)
    ax.set_ylabel("gain over plain, % of plain's exploitability", color=MUTED, fontsize=9)
    legend(ax, loc="upper left")
    save(fig, out)

def _sigma_label(name: str) -> str:
    return SIGMA_NAMES.get(name, name)

def fig_ceiling(records: Mapping[str, Mapping], out: Path) -> None:
    """Per frozen σ and stage, how much of the walk sample's variance a perfect baseline could remove (the share below the row) and how much the hand keeps."""
    names = list(records)
    fig, axes = plt.subplots(1, len(names), figsize=(3.2 * len(names) + 1, 4.6), sharey=True, squeeze=False)
    fig.patch.set_facecolor("#fcfcfb")
    for ax, name in zip(axes[0], names, strict=True):
        by_stage = records[name]["by_stage"]
        removable = [100 * by_stage[s].get("share_removable", 0.0) if by_stage[s].get("n") else 0.0 for s in STAGES]
        hand = [100 - r if by_stage[s].get("n") else 0.0 for s, r in zip(STAGES, removable, strict=True)]
        xs = np.arange(len(STAGES))
        ax.bar(xs, removable, color=CATEGORICAL[0], width=0.6, label="below the row: a baseline can reach it")
        ax.bar(xs, hand, bottom=removable, color=BASELINE, width=0.6, label="the opponent's hand: it cannot")
        for x, r in zip(xs, removable, strict=True):
            ax.text(x, min(r, 92) + 2, f"{r:.0f}%", ha="center", va="bottom", fontsize=8, color="white" if r > 20 else SECONDARY)
        weighted = records[name].get("share_removable_leak_weighted")
        ax.set_title(_sigma_label(name) + ("" if weighted is None else f"\nleak-weighted: {100 * weighted:.0f}% reachable"), fontsize=9, loc="left", color=SECONDARY)
        ax.set_xticks(xs, STAGES, fontsize=8)
        ax.set_ylim(0, 105)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    axes[0][0].set_ylabel("share of the walk sample's variance, %", color=MUTED, fontsize=9)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", fontsize=8, frameon=False, ncol=2, bbox_to_anchor=(0.99, 0.97))
    fig.suptitle("Where a walk sample's noise sits: the ceiling a scalar baseline can reach, by stage", x=0.01, y=0.99, ha="left", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save(fig, out)

def fig_schemes(records: Mapping[str, Mapping], out: Path) -> None:
    """Per frozen σ and stage, the share of the below-row spread each bucket scheme leaves behind (0 the oracle, 100 no baseline).

    Three schemes take the three categorical inks; a fourth (`hero`) is the
    neutral hatched bar, a different encoding rather than a fourth colour.
    """
    names = list(records)
    present = [s for s in SCHEME_ORDER if any(s in v.get("residual_share", {}) for r in records.values() for v in r["by_stage"].values())]
    fig, axes = plt.subplots(1, len(names), figsize=(3.6 * len(names) + 1, 4.8), sharey=True, squeeze=False)
    fig.patch.set_facecolor("#fcfcfb")
    width = 0.8 / max(len(present), 1)
    for ax, name in zip(axes[0], names, strict=True):
        by_stage = records[name]["by_stage"]
        xs = np.arange(len(STAGES))
        for k, scheme in enumerate(present):
            shares = [100 * by_stage[s]["residual_share"].get(scheme, float("nan")) if "residual_share" in by_stage[s] else float("nan") for s in STAGES]
            style = {"color": CATEGORICAL[k]} if k < len(CATEGORICAL) else {"color": BASELINE, "hatch": "//", "edgecolor": SECONDARY, "linewidth": 0}
            ax.bar(xs + (k - (len(present) - 1) / 2) * width, shares, width=width - 0.03, label=scheme, **style)
        ax.axhline(100.0, color=SECONDARY, linewidth=0.8, linestyle="--")
        weighted = records[name].get("residual_share_leak_weighted", {})
        note = " · ".join(f"{100 * weighted[s]:.0f}%" for s in present if weighted.get(s) is not None)
        # The legend above gives the schemes' order, so the numbers stand alone.
        ax.set_title(_sigma_label(name) + f"\nleak-weighted residual: {note}", fontsize=8, loc="left", color=SECONDARY)
        ax.set_xticks(xs, STAGES, fontsize=8)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    axes[0][0].set_ylabel("residual share of the below-row spread, %", color=MUTED, fontsize=9)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", fontsize=8, frameon=False, ncol=len(present), bbox_to_anchor=(0.99, 0.97))
    fig.suptitle("What each bucket scheme leaves of the removable noise, by stage (100 = no baseline, 0 = the oracle)", x=0.01, y=0.99, ha="left", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save(fig, out)

def fig_labels(records: Sequence[Mapping], out: Path) -> None:
    """The label study: each seed's refit grade on the plain and the baselined memory, at the whole memory and a quarter of it."""
    fig, ax = new_axes("Refit on the memory at the mark: plain against baselined labels, whole memory and a quarter", figsize=(8, 4.5))
    shares = sorted({r["share"] for rec in records for arm in rec["refits"].values() for r in arm})
    xs = np.arange(len(shares))
    width = 0.35
    for k, (ink, arm) in enumerate(zip(CATEGORICAL, ("none", "vr"), strict=True)):
        values = {share: [r["exploitability"] for rec in records for r in rec["refits"].get(arm, []) if r["share"] == share] for share in shares}
        means = [float(np.mean(values[s])) if values[s] else float("nan") for s in shares]
        ax.bar(xs + (k - 0.5) * width, means, width=width - 0.03, color=ink, label=f"{arm} (mean of {len(records)} seeds)")
        for x, s in zip(xs, shares, strict=True):
            ax.scatter([x + (k - 0.5) * width] * len(values[s]), values[s], s=14, color=SECONDARY, linewidths=0, zorder=3)
    ax.set_xticks(xs, [f"{100 * s:.0f}% of the memory" for s in shares], fontsize=9)
    ax.set_ylabel("current iterate's exploitability after one refit, chips a hand", color=MUTED, fontsize=9)
    legend(ax, loc="upper right")
    save(fig, out)

# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

def _load_named(paths: Sequence[Path]) -> dict[str, dict]:
    """Records keyed by their file stem's tail (`ceiling-t10-100k-hands` → `t10-100k-hands`)."""
    return {path.stem.split("-", 1)[1] if "-" in path.stem else path.stem: json.loads(path.read_text()) for path in paths}

def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arm", default="vr_row")
    parser.add_argument("--grades", type=Path, nargs="+", required=True, help="grade directories, the race's plain seeds first")
    parser.add_argument("--ceiling", type=Path, nargs="*", default=[])
    parser.add_argument("--schemes", type=Path, nargs="*", default=[])
    parser.add_argument("--labels", type=Path, nargs="*", default=[])
    parser.add_argument("--clock-scale", type=float, default=None, help="plain seconds an iteration ÷ the arm's, measured apart; else read from the marks")
    parser.add_argument("--primary", type=int, default=None, help="the pre-registered primary mark; else the last mark both arms reach")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    runs = read_runs(*args.grades)
    comparison = compare(runs, arm=args.arm, clock_scale=args.clock_scale, primary_t=args.primary)
    (args.out / f"verdict-{args.arm}.json").write_text(json.dumps(comparison, indent=2, default=float) + "\n")
    fig_curves(runs, args.out / "curves.png", x="hands")
    if comparison["marks"]:
        fig_gain(comparison, args.out / f"gain-{args.arm}.png")
    if args.ceiling:
        fig_ceiling(_load_named(args.ceiling), args.out / "ceiling.png")
    if args.schemes:
        fig_schemes(_load_named(args.schemes), args.out / "schemes.png")
    if args.labels:
        fig_labels([json.loads(p.read_text()) for p in args.labels], args.out / "labels.png")
    primary = comparison["primary"]
    if primary.get("status") == "complete":
        print(f"{args.arm} vs none at t = {primary['t']}: mean gain {100 * primary['mean_gain']:.1f}%, lower in {primary['lower_pairs']} of {len(primary['seeds'])} pairs, wins = {primary['wins']}")
        for t in comparison["marks"]:
            r = comparison["by_mark"][t]
            print(f"  t = {t:>3}: gains " + ", ".join(f"{100 * g:+.1f}%" for g in r["gains"].values()) + f"; mean {100 * r['mean_gain']:+.1f}%")
        clock = comparison["equal_clock"]
        if clock.get("status") == "complete":
            print(f"equal clock (scale {clock['scale']:.3f}, t_equal {clock['t_equal']:.1f}): mean gain {100 * clock['mean_gain']:+.1f}%, wins = {clock['wins']}")
    else:
        print(f"{args.arm}: {primary.get('status')} — {primary.get('reason', 'no mark with three seeds on both sides')}")
    print(f"wrote {args.out.resolve()}")

if __name__ == "__main__":
    main()
