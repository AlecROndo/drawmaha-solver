"""The variance check the race reads before its verdict: one range-summed play-out against the walk's samples, row by row.

    uv run python scripts/deepcfr/targeting_variance.py runs/targeting/table-line-s0 --mark 200 \\
        --out figures/rung4/targeting/variance-table-line-s0.json --figure figures/rung4/targeting/variance.png

**What is being measured, and why.** The boost (`deepcfr.boost`) is unbiased
by construction: at a targeted infoset it banks, in expectation, the same
weight and the same regret plain sampling would. It helps only where it is
QUIETER. Plain sampling banks about K · p rows there an iteration (K walks a
seat, p the chance one walk arrives), each one play-out with one dealt
opponent hand, variance σ_w², so their sum at the walk's weight has
variance K · p · σ_w² and the mean the fit sees has variance σ_w² / (K · p).
The boost banks one row at weight K · p whose play-out sums the opponent's
whole range (`Sampling()`: one second board card, one replacement a throw,
one opponent line, every opponent hand weighted), variance σ_b². So the
targeted infoset is quieter exactly when

    σ_b² < σ_w² / (K · p),    the ratio  σ_b² / (σ_w² / (K · p)) < 1,

and the race must know where that holds to tell "the boost helps" from
"the boost is merely unbiased" (#94's body asks for this). The ratio, not
the difference: it is K · p that decides — a busy row has many walk
samples to average and one range-summed play-out cannot beat them, a rare
row has one or none.

**Why both variances come from the boost oracle, at the mark's σ.** σ_w²
could be read off the walk's own rows in the memory, but those were drawn
across iterations under different σ and carry the regret's drift, and at a
rare row there are too few of them. `Sampling(opponent_range=1)` is the
walk's own sample at a row — one dealt opponent hand, one board card, one
replacement a throw, one opponent line — so M play-outs under it at the
mark's σ give σ_w² with no drift, and M under `Sampling()` give σ_b² under
the same σ; `BoostTargets.targets` draws play-out m from the row's own
stream at `seed + m`, independent of the others under the same sampling
(the two samplings reuse the seeds, which does not touch two variances
read separately). p is the exact arrival the same call returns, not a
count from the memory. The variance is read at the column of largest
|mean| of the range play-outs, the action the row's regret is about; the
column is picked from the same draws σ_b² is then read from, a selection
on the mean and not on the variance, and it is one column, so "quieter"
is a claim about the action that matters at the row, not every action. A
row the walk cannot reach (arrival 0) is left out.

**What the ratio leaves out, and in which direction.** K · p is the walk's
expected number of arrivals; the count is Binomial(K, p), so plain
sampling's mean carries the count's own variance on top of σ_w² / (K · p),
and at K · p ≲ 1 some iterations bank nothing at the row at all. The ratio
ignores that term, so it understates the boost's advantage where the row
is rarest — the conservative direction. M = 16 play-outs a row (the
pre-registration's figure) makes each row's two variances noisy; the
per-stage median and the share under 1 are robust to that, the geometric
mean less so. A row whose M play-outs under one sampling all agree reads a
zero variance — sampling's reading at that M, not a proof the row is
settled: at a low-entropy row the walk's one dealt hand can agree across
16 draws by chance — and a zero is kept, never dropped, because each is
one side's best case: σ_b² = 0 with σ_w² > 0 is the boost's (ratio 0),
σ_w² = 0 with σ_b² > 0 is the walk's (ratio ∞, the walk's samples agree
and the boost's do not; a chance zero here pulls the share under 1 down,
against the boost), and both zero is a tie (ratio 1, neither quieter).
All three count in n, the median and the share under 1; none has a log
for the geometric mean, which is over the rows with both variances
positive; and each kind is counted per stage (`zero_sigma_b2`,
`zero_sigma_w2`, and the ties as `zero_both`, which sit in all three
counts). Only a row the walk cannot reach (arrival 0) is left out.

**What is written.** Per sampled row: the seat, the stage, the arrival,
σ_b², σ_w², K · p and the ratio (None in the file where the row is
unreached or the ratio is ∞, JSON having no ∞: the arrival and σ_w² tell
the two apart); per stage: the count, the median ratio (None when there
is no row and when the median is ∞), the share of rows under 1, the
geometric mean of σ_b² / σ_w² over the rows with both variances positive
and how many read σ_b² = 0, σ_w² = 0, or both; and the
figure, σ_b² against σ_w² / (K · p) on log axes with the diagonal, one ink
a stage. The rows are the mark's own targets (`TargetSet.rows_for` at the
mark's iteration), up to `--per-stage` of each stage, so the check reads
the rows the arm actually boosted.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.targeting import TargetSet, row_offsets
from drawmaha_solver.deepcfr.train import MARKS, NetLearner, load_run, mark_name, saved_config
from drawmaha_solver.minidrawmaha.rules.enumeration import public_decision_points
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import BoostTargets, Sampling
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.plotting import CATEGORICAL, MUTED, legend, new_axes

STAGES = ("round 1", "draw", "round 2")
# The walk's own sample at a row: one dealt opponent hand instead of the range.
WALK_SAMPLE = Sampling(opponent_range=1)
RANGE_SAMPLE = Sampling()

# ---------------------------------------------------------------------------
# The measurement
# ---------------------------------------------------------------------------

def ratios(
    exact: BoostTargets,
    sigma,
    *,
    seat: int,
    rows: np.ndarray,
    walks: int,
    playouts: int,
    seed: int,
    t: int,
) -> dict[str, np.ndarray]:
    """Per row of `rows` (seat `seat`'s, under `sigma`): `arrival`, `sigma_b2`, `sigma_w2`, `kp` and `ratio`, with `reached` marking rows of positive arrival.

    `playouts` play-outs under `RANGE_SAMPLE` and under `WALK_SAMPLE`, play-out
    m drawn at `seed + m`; both variances at the column of the largest |mean|
    of the range play-outs; `kp` is `walks` × arrival and `ratio`
    σ_b² / (σ_w² / kp): NaN where the row is unreached, ∞ where the walk's
    M samples all agree (σ_w² reads 0) and the boost's do not, 1 where both
    read zero (a tie), so a row that reads settled is never dropped.
    """
    rows = np.asarray(rows, dtype=np.int64)
    if playouts < 2:
        raise ValueError(f"playouts must be at least 2 to read a variance, got {playouts}")
    range_draws = np.stack([exact.targets(sigma, seat=seat, rows=rows, sampling=RANGE_SAMPLE, seed=seed + m, t=t)[0] for m in range(playouts)])
    walk_draws = np.stack([exact.targets(sigma, seat=seat, rows=rows, sampling=WALK_SAMPLE, seed=seed + m, t=t)[0] for m in range(playouts)])
    arrival = np.asarray(exact.targets(sigma, seat=seat, rows=rows, sampling=RANGE_SAMPLE, seed=seed, t=t)[1], dtype=np.float64)
    mean = range_draws.mean(axis=0)  # (n, TARGET_WIDTH)
    column = np.argmax(np.abs(mean), axis=1)
    pick = (slice(None), np.arange(rows.size), column)
    sigma_b2 = range_draws[pick].var(axis=0, ddof=1)
    sigma_w2 = walk_draws[pick].var(axis=0, ddof=1)
    kp = float(walks) * arrival
    with np.errstate(divide="ignore", invalid="ignore"):
        settled = np.where(sigma_b2 > 0, np.inf, 1.0)  # the walk settles the row: the boost loses, or ties when it does too
        ratio = np.where(arrival > 0, np.where(sigma_w2 > 0, sigma_b2 / (sigma_w2 / kp), settled), np.nan)
    return {
        "rows": rows,
        "arrival": arrival,
        "sigma_b2": sigma_b2,
        "sigma_w2": sigma_w2,
        "kp": kp,
        "ratio": ratio,
        "reached": arrival > 0,
    }

def stage_of_rows(rows: np.ndarray) -> np.ndarray:
    """Each row's stage name, from its public point."""
    offsets = row_offsets()
    stage = np.array(
        ["round 2" if p.board_cards == 2 else "draw" if p.is_draw_decision else "round 1" for p in public_decision_points(POT_LIMIT_26)]
    )
    return stage[np.searchsorted(offsets, np.asarray(rows), side="right") - 1]

def sample_rows(targets: TargetSet, *, t: int, seat: int, seed: int, per_stage: int) -> np.ndarray:
    """Up to `per_stage` of each stage among the rows `seat` boosts at iteration t, in row order."""
    drawn = targets.rows_for(t, seat, seed)
    stage = stage_of_rows(drawn)
    keep = np.concatenate([np.flatnonzero(stage == name)[:per_stage] for name in STAGES]) if drawn.size else np.zeros(0, np.int64)
    return drawn[np.sort(keep)]

def summary(stage: np.ndarray, measured: dict[str, np.ndarray]) -> dict:
    """Per stage over the reached rows: n, the median ratio, the share under 1, the geometric mean of σ_b² / σ_w² over the rows with both variances positive, and the counts with σ_b² = 0, with σ_w² = 0, and with both.

    A zero variance is a row whose M play-outs under one sampling all
    agree (sampling's reading at that M, not a proof), and each kind is
    one side's best case, so neither is dropped: σ_b² = 0 reads ratio 0
    (the boost's), σ_w² = 0 reads ∞ (the walk's), both read 1 (a tie). All
    are in n, the median and the share; none has a log, so the geometric
    mean is over the rows with both positive. `zero_sigma_b2` and
    `zero_sigma_w2` count them and a tie is in both, so `zero_both` says
    how many: the rows settled by either sampling are the two counts less
    the ties. `median_ratio` is None when n is 0 and also when the median
    is ∞ (more than half the stage's rows read settled by the walk); n
    tells the two apart, and `main` prints the second as ∞.
    """
    out = {}
    ratio = measured["ratio"]
    reached = measured["reached"] & ~np.isnan(ratio)  # ∞ stays: the walk settled the row and the boost did not
    for name in STAGES:
        at = reached & (stage == name)
        n = int(at.sum())
        if n == 0:
            out[name] = {
                "n": 0, "median_ratio": None, "share_under_one": None, "geomean_b2_over_w2": None,
                "zero_sigma_b2": 0, "zero_sigma_w2": 0, "zero_both": 0,
            }
            continue
        positive = at & (measured["sigma_b2"] > 0) & (measured["sigma_w2"] > 0)
        b2w2 = measured["sigma_b2"][positive] / measured["sigma_w2"][positive]
        median = float(np.median(ratio[at]))
        out[name] = {
            "n": n,
            "median_ratio": median if np.isfinite(median) else None,
            "share_under_one": float(np.mean(ratio[at] < 1.0)),
            "geomean_b2_over_w2": float(np.exp(np.mean(np.log(b2w2)))) if b2w2.size else None,
            "zero_sigma_b2": int((at & (measured["sigma_b2"] == 0)).sum()),
            "zero_sigma_w2": int((at & (measured["sigma_w2"] == 0)).sum()),
            "zero_both": int((at & (measured["sigma_b2"] == 0) & (measured["sigma_w2"] == 0)).sum()),
        }
    return out

# ---------------------------------------------------------------------------
# A mark of a run
# ---------------------------------------------------------------------------

def learner_for(config, *, tier: str):
    """The learner that loads the mark's models: the table bank or the net, by the run's tier."""
    return TableLearner(capacity=config.capacity) if tier == "table" else NetLearner(config)

def measure_mark(
    run_dir: Path,
    t: int,
    *,
    tier: str,
    per_stage: int,
    playouts: int,
    exact: BoostTargets | None = None,
    seed_offset: int = 1_000,
) -> dict:
    """The check at mark t of `run_dir`: the mark's own targets under the mark's σ, both seats, as a record for the file.

    The mark's models are written into a whole-game table (the σ the walks
    read there), its saved target set drawn at t for each seat, and
    `ratios` measured with play-out seeds offset by `seed_offset` from the
    run's seed so no play-out repeats one the run banked.
    """
    mark = Path(run_dir) / MARKS / mark_name(t)
    config = saved_config(mark)
    if config.target is None:
        raise ValueError(f"{run_dir} has no aim: the variance check reads a boosted run's targets")
    run = load_run(mark, learner=learner_for(config, tier=tier))
    if run.targets is None:
        raise ValueError(f"{mark} holds no target set")
    exact = exact or BoostTargets.build()
    table = PackedTable.whole_game(POT_LIMIT_26)
    learner_for(config, tier=tier).write(table, tuple(run.nets))
    sigma = exact.sigma(table)
    rows_out, seats_out, stages_out = [], [], []
    columns = {name: [] for name in ("arrival", "sigma_b2", "sigma_w2", "kp", "ratio", "reached")}
    for seat in (0, 1):
        rows = sample_rows(run.targets, t=t, seat=seat, seed=config.seed, per_stage=per_stage)
        if rows.size == 0:
            continue
        measured = ratios(exact, sigma, seat=seat, rows=rows, walks=config.walks, playouts=playouts, seed=config.seed + seed_offset, t=t)
        rows_out.append(rows)
        seats_out.append(np.full(rows.size, seat))
        stages_out.append(stage_of_rows(rows))
        for name in columns:
            columns[name].append(measured[name])
    rows_all = np.concatenate(rows_out) if rows_out else np.zeros(0, np.int64)
    stage_all = np.concatenate(stages_out) if stages_out else np.zeros(0, dtype="<U7")
    measured_all = {name: np.concatenate(parts) if parts else np.zeros(0) for name, parts in columns.items()}
    return {
        "run": Path(run_dir).name,
        "mark": t,
        "walks": config.walks,
        "playouts": playouts,
        "per_stage": per_stage,
        "spec": {"granularity": config.target.granularity, "budget": config.target.budget, "round_two_only": config.target.round_two_only},
        "rows": [
            {
                "row": int(r), "seat": int(s), "stage": str(stage),
                "arrival": float(measured_all["arrival"][i]), "kp": float(measured_all["kp"][i]),
                "sigma_b2": float(measured_all["sigma_b2"][i]), "sigma_w2": float(measured_all["sigma_w2"][i]),
                # None where the row is unreached or the ratio is ∞ (JSON has no ∞); σ_w² = 0 says which.
                "ratio": None if not np.isfinite(measured_all["ratio"][i]) else float(measured_all["ratio"][i]),
            }
            for i, (r, s, stage) in enumerate(zip(rows_all, np.concatenate(seats_out) if seats_out else [], stage_all, strict=True))
        ],
        "by_stage": summary(stage_all, measured_all),
    }

# ---------------------------------------------------------------------------
# The figure
# ---------------------------------------------------------------------------

def off_axis_note(rows: Sequence[dict]) -> str | None:
    """The corner note of `fig_ratio`: the reached rows off the log axis by what they read — the walk's samples settled (ratio ∞), the boost's (ratio 0), a tie (ratio 1) — or None when none is.

    A tie has both variances at zero, so it is taken out of the walk's and
    the boost's counts and named on its own; the title's counts name the
    variances and keep the tie in both.
    """
    both = sum(row["sigma_b2"] == 0 and row["sigma_w2"] == 0 for row in rows)
    walk = sum(row["sigma_w2"] == 0 for row in rows) - both
    boost = sum(row["sigma_b2"] == 0 for row in rows) - both
    if not (walk or boost or both):
        return None
    return f"off the axis — the walk's samples settled {walk} (ratio ∞), the boost's {boost} (ratio 0), ties {both} (ratio 1)"

def fig_ratio(record: dict, out: Path) -> None:
    """σ_b² against σ_w² / (K · p), log-log, one ink a stage, the diagonal where the boosted row is as noisy as the walk's.

    A row either sampling reads as settled (σ_b² = 0 or σ_w² = 0) has no
    place on a log axis; such rows are counted in the title by variance,
    named in the panel's lower-left corner by what they read
    (`off_axis_note`, ties on their own) so a sparse panel explains
    itself, and not drawn; a row the walk settles, or a tie, counts as not
    quieter.
    """
    measured = [row for row in record["rows"] if row["arrival"] > 0]
    under = sum(row["ratio"] is not None and row["ratio"] < 1 for row in measured)
    rows = [row for row in measured if row["sigma_b2"] > 0 and row["sigma_w2"] > 0]
    zero_b2 = sum(row["sigma_b2"] == 0 for row in measured)
    zero_w2 = sum(row["sigma_w2"] == 0 for row in measured)
    title = f"{record['run']} at t = {record['mark']}: {under} of {len(measured)} boosted rows are quieter than the walk's samples"
    if zero_b2 or zero_w2:
        title += f" ({zero_b2} with σ_b² = 0 and {zero_w2} with σ_w² = 0, off the axis)"
    fig, ax = new_axes(title, figsize=(7, 6))
    lo, hi = math.inf, 0.0
    for ink, name in zip(CATEGORICAL, STAGES, strict=True):
        pts = [(r["sigma_w2"] / r["kp"], r["sigma_b2"]) for r in rows if r["stage"] == name]
        if not pts:
            continue
        x, y = zip(*pts, strict=True)
        ax.scatter(x, y, s=14, color=ink, alpha=0.8, label=f"{name} ({len(pts)})", linewidths=0)
        lo, hi = min(lo, min(x), min(y)), max(hi, max(x), max(y))
    if rows:
        ax.plot([lo, hi], [lo, hi], color=MUTED, linewidth=0.8, linestyle="--", label="σ_b² = σ_w² / (K · p)")
    note = off_axis_note(measured)
    if note:
        ax.text(0.02, 0.02, note, transform=ax.transAxes, color=MUTED, fontsize=8, ha="left", va="bottom")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("σ_w² / (K · p): the variance of the walk's mean at the row", color=MUTED, fontsize=9)
    ax.set_ylabel("σ_b²: the variance of one range-summed play-out", color=MUTED, fontsize=9)
    legend(ax, loc="upper left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)

# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_dir", type=Path, help="a boosted run's directory, `<tier>-<arm>-s<seed>`")
    parser.add_argument("--mark", type=int, default=200)
    parser.add_argument("--tier", choices=("table", "net"), default=None, help="defaults to the run directory's first word")
    parser.add_argument("--per-stage", type=int, default=60, help="rows measured per stage per seat")
    parser.add_argument("--playouts", type=int, default=16, help="play-outs per row under each sampling")
    parser.add_argument("--out", type=Path, required=True, help="the record, .json")
    parser.add_argument("--figure", type=Path, default=None, help="the scatter, .png")
    args = parser.parse_args(argv)
    tier = args.tier or args.run_dir.name.split("-")[0]
    if tier not in ("table", "net"):
        parser.error(f"cannot read the tier from {args.run_dir.name!r}; pass --tier")
    record = measure_mark(args.run_dir, args.mark, tier=tier, per_stage=args.per_stage, playouts=args.playouts)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    print(f"{record['playouts']} play-outs a row under each sampling, up to {record['per_stage']} rows a stage a seat")
    for name, stat in record["by_stage"].items():
        if stat["n"]:
            zeros = (f", {stat['zero_sigma_b2']} with σ_b² = 0" if stat["zero_sigma_b2"] else "") + (
                f", {stat['zero_sigma_w2']} with σ_w² = 0" if stat["zero_sigma_w2"] else ""
            )
            median = "∞" if stat["median_ratio"] is None else f"{stat['median_ratio']:.3g}"
            print(f"{name:>8}: {stat['n']:>4} rows, median ratio {median}, {100 * stat['share_under_one']:.0f}% under 1{zeros}")
    print(f"wrote {args.out.resolve()}")
    if args.figure is not None:
        fig_ratio(record, args.figure)
        print(f"wrote {args.figure.resolve()}")

if __name__ == "__main__":
    main()
