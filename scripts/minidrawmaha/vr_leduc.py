"""The Leduc control: VR-MCCFR with a per-history baseline against plain MCCFR, graded by the LP referee.

    uv run python scripts/minidrawmaha/vr_leduc.py --seeds 0,1,2 \\
        --marks 1000,2000,5000,10000,20000,50000,100000,200000 --rule lcfr --column linear \\
        --out figures/rung3/vr/leduc-lcfr.json --figure figures/rung3/vr/leduc-lcfr.png

Schmid et al. (AAAI 2019) showed VR-MCCFR on Leduc with a baseline at
every history and action, a decaying average with α = 0.5. The same walk
runs here on Leduc (`mccfr.traverse` is written against a state protocol
both games satisfy), with `LeducHistoryIndex` giving every (deal, board,
betting) history and outcome its own position — the key that fits a game
of 936 infosets and does not fit mini-drawmaha's 85 billion nodes. So this
is the positive control for the implementation and the report's picture of
the method where its key is exact: the same seeds, the same rule and
averaging column for both arms, exploitability from rung 2's exact grader
at every mark.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from drawmaha_solver.leduc.exploitability import exploitability, expected_value
from drawmaha_solver.leduc.game import DEALS, LeducState
from drawmaha_solver.leduc.infoset_table import new_infoset_table
from drawmaha_solver.minidrawmaha.solver import regret_rules
from drawmaha_solver.minidrawmaha.solver.baseline import Baseline
from drawmaha_solver.minidrawmaha.solver.mccfr import new_solve, train
from drawmaha_solver.minidrawmaha.solver.regret_rules import Average
from drawmaha_solver.plotting import CATEGORICAL, MUTED, legend, new_axes, save
from drawmaha_solver.regret_matching import RegretMatcher

REFEREE = Path(__file__).resolve().parents[2] / "tests" / "leduc" / "referee.json"
# Leduc has 30 ordered deals, 3 board cards and a few dozen betting lines: a
# generous ceiling on the (history, outcome) positions a run can touch.
POSITIONS = 200_000

class LeducHistoryIndex:
    """Every Leduc history (deal, board, betting) gets its own run of positions, one per outcome, numbered on first sight.

    The traverser does not enter the key: the baseline is the history's, as
    Schmid et al. keep it. Only for one process, since positions are
    assigned as histories are met.
    """

    pooled = True  # the key is the history without the traverser: a position holds chips to seat 0

    def __init__(self, size: int = POSITIONS) -> None:
        self._size = size
        self._base: dict[tuple, int] = {}
        self._next = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def used(self) -> int:
        """How many positions have been handed out so far."""
        return self._next

    def locate(self, state: LeducState, traverser: int) -> np.ndarray:
        n = len(state.chance_outcomes()) if state.is_chance_node() else len(state.legal_actions())
        key = (state.cards, state.board, state.betting)
        base = self._base.get(key)
        if base is None:
            if self._next + n > self._size:
                raise ValueError(f"the Leduc history index is full at {self._size:,} positions")
            base = self._base[key] = self._next
            self._next += n
        return base + np.arange(n)

def leduc_deal(rng: np.random.Generator) -> LeducState:
    """Leduc's root sampler: one of the 30 ordered deals, uniformly."""
    return LeducState(cards=DEALS[rng.integers(len(DEALS))])

def _table(extra_averages: int) -> dict:
    return {key: RegretMatcher(ledger.n_actions, extra_averages=extra_averages) for key, ledger in new_infoset_table().items()}

def _grade(solve, column: Average) -> dict[str, float]:
    strategies = {key: regret_rules.column_average(ledger, column, solve.averages) for key, ledger in solve.table.items()}
    return {"exploitability": float(exploitability(strategies)), "value_p0": float(expected_value(strategies)[0])}

def race(*, seeds: Sequence[int], marks: Sequence[int], rule: str, column: str, alpha: float | None = 0.5) -> dict:
    """Both arms at every seed, graded at every mark: arm → seed → t → {exploitability, value_p0}, with the LP value beside.

    The plain arm is `new_solve` as rung 3 runs it on Leduc; the `vr` arm
    the same with a `Baseline` over `LeducHistoryIndex` at `alpha`. Both
    bank the uniform column beside the linear one, so either can be graded.
    `store_positions` is how many history-outcome positions the last VR run
    touched.
    """
    column_enum = Average(column)
    averages = () if column_enum is Average.LINEAR else (column_enum,)
    out: dict = {"rule": rule, "column": column, "alpha": alpha, "marks": list(marks), "arms": {"plain": {}, "vr": {}}}
    out["lp_value"] = json.loads(REFEREE.read_text())["lp_value_to_p0"]
    used = 0
    for seed in seeds:
        for arm in ("plain", "vr"):
            index = LeducHistoryIndex()
            baseline = None if arm == "plain" else Baseline("history", index, alpha=alpha)
            solve = new_solve(int(seed), table=_table(len(averages)), deal=leduc_deal, rule=rule, averages=averages, baseline=baseline)
            done, graded = 0, {}
            for t in marks:
                train(solve, int(t) - done)
                done = int(t)
                graded[int(t)] = _grade(solve, column_enum)
            out["arms"][arm][int(seed)] = graded
            if arm == "vr":
                used = index.used
    out["store_positions"] = used
    return out

def fig_race(record: dict, out: Path) -> None:
    """Exploitability against iterations, log-log, plain against the baselined walk, seeds thin and the mean thick."""
    fig, ax = new_axes(f"Leduc, {record['rule']} with the {record['column']} average: plain against a per-history baseline", figsize=(8, 4.5))
    for ink, arm in zip(CATEGORICAL, ("plain", "vr"), strict=False):
        runs = record["arms"][arm]
        marks = [int(t) for t in record["marks"]]
        for seed, graded in runs.items():
            ax.plot(marks, [graded[t]["exploitability"] if t in graded else graded[str(t)]["exploitability"] for t in marks], color=ink, linewidth=0.8, alpha=0.45)
        mean = [float(np.mean([(g[t] if t in g else g[str(t)])["exploitability"] for g in runs.values()])) for t in marks]
        ax.plot(marks, mean, color=ink, linewidth=2.0, label=f"{arm} (mean of {len(runs)} seeds)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("iterations (one hand a seat each)", color=MUTED, fontsize=9)
    ax.set_ylabel("exploitability, chips a hand", color=MUTED, fontsize=9)
    legend(ax, loc="upper right")
    save(fig, out)

def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", default="0,1,2")
    parser.add_argument("--marks", default="1000,2000,5000,10000,20000,50000,100000,200000")
    parser.add_argument("--rule", default="lcfr", choices=[r.value for r in regret_rules.RegretRule])
    parser.add_argument("--column", default="linear", choices=[a.value for a in Average])
    parser.add_argument("--alpha", default="0.5", help="the store's decay, or `mean`")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--figure", type=Path, default=None)
    args = parser.parse_args(argv)
    seeds = [int(s) for s in args.seeds.split(",") if s]
    marks = [int(m) for m in args.marks.split(",") if m]
    record = race(seeds=seeds, marks=marks, rule=args.rule, column=args.column, alpha=None if args.alpha == "mean" else float(args.alpha))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    for t in marks:
        plain = np.mean([record["arms"]["plain"][s][t]["exploitability"] for s in seeds])
        vr = np.mean([record["arms"]["vr"][s][t]["exploitability"] for s in seeds])
        print(f"t = {t:>7,}: plain {plain:.4f}  vr {vr:.4f}  ({100 * (plain - vr) / plain:+.0f}%)")
    print(f"wrote {args.out.resolve()}")
    if args.figure is not None:
        fig_race(record, args.figure)
        print(f"wrote {args.figure.resolve()}")

if __name__ == "__main__":
    main()
