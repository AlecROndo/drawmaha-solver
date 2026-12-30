"""The label study: what a VR baseline does to the labels the refit learns from, at one mark of the table race.

    MINIDRAWMAHA_FULL_DEEP=1 caffeinate -i nice -n 10 uv run --extra deep python scripts/deepcfr/vr_labels.py \\
        --none /Users/alec/drawmaha-race/runs/pcs/table-none-s0 --vr /Users/alec/drawmaha-vr/runs/table-vr_row-s0 \\
        --mark 50 --device mps --out figures/rung3/vr/labels-s0.json

**What is asked** (`docs/notes/vr-preregistration.md`, Stage 2). Deep CFR's
refit learns each row from the regret samples the walks banked there, and
the refit is about 95% of an iteration. A baseline cannot change what a
sample estimates, only how far it scatters around it; so the question for
the net is whether quieter labels let the same refit fit better, or let a
smaller memory fit as well. Three readings at one mark t of a plain run and
its paired baselined run:

1. **The realised label noise.** Under each run's σ at the mark — and the
   baselined run's trained store — `deals` root deals are re-walked
   `rewalks` times (`vr_measure.deal_spreads`): both hands fixed, so a row's
   spread across re-walks is the noise its label carries, by stage. The
   plain run's reading is what Stage 0 called the below-row spread; the
   baselined run's is what the store left of it after training on it.
2. **The refit at full memory.** The net-tier config (`NET`: the race's,
   4 × 256, 16,000 Adam steps at 5e-4, regret targets ÷ √pot) is fit once
   per seat to each run's advantage memory as it stands at the mark, both
   nets are written into a table, and the current iterate is graded exactly.
3. **The refit at a quarter of the memory.** The same, on the memory
   uniformly subsampled (`subsampled`, without replacement, the four arrays
   aligned): does the quieter memory fit as well from fewer rows?

Readings 2 and 3 need torch and the GPU and cost about 1.5 minutes a refit
plus 4.5 minutes a grade on this Mac; reading 1 is a minute of walks. The
file holds every number the report reads.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.train import MARKS, DeepConfig, NetLearner, current_iterate, load_run, mark_name, saved_config
from drawmaha_solver.minidrawmaha.answer import analysis
from drawmaha_solver.minidrawmaha.answer.strategy import FrozenStrategy
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.vr_measure import deal_spreads

# The net tier's refit, restated from the race launcher (`targeting_experiment.NET`,
# the ÷ √pot arm, rung 4's best config to date); a test holds the two equal.
NET = dict(width=256, depth=4, steps=16_000, lr=5e-4, pot_power=0.5)

SEATS = (0, 1)

# ---------------------------------------------------------------------------
# The memory, whole or a share of it
# ---------------------------------------------------------------------------

def subsampled(
    rows: np.ndarray, t: np.ndarray, targets: np.ndarray, weight: np.ndarray, *, share: float, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """A memory's four arrays (`Reservoir.contents()`: row, iteration, target `(n, 4)`, weight) cut to `share` of their rows.

    Drawn uniformly without replacement on `default_rng(seed)`, the same
    positions in all four arrays, so a kept row keeps its iteration, its
    targets and its weight; `share` 1 keeps everything in order. The
    refit's input for a smaller memory that saw the same run.
    """
    if not 0.0 < share <= 1.0:
        raise ValueError(f"share must be in (0, 1], got {share!r}")
    n = int(rows.shape[0])
    if share == 1.0:
        return rows, t, targets, weight
    kept = np.sort(np.random.default_rng(seed).choice(n, size=int(round(share * n)), replace=False))
    return rows[kept], t[kept], targets[kept], weight[kept]

# ---------------------------------------------------------------------------
# One run at one mark
# ---------------------------------------------------------------------------

def opened(run_dir: Path, t: int):
    """The run's mark `t` loaded under the table learner (its models are regret tables), with the σ the mark's models write.

    Returns the run and a whole-game table holding the current iterate's
    regrets, which the noise reading walks and `current_iterate` freezes.
    """
    mark = Path(run_dir) / MARKS / mark_name(t)
    config = saved_config(mark)
    learner = TableLearner(capacity=config.capacity)
    run = load_run(mark, learner=learner)
    table = PackedTable.whole_game(POT_LIMIT_26)
    learner.write(table, tuple(run.nets))
    return run, table

def realised_noise(run_dir: Path, t: int, *, deals: int, rewalks: int, seed: int) -> dict:
    """Reading 1: the below-row label spread by stage under the mark's σ and, for a baselined run, its trained store."""
    run, table = opened(run_dir, t)
    return {"baseline": run.config.baseline, **deal_spreads(table, run.baseline, seed=seed, deals=deals, rewalks=rewalks)}

def refit_grade(
    run_dir: Path,
    t: int,
    *,
    share: float,
    seed: int,
    device: str,
    grade: Callable[[FrozenStrategy], object] = analysis.grade,
) -> dict:
    """Readings 2 and 3: the net-tier refit on each seat's memory (cut to `share`), the current iterate graded exactly.

    The refit's config is the run's with `NET`'s net and optimiser fields
    and `device`; its seed is `(seed, t, seat)`. Returns the grade's
    fields, the rows each seat fitted, and the seconds of the fits and the
    grade.
    """
    run, _ = opened(run_dir, t)
    config = replace(run.config, device=device, **NET)
    learner = NetLearner(config)
    models, fitted_rows, fit_seconds = [], [], []
    for seat in SEATS:
        rows, when, targets, weight = subsampled(*run.advantage[seat].contents(), share=share, seed=seed + seat)
        tick = time.perf_counter()
        models.append(learner.fit(rows, when, targets, weight, seed=(seed, t, seat)).model)
        fit_seconds.append(time.perf_counter() - tick)
        fitted_rows.append(int(rows.shape[0]))
    table = PackedTable.whole_game(POT_LIMIT_26)
    learner.write(table, tuple(models))
    tick = time.perf_counter()
    graded = grade(current_iterate(table, iteration=t, seed=seed))
    record = asdict(graded) if hasattr(graded, "__dataclass_fields__") else dict(graded)
    return {
        "share": share, "rows": fitted_rows, "fit_s": fit_seconds, "grade_s": time.perf_counter() - tick,
        "baseline": run.config.baseline, **record,
    }

# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--none", type=Path, required=True, help="the plain run's directory")
    parser.add_argument("--vr", type=Path, required=True, help="the paired baselined run's directory")
    parser.add_argument("--mark", type=int, default=50)
    parser.add_argument("--shares", default="1.0,0.25", help="comma list of memory shares to refit on")
    parser.add_argument("--deals", type=int, default=300)
    parser.add_argument("--rewalks", type=int, default=16)
    parser.add_argument("--device", choices=("cpu", "mps"), default="mps")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--no-refit", action="store_true", help="reading 1 only: no torch")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    shares = [float(s) for s in args.shares.split(",") if s]
    started = time.perf_counter()
    record: dict = {"mark": args.mark, "runs": {"none": str(args.none), "vr": str(args.vr)}, "noise": {}, "refits": {}}
    for arm, run_dir in (("none", args.none), ("vr", args.vr)):
        tick = time.perf_counter()
        record["noise"][arm] = realised_noise(run_dir, args.mark, deals=args.deals, rewalks=args.rewalks, seed=args.seed)
        print(f"{arm}: noise by stage in {time.perf_counter() - tick:.0f} s: "
              + ", ".join(f"{s} {v['mean_spread']:.3g}" for s, v in record['noise'][arm].items() if isinstance(v, dict) and v.get('mean_spread') is not None), flush=True)
    if not args.no_refit:
        for arm, run_dir in (("none", args.none), ("vr", args.vr)):
            record["refits"][arm] = []
            for share in shares:
                out = refit_grade(run_dir, args.mark, share=share, seed=args.seed, device=args.device)
                record["refits"][arm].append(out)
                print(f"{arm} at share {share}: exploitability {out['exploitability']:.4f} ({out['rows']} rows; fits {out['fit_s'][0]:.0f} + {out['fit_s'][1]:.0f} s, grade {out['grade_s']:.0f} s)", flush=True)
    record["seconds"] = time.perf_counter() - started
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    print(f"wrote {args.out.resolve()}")

if __name__ == "__main__":
    main()
