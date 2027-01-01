"""The VR ceiling: how much of a walk sample's noise sits BELOW the row, where a baseline can reach it.

    nice -n 10 uv run python scripts/minidrawmaha/vr_ceiling.py \\
        --sigma lcfr:/path/to/iter-002000000.npz --leak /path/to/table-none-s0.json \\
        --out figures/rung3/vr/ceiling-lcfr-2m.json
    nice -n 10 uv run python scripts/minidrawmaha/vr_ceiling.py \\
        --sigma mark:/path/to/runs/pcs/table-none-s0:10 --leak ... --out figures/rung3/vr/ceiling-t10.json

**What is measured, and why.** A VR-MCCFR baseline (Schmid et al. 2019)
corrects the walk's two sampled returns — the chance branch and the
opponent's branch — and so can remove only the noise that is SAMPLED BELOW
the traverser's row: the second board card, both seats' replacements, the
opponent's actions. The opponent's hand is dealt above every row and stays.
So before any baseline is built, this script asks how much of a walk
sample's variance a perfect baseline could remove at all, by stage, under a
frozen strategy. The boost engine (`boost_target.BoostTargets`) already
isolates every source: `Sampling(opponent_range=1)` is the walk's own sample
at a row (one dealt opponent hand, one board card, one replacement a throw,
one opponent line), and `HAND_ONLY` — one dealt hand with everything below
enumerated — is the conditional mean given the hand, whose spread across
hands is the part no scalar baseline can touch. By the law of total variance

    Var(r) = Var_h E[r | h] + E_h Var(r | h),     removable = Var(r) − Var_h E[r | h],

the first term read from `HAND_ONLY` play-outs and the whole from `WALK`
play-outs, both at the same σ and the same rows. Each other `Sampling` in
`SOURCES` samples the hand and ONE source below with the rest enumerated, so
its variance less the hand's is that source's own share (the sources are not
independent, so the shares need not add to the removable part exactly).

**Which rows.** The walk's own: `visited_rows` runs plain walks under σ and
keeps every traverser row they bank, so a row is drawn in proportion to how
often the walk arrives there, and `per_stage` distinct rows a stage a seat
are measured. The variance at a row is summed over its legal columns
(`spread`), the spread of the whole regret vector, so no column is picked.
Stages are weighted by where the leak lives (`--leak`, the exact column's
leak by stage at the last mark of a race grade file) into one number, the
leak-weighted removable share: the most a perfect baseline could cut from
the per-sample noise the solve pays for.

Cost: a `HAND_ONLY` play-out enumerates everything below the row, about
0.5–0.75 s at a round-1 row, 0.2 s at a draw row and 2 ms in round 2, so
40 rows a stage a seat at 16 play-outs under six samplings is about 45
minutes a σ on this Mac.

**The bucket schemes, measured** (`--schemes row,class,both`). A practical
baseline (`baseline.py`) keys its values by a bucket, not by the full
history, so it removes less than the ceiling. How much less is read with
the walk itself: under the same frozen σ a store is warmed for
`--warm-walks` plain walks a seat (its values move, the regrets never do),
then `--deals` root deals are each re-walked `--rewalks` times on fresh
streams, with no baseline and with each scheme. One deal fixes both hands,
so the spread of a row's banked regret across its re-walks is exactly the
below-row part — the same quantity the engine reads as `total − hand`, now
from the walk — and the scheme's spread over the plain spread, pooled by
stage, is the share it leaves behind: 0 is the oracle, 1 is no baseline.
A baseline reads but never consumes the random stream, so every re-walk
visits the same rows with or without one and the two spreads align row
for row.

    nice -n 10 uv run python scripts/minidrawmaha/vr_ceiling.py --sigma mark:... --leak ... \
        --schemes row,class,both --out figures/rung3/vr/schemes-t10.json
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.train import MARKS, mark_name, saved_config
from drawmaha_solver.minidrawmaha.rules.game import Dealer, random_deal
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.baseline import new_baseline
from drawmaha_solver.minidrawmaha.solver.boost_target import BoostTargets, Sampling
from drawmaha_solver.minidrawmaha.solver.lockstep import load_lockstep, read_lockstep, walk
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.vr_measure import (  # noqa: F401 — re-exported for the tests and the report
    HAND_ONLY,
    SOURCES,
    STAGES,
    WALK,
    rewalk_spread,
    spread,
    stage_of_rows,
    warm_baseline,
)

# ---------------------------------------------------------------------------
# The measurement
# ---------------------------------------------------------------------------

def decompose(
    exact: BoostTargets, sigma, *, seat: int, rows: np.ndarray, playouts: int, seed: int, t: int = 1
) -> dict[str, object]:
    """Per row of `rows` (seat `seat`'s, under `sigma`): the walk sample's variance, the hand's part, and what sits below.

    Returns `rows`, `arrival` (expected visits a walk, exact), `total`
    (`WALK` play-outs' spread, chips²), `hand` (`HAND_ONLY`'s), `removable`
    (their difference, what a perfect baseline could cut) and `sources`
    (each `SOURCES` sampling's raw spread). Play-out m of every sampling draws
    from the row's own stream at `seed + m`.
    """
    rows = np.asarray(rows, dtype=np.int64)
    if playouts < 2:
        raise ValueError(f"playouts must be at least 2 to read a variance, got {playouts}")

    def draws(sampling: Sampling) -> np.ndarray:
        return np.stack(
            [exact.targets(sigma, seat=seat, rows=rows, sampling=sampling, seed=seed + m, t=t)[0] for m in range(playouts)]
        )

    arrival = np.asarray(exact.targets(sigma, seat=seat, rows=rows, sampling=WALK, seed=seed, t=t)[1], dtype=np.float64)
    total = spread(draws(WALK))
    hand = spread(draws(HAND_ONLY))
    return {
        "rows": rows,
        "arrival": arrival,
        "total": total,
        "hand": hand,
        "removable": total - hand,
        "sources": {name: spread(draws(sampling)) for name, sampling in SOURCES.items()},
    }

def visited_rows(table: PackedTable, *, seed: int, walks: int, seat: int, t: int = 1) -> np.ndarray:
    """The traverser rows that `walks` plain lockstep walks of `seat` bank under the table's σ, one entry per visit.

    Walk k draws from `lockstep.stream(seed, t, seat, k)` and deals with
    `random_deal`, so the rows come in proportion to the walk's own arrival
    at them: the distribution the ceiling is read under.
    """
    rows = []
    for k in range(walks):
        recorded = walk(table, Dealer(POT_LIMIT_26), seed, t, seat, k, ())
        rows.extend(slot[0] for _, slot, _ in recorded.regret)
    return np.asarray(rows, dtype=np.int64)

def sample_rows(visited: np.ndarray, *, per_stage: int, rng: np.random.Generator) -> np.ndarray:
    """Up to `per_stage` distinct rows a stage, drawn from the visit list so a row's chance is its arrival, in row order."""
    stage = stage_of_rows(visited)
    kept = []
    for name in STAGES:
        pool = visited[stage == name]
        if pool.size == 0:
            continue
        # Drawn from the visit list, so a busy row is more likely; a row visited
        # twice is kept once, and the first `per_stage` of a shuffle are measured.
        drawn = np.unique(rng.choice(pool, size=min(pool.size, 4 * per_stage), replace=False))
        kept.append(rng.permutation(drawn)[:per_stage])
    return np.sort(np.concatenate(kept)) if kept else np.zeros(0, np.int64)

def summary(stage: np.ndarray, measured: Mapping[str, object], leak_by_stage: Mapping[str, float]) -> dict:
    """Per stage over the rows with a positive total: how much of the walk's noise a baseline could remove, and one leak-weighted number.

    `share_removable` is the pooled ratio Σ removable / Σ total over the
    stage's rows (the per-row median is beside it); each source's share is
    Σ max(source − hand, 0) / Σ total. `share_removable_leak_weighted` is
    Σ_s leak_s · share_s / Σ_s leak_s over the stages with rows, `leak_by_stage`
    in chips a hand from the exact grader: the most a perfect baseline could
    cut from the noise the solve pays for.
    """
    total = np.asarray(measured["total"], dtype=np.float64)
    hand = np.asarray(measured["hand"], dtype=np.float64)
    removable = np.asarray(measured["removable"], dtype=np.float64)
    sources = {name: np.asarray(v, dtype=np.float64) for name, v in measured["sources"].items()}
    by_stage: dict[str, dict] = {}
    for name in STAGES:
        at = (stage == name) & (total > 0)
        n = int(at.sum())
        if n == 0:
            by_stage[name] = {"n": 0}
            continue
        with np.errstate(invalid="ignore", divide="ignore"):
            per_row = removable[at] / total[at]
        by_stage[name] = {
            "n": n,
            "mean_total": float(total[at].mean()),
            "mean_hand": float(hand[at].mean()),
            "mean_removable": float(removable[at].mean()),
            "share_removable": float(removable[at].sum() / total[at].sum()),
            "median_share_removable": float(np.median(per_row)),
            "source_shares": {
                source: float(np.maximum(v[at] - hand[at], 0.0).sum() / total[at].sum()) for source, v in sources.items()
            },
        }
    weighted = [(float(leak_by_stage.get(name, 0.0)), by_stage[name]["share_removable"]) for name in STAGES if by_stage[name]["n"]]
    weight = sum(w for w, _ in weighted)
    return {
        "by_stage": by_stage,
        "leak_by_stage": {name: float(leak_by_stage.get(name, 0.0)) for name in STAGES},
        "share_removable_leak_weighted": (sum(w * s for w, s in weighted) / weight) if weight > 0 else None,
    }

# ---------------------------------------------------------------------------
# The bucket schemes, by re-walking one deal
# ---------------------------------------------------------------------------

def scheme_study(
    table: PackedTable,
    *,
    schemes: Sequence[str],
    seed: int,
    warm_walks: int,
    deals: int,
    rewalks: int,
    leak_by_stage: Mapping[str, float],
    alpha: float | None = 0.5,
    log=print,
) -> dict:
    """Each scheme's residual share of the below-row spread, by stage, against the plain re-walk spread of the same deals.

    `alpha` is the store's update (Schmid's decay, or None for the running
    mean). Per scheme: a zero store warmed for `warm_walks` walks a seat, then
    every one of `deals` root deals (seat 0 and seat 1 traversing) re-walked
    `rewalks` times plain and with the store. Returns per stage the matched
    row count, the pooled plain and scheme spreads and `residual_share` =
    Σ scheme / Σ plain, plus the leak-weighted residual over the stages with
    rows, as `summary` weights.
    """
    stores = {}
    for name in schemes:
        tick = time.perf_counter()
        store = new_baseline(name, table, alpha=alpha)
        warm_baseline(table, store, seed=seed + 7, walks=warm_walks)
        stores[name] = store
        log(f"warmed {name!r} over {warm_walks} walks a seat in {time.perf_counter() - tick:.0f} s")
    plain_sum = {stage: 0.0 for stage in STAGES}
    counts = {stage: 0 for stage in STAGES}
    scheme_sum = {name: {stage: 0.0 for stage in STAGES} for name in schemes}
    tick = time.perf_counter()
    for d in range(deals):
        root = random_deal(np.random.default_rng([seed, d]), POT_LIMIT_26)
        for seat in (0, 1):
            rows, plain = rewalk_spread(table, root, seat=seat, seed=seed + 11 + d, rewalks=rewalks, baseline=None)
            stage = stage_of_rows(rows)
            for name, store in stores.items():
                same_rows, corrected = rewalk_spread(table, root, seat=seat, seed=seed + 11 + d, rewalks=rewalks, baseline=store)
                if not np.array_equal(same_rows, rows):
                    raise AssertionError("a baseline must not change which rows a re-walk visits")
                for s in STAGES:
                    scheme_sum[name][s] += float(corrected[stage == s].sum())
            for s in STAGES:
                plain_sum[s] += float(plain[stage == s].sum())
                counts[s] += int((stage == s).sum())
    log(f"{deals} deals × {rewalks} re-walks × {1 + len(schemes)} variants in {time.perf_counter() - tick:.0f} s")
    by_stage = {}
    for s in STAGES:
        if counts[s] == 0 or plain_sum[s] <= 0.0:
            by_stage[s] = {"n": counts[s]}
            continue
        by_stage[s] = {
            "n": counts[s],
            "mean_plain": plain_sum[s] / counts[s],
            "residual_share": {name: scheme_sum[name][s] / plain_sum[s] for name in schemes},
        }
    weighted = {}
    for name in schemes:
        pairs = [(float(leak_by_stage.get(s, 0.0)), by_stage[s]["residual_share"][name]) for s in STAGES if "residual_share" in by_stage[s]]
        weight = sum(w for w, _ in pairs)
        weighted[name] = (sum(w * r for w, r in pairs) / weight) if weight > 0 else None
    return {
        "alpha": alpha, "warm_walks": warm_walks, "deals": deals, "rewalks": rewalks,
        "by_stage": by_stage, "residual_share_leak_weighted": weighted,
    }

# ---------------------------------------------------------------------------
# A frozen σ
# ---------------------------------------------------------------------------

def load_table(spec: str) -> tuple[PackedTable, dict]:
    """A whole-game packed table holding the regrets a walk reads σ from, named by `spec`, and a record of where it came from.

    `lcfr:<checkpoint.npz>` pours a rung-3 lockstep checkpoint (its rule and
    columns read off the file); `mark:<run_dir>:<t>` writes a race table-tier
    mark's two regret models through `TableLearner`. Either way the table's
    `cumulative_regret` is the current iterate the walks there played from.
    """
    kind, _, rest = spec.partition(":")
    if kind == "lcfr":
        path = Path(rest)
        run = read_lockstep(path)
        table = PackedTable.whole_game(POT_LIMIT_26, extra_averages=len(run["averages"]))
        load_lockstep(path, table=table, workers=run["workers"], rule=run["rule"], averages=run["averages"], deal=Dealer(POT_LIMIT_26))
        return table, {"kind": "lcfr", "path": str(path), **run}
    if kind == "mark":
        run_dir, _, t = rest.rpartition(":")
        mark = Path(run_dir) / MARKS / mark_name(int(t))
        config = saved_config(mark)
        learner = TableLearner(capacity=config.capacity)
        models = tuple(learner.load(mark / f"p{seat}-t{int(t):05d}.pt") for seat in (0, 1))
        table = PackedTable.whole_game(POT_LIMIT_26)
        learner.write(table, models)
        return table, {"kind": "mark", "run": str(run_dir), "t": int(t), "seed": config.seed, "walks": config.walks}
    raise ValueError(f"--sigma names lcfr:<checkpoint> or mark:<run_dir>:<t>, got {spec!r}")

def leak_from_grades(path: Path) -> dict[str, float]:
    """The exact column's leak by stage at the last mark of a race grade file (`leak.by_stage`, chips a hand)."""
    grades = json.loads(Path(path).read_text())
    with_leak = [entry for key, entry in grades.items() if key.endswith("/exact") and "leak" in entry]
    if not with_leak:
        raise ValueError(f"{path} holds no exact entry with a leak by stage")
    return {name: float(v) for name, v in with_leak[-1]["leak"]["by_stage"].items()}

# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sigma", required=True, help="lcfr:<checkpoint.npz> or mark:<run_dir>:<t>")
    parser.add_argument("--leak", type=Path, required=True, help="a race grade file whose exact column carries leak.by_stage")
    parser.add_argument("--out", type=Path, required=True, help="the record, .json")
    parser.add_argument("--per-stage", type=int, default=40, help="rows measured per stage per seat")
    parser.add_argument("--playouts", type=int, default=16, help="play-outs per row under each sampling")
    parser.add_argument("--walks", type=int, default=2000, help="plain walks per seat the rows are drawn from")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--schemes", default="", help="comma list of baseline schemes: run the re-walk study instead of the engine's decomposition")
    parser.add_argument("--warm-walks", type=int, default=20_000, help="plain walks a seat that warm each scheme's store")
    parser.add_argument("--deals", type=int, default=400, help="root deals re-walked")
    parser.add_argument("--rewalks", type=int, default=16, help="re-walks per deal per variant")
    parser.add_argument("--alpha", default="0.5", help="the store's update for the scheme study: a decay in (0, 1], or `mean` for the running mean")
    args = parser.parse_args(argv)
    alpha = None if args.alpha == "mean" else float(args.alpha)

    started = time.perf_counter()
    table, origin = load_table(args.sigma)
    leak = leak_from_grades(args.leak)
    if args.schemes:
        schemes = [name for name in args.schemes.split(",") if name]
        print(f"σ from {origin}; table in {time.perf_counter() - started:.0f} s", flush=True)
        study = scheme_study(
            table, schemes=schemes, seed=args.seed, warm_walks=args.warm_walks, deals=args.deals, rewalks=args.rewalks,
            leak_by_stage=leak, alpha=alpha, log=lambda line: print(line, flush=True),
        )
        record = {"sigma": origin, "seconds": time.perf_counter() - started, "leak_by_stage": leak, **study}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(record, indent=2) + "\n")
        for name, stat in study["by_stage"].items():
            if "residual_share" in stat:
                shares = ", ".join(f"{scheme} {100 * share:.0f}%" for scheme, share in stat["residual_share"].items())
                print(f"{name:>8}: {stat['n']:>6} rows, plain spread {stat['mean_plain']:.3g}; residual left: {shares}")
        for name, share in study["residual_share_leak_weighted"].items():
            print(f"leak-weighted residual under {name!r}: {'n/a' if share is None else f'{100 * share:.0f}%'}")
        print(f"wrote {args.out.resolve()}")
        return
    exact = BoostTargets.build()
    sigma = exact.sigma(table)
    print(f"σ from {origin}; table and engine in {time.perf_counter() - started:.0f} s", flush=True)

    records, stages, parts = [], [], {name: [] for name in ("arrival", "total", "hand", "removable")}
    source_parts = {name: [] for name in SOURCES}
    for seat in (0, 1):
        visited = visited_rows(table, seed=args.seed, walks=args.walks, seat=seat)
        rows = sample_rows(visited, per_stage=args.per_stage, rng=np.random.default_rng([args.seed, seat]))
        stage = stage_of_rows(rows)
        for name in STAGES:
            at = rows[stage == name]
            if at.size == 0:
                continue
            tick = time.perf_counter()
            measured = decompose(exact, sigma, seat=seat, rows=at, playouts=args.playouts, seed=args.seed + 1_000)
            for key in parts:
                parts[key].append(measured[key])
            for source in SOURCES:
                source_parts[source].append(measured["sources"][source])
            stages.append(np.full(at.size, name))
            records.extend(
                {
                    "row": int(r), "seat": seat, "stage": name,
                    "arrival": float(measured["arrival"][i]), "total": float(measured["total"][i]),
                    "hand": float(measured["hand"][i]), "removable": float(measured["removable"][i]),
                    "sources": {source: float(measured["sources"][source][i]) for source in SOURCES},
                }
                for i, r in enumerate(at)
            )
            print(f"seat {seat} {name}: {at.size} rows in {time.perf_counter() - tick:.0f} s", flush=True)
    measured_all = {key: np.concatenate(v) for key, v in parts.items()}
    measured_all["sources"] = {name: np.concatenate(v) for name, v in source_parts.items()}
    stage_all = np.concatenate(stages)
    record = {
        "sigma": origin,
        "playouts": args.playouts,
        "per_stage": args.per_stage,
        "walks": args.walks,
        "seconds": time.perf_counter() - started,
        "rows": records,
        **summary(stage_all, measured_all, leak),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    for name, stat in record["by_stage"].items():
        if stat["n"]:
            print(
                f"{name:>8}: {stat['n']:>3} rows, total {stat['mean_total']:.3g}, hand {stat['mean_hand']:.3g}, "
                f"removable share {100 * stat['share_removable']:.0f}% (median {100 * stat['median_share_removable']:.0f}%)"
            )
    weighted = record["share_removable_leak_weighted"]
    print(f"leak-weighted removable share: {'n/a' if weighted is None else f'{100 * weighted:.0f}%'}")
    print(f"wrote {args.out.resolve()}")

if __name__ == "__main__":
    main()
