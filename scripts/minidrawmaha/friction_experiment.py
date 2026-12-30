"""One arm of the friction experiment: lockstep MCCFR, with or without RTCFR+-style friction.

    uv run python scripts/minidrawmaha/friction_experiment.py --rule cfr+ --workers 10 --mu 10 \
        --reset-hands 10000 --out runs/friction-10m/cfrplus-mu10-r10k-s0.jsonl \
        --dynamics runs/friction-10m/cfrplus-mu10-r10k-s0.dynamics.jsonl

Trains one run in this process (`train_lockstep`; friction is not parallelised) up
to the last of `--marks` hands per seat, where it stops. Every `--reset-hands` hands
per seat it moves the friction's reference to the current strategy (RTCFR+'s
r ← x̂; see `solver/friction.py`).

Three records, all JSON lines:

- `--out`, one line per mark: the exact exploitability of BOTH the current strategy
  (what friction is meant to make converge) and the linear average (what plain CFR
  ships), in chips per hand, and the seconds so far.
- `--dynamics` (optional), the cheap readouts that show how play moves between
  marks, with no grading. A `"log"` line every `--log-hands`: how far the current
  strategy moved since the last log line, and how far it sits from the average and
  from the reference. A `"reset"` line at every reset: how far play drifted from the
  reference over the period that just ended. A μ = 0 arm keeps a shadow snapshot on
  the same cadence, so its drift per period is measured the same way and the
  controls can be compared with the friction arms.
- `--save-table` (optional), the table's arrays at each of `--save-at` (default: the
  last mark), for row-level analysis.

Distances are total variation per row (half the L1, in [0, 1]), averaged two ways:
over rows that have been averaged at least once ("rows"), and weighted by each row's
share of the strategy-sum mass ("weighted"). That mass is banked at a row when the
other seat traverses (`mccfr.py`): Σ t·σ over arrivals, and arrivals follow the row
owner's own reach and the deck's (the traverser's actions are enumerated, not
sampled). So "weighted" counts most the rows their owner plays into often, and late.

Every output must be new: a rerun into existing files is refused rather than
appended to, so no file ever mixes two runs.

Resuming: `--resume-from <a --save-table file> --resume-hands <its hand count>`
continues a run from a saved table, and on the same machine and NumPy build it
continues it exactly. The streams carry no
state (`lockstep.py`), the saved arrays are the whole table, and a save taken on a
reset and log point fixes the rest: the reference (or the control's shadow) and the
last log snapshot are both the current strategy there. So the resumed records equal
the uninterrupted run's after that point, apart from `seconds`, which restart, and
a `resumed_from_hands` field on every line. On another CPU or library build a
last-bit difference in a reduction can send the sampled walk elsewhere, so a
resumed run there is the same run statistically, not bit for bit. A resume point
off a reset or log point is refused, since the state between them is not in the
file, and so is one whose hand count, rule, W, μ, reset or seed disagrees with
what the file records. A file written before those were recorded is refused too,
unless `--trust-unrecorded` says the flags were checked against it by hand.

Costs: about 0.3 GB for the table and as much again for the reference, plus the
meter's 1.5 GB while grading; about 200 hands per seat per second at W = 10 on one
core, two grades of about two minutes each per mark, under a second per dynamics
line. An interrupted run restarts from its last `--save-table` file.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from drawmaha_solver.minidrawmaha.exploitability import exploitability, minidrawmaha_game
from drawmaha_solver.minidrawmaha.rules.game import Dealer
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.friction import (
    Friction,
    packed_average_strategy,
    packed_current_strategy,
    row_total_variation,
)
from drawmaha_solver.minidrawmaha.solver.infoset_table import (
    average_strategy,
    current_strategy,
)
from drawmaha_solver.minidrawmaha.solver.lockstep import new_lockstep, train_lockstep
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

DEFAULT_MARKS = (50_000, 100_000, 250_000, 500_000, 1_000_000)

# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

def main() -> None:
    """Train one arm to its last mark, resetting, logging, grading and saving on the way."""
    args = _parse()
    w = args.workers
    reset_every = iterations(args.reset_hands, w, "--reset-hands")
    marks = sorted({iterations(m, w, "--marks") for m in args.marks})
    logs = (
        list(range(iterations(args.log_hands, w, "--log-hands"), marks[-1] + 1,
                   args.log_hands // w))
        if args.dynamics is not None else []
    )
    saves = sorted({iterations(h, w, "--save-at") for h in (args.save_at or [max(args.marks)])})
    saves = saves if args.save_table is not None else []
    if saves and saves[-1] > marks[-1]:
        raise SystemExit(f"--save-at: {saves[-1] * w:,} hands is past the last mark")

    start = _resume_point(args, reset_every, marks)
    solve = new_lockstep(args.seed, workers=w, rule=args.rule, deal=Dealer(POT_LIMIT_26))
    if args.resume_from is not None:
        _restore(solve, args.resume_from, start, _run_record(args), args.trust_unrecorded)
    if args.mu > 0:
        solve.friction = Friction.new(solve.table, args.mu)
    snapshot = packed_current_strategy(solve.table)  # the reference, or the control's shadow
    previous = snapshot
    game = minidrawmaha_game(POT_LIMIT_26)
    outputs = [args.out, args.dynamics] + [
        _save_path(args.save_table, t * w, len(saves)) for t in saves]
    for path in filter(None, outputs):
        if path.exists():
            raise SystemExit(f"{path} exists; delete it or pick a new --out (a run never appends)")
        path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    common = {"rule": args.rule, "workers": w, "mu": args.mu,
              "reset_hands": args.reset_hands, "seed": args.seed}
    if start:
        common["resumed_from_hands"] = start * w

    def stamp(t: int) -> dict:
        return {**common, "iteration": t, "hands_per_seat": t * w,
                "seconds": round(time.perf_counter() - started, 1)}

    for t in (t for t in events(reset_every, marks, logs, saves) if t > start):
        train_lockstep(solve, t - solve.iteration)
        if t in logs:
            line = dynamics_line(solve.table, previous=previous, reference=snapshot)
            _append(args.dynamics, {"kind": "log", **stamp(t), **line})
            previous = packed_current_strategy(solve.table)
        if t % reset_every == 0:
            if args.dynamics is not None:
                _append(args.dynamics, {"kind": "reset", **stamp(t),
                                        **drift_line(solve.table, snapshot)})
            if solve.friction is not None:
                solve.friction.reset()
                snapshot = solve.friction.reference
            elif args.dynamics is not None:
                snapshot = packed_current_strategy(solve.table)
        if t in marks:
            line = {**stamp(t),
                    "current": exploitability(current_strategy(solve.table), game=game),
                    "average": exploitability(average_strategy(solve.table), game=game)}
            line["seconds"] = round(time.perf_counter() - started, 1)
            _append(args.out, line)
            print(json.dumps(line), flush=True)
        if t in saves:
            _save_table(solve, _save_path(args.save_table, t * w, len(saves)), _run_record(args))

# ---------------------------------------------------------------------------
# The dynamics readouts
# ---------------------------------------------------------------------------

def dynamics_line(table: PackedTable, *, previous: np.ndarray, reference: np.ndarray) -> dict:
    """How play moves at one log point: movement, gap to the average, gap to the reference.

    In: the table now, the current strategy at the last log point, and the reference
    (or the control's shadow snapshot), all flat and column-aligned. Out: a dict of
    total-variation distances, each averaged over averaged rows (`*_rows`) and
    weighted by strategy-sum mass (`*_weighted`; see the module docstring for
    what that mass counts), plus the share of rows averaged so
    far. Purpose: whether the current strategy is still circling (large movement,
    a gap to the average that does not close) or settling is read from these lines.
    """
    widths = table.widths()
    current = packed_current_strategy(table)
    visited, weight = _row_weights(table, widths)
    out = {"visited_rows": round(float(visited.mean()), 6)}
    for name, other in (("move", previous), ("avg_gap", packed_average_strategy(table)),
                        ("ref_gap", reference)):
        tv = row_total_variation(current, other, widths)
        out[f"{name}_rows"] = _mean(tv, visited)
        out[f"{name}_weighted"] = round(float(np.dot(tv, weight)), 6)
    return out

def drift_line(table: PackedTable, reference: np.ndarray) -> dict:
    """How far play drifted from the reference over the period that is ending.

    In: the table just before a reset and the reference set at the last reset. Out:
    the drift averaged over averaged rows and weighted by strategy-sum mass. Purpose:
    with friction the pull should hold this down; in a control it measures how far
    plain play travels in one reset period.
    """
    widths = table.widths()
    visited, weight = _row_weights(table, widths)
    tv = row_total_variation(packed_current_strategy(table), reference, widths)
    return {"drift_rows": _mean(tv, visited), "drift_weighted": round(float(np.dot(tv, weight)), 6)}

def _row_weights(table: PackedTable, widths: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Which rows have been averaged, and each row's share of the strategy-sum mass.

    In: the table and its widths. Out: a boolean per row and a weight per row
    summing to 1 (all zeros before any averaging). Purpose: the two averages every
    dynamics distance is reported under.
    """
    starts = np.concatenate(([0], np.cumsum(widths)[:-1]))
    mass = np.add.reduceat(table.strategy_sum, starts)
    total = mass.sum()
    return mass > 0.0, (mass / total if total > 0 else np.zeros_like(mass))

def _mean(values: np.ndarray, mask: np.ndarray) -> float:
    """The mean of `values` over the rows `mask` keeps, 0 when it keeps none."""
    return round(float(values[mask].mean()), 6) if mask.any() else 0.0

# ---------------------------------------------------------------------------
# Schedule, files, command line
# ---------------------------------------------------------------------------

def events(reset_every: int, marks: list[int], logs: list[int], saves: list[int]) -> list[int]:
    """Every iteration at which training must pause, in order, up to the last mark.

    In: the reset cadence and the mark, log and save iterations. Out: the sorted
    union. Purpose: `main` trains from one pause to the next, so each reset, grade,
    log line and save sees the table exactly as of its iteration.
    """
    last = marks[-1]
    points = set(range(reset_every, last + 1, reset_every)) | set(marks) | set(logs) | set(saves)
    return sorted(p for p in points if p <= last)

def iterations(hands: int, workers: int, flag: str) -> int:
    """Hands per seat as lockstep iterations (W hands per seat each); refused unless exact.

    Purpose: arms at different W are compared at equal hands, so a mark, reset, log
    point or save that does not land on a whole iteration would compare unequal amounts.
    """
    if hands <= 0 or hands % workers:
        raise SystemExit(f"{flag}: {hands:,} hands is not a positive multiple of W = {workers}")
    return hands // workers

def _save_path(path: Path, hands: int, n_saves: int) -> Path:
    """`path` itself for a single save, else `path` with the hand count before the suffix."""
    return path if n_saves == 1 else path.with_name(f"{path.stem}-{hands}h{path.suffix}")

def _run_record(args: argparse.Namespace) -> dict:
    """The settings a saved table must agree with to be resumed: rule, W, μ, reset, seed."""
    return {"rule": args.rule, "workers": args.workers, "mu": float(args.mu),
            "reset_hands": args.reset_hands, "seed": args.seed}

def _save_table(solve, path: Path, record: dict) -> None:
    """The run's regrets, strategy sums and reference now, for the row-level analysis.

    In: the trained run and a `.npz` path. Out: nothing; writes the packed table's
    `cumulative_regret` and `strategy_sum` (one entry per column), its row widths
    and, under friction, the reference, plus the iteration and the run's settings
    (`record`). Purpose: the row-level analysis reads these arrays after the run,
    and `--resume-from` continues the run from them, checking the iteration and
    settings first.
    """
    arrays = {
        "cumulative_regret": solve.table.cumulative_regret,
        "strategy_sum": solve.table.strategy_sum,
        "widths": solve.table.widths(),
    }
    if solve.friction is not None:
        arrays["reference"] = solve.friction.reference
    np.savez(path, iteration=np.int64(solve.iteration), **arrays,
             **{key: np.asarray(value) for key, value in record.items()})

def _resume_point(args: argparse.Namespace, reset_every: int, marks: list[int]) -> int:
    """The iteration a resumed run starts after, 0 for a fresh run; refused off a clean point.

    In: the parsed flags, the reset cadence and the mark iterations. Out: the saved
    table's iteration. Purpose: only at a reset and log point is the whole run's
    state in the saved arrays (see the module docstring), and a resume with no mark
    after it would write nothing.
    """
    if (args.resume_from is None) != (args.resume_hands is None):
        raise SystemExit("--resume-from and --resume-hands go together")
    if args.resume_from is None:
        return 0
    start = iterations(args.resume_hands, args.workers, "--resume-hands")
    if start % reset_every or (args.dynamics is not None and args.resume_hands % args.log_hands):
        raise SystemExit(f"--resume-hands: {args.resume_hands:,} is not on a reset and log point")
    if start >= marks[-1]:
        raise SystemExit(f"--resume-hands: {args.resume_hands:,} is not before the last mark")
    return start

def _restore(solve, path: Path, start: int, record: dict, trust_unrecorded: bool) -> None:
    """Pour a `--save-table` file into a fresh run and set it to iteration `start`.

    In: a run fresh from `new_lockstep`, the saved `.npz` and its iteration. Out:
    nothing; the table's regrets and strategy sums are replaced in place. Purpose:
    those two arrays and the iteration are a CFR+ or LCFR run's whole state (DCFR's
    stamps are not saved, and this script does not run DCFR). Refused: a file for
    another table shape, and one whose recorded iteration or run settings
    (`record`) disagree with this run's. A file written before those were recorded
    is refused unless `trust_unrecorded`, the caller's word that it checked the
    flags against the file another way.
    """
    with np.load(path, allow_pickle=False) as saved:
        if not np.array_equal(saved["widths"], solve.table.widths()):
            raise SystemExit(f"{path} was saved from a different table")
        expected = {"iteration": start, **record}
        if "iteration" not in saved.files and not trust_unrecorded:
            raise SystemExit(f"{path} does not record the run that saved it; "
                             "pass --trust-unrecorded only after checking it by hand")
        if "iteration" in saved.files:
            missing = [key for key in expected if key not in saved.files]
            found = {key: saved[key].item() for key in expected if key in saved.files}
            if missing or found != expected:
                raise SystemExit(f"{path} was saved by another run: {found}, this run is {expected}")
        solve.table.cumulative_regret[:] = saved["cumulative_regret"]
        solve.table.strategy_sum[:] = saved["strategy_sum"]
    solve.iteration = start

def _append(path: Path, line: dict) -> None:
    """One JSON line appended to `path`."""
    with path.open("a") as file:
        file.write(json.dumps(line) + "\n")

def _parse() -> argparse.Namespace:
    """The command line: rule, W, μ, reset cadence, marks, seed and the three outputs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rule", choices=["lcfr", "cfr+"], required=True)
    parser.add_argument("--workers", type=int, default=10, help="W: hands per seat per iteration")
    parser.add_argument("--mu", type=_non_negative, default=0.0,
                        help="friction strength in chips; 0 = none")
    parser.add_argument("--reset-hands", type=int, default=10_000,
                        help="hands per seat between reference resets")
    parser.add_argument("--marks", type=int, nargs="+", default=list(DEFAULT_MARKS),
                        help="hands per seat at which to grade")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dynamics", type=Path, default=None,
                        help="write the movement / gap / drift lines here (.jsonl)")
    parser.add_argument("--log-hands", type=int, default=50_000,
                        help="hands per seat between dynamics log lines")
    parser.add_argument("--save-table", type=Path, default=None,
                        help="write the table's arrays here (.npz) for row-level analysis")
    parser.add_argument("--save-at", type=int, nargs="+", default=None,
                        help="hands per seat at which to save (default: the last mark)")
    parser.add_argument("--resume-from", type=Path, default=None,
                        help="continue from this --save-table file")
    parser.add_argument("--resume-hands", type=int, default=None,
                        help="hands per seat at which --resume-from was saved")
    parser.add_argument("--trust-unrecorded", action="store_true",
                        help="resume from a file saved before tables recorded their run "
                             "(the sweep's 1M tables, checked by hand; see the 5M plan)")
    return parser.parse_args()

def _non_negative(text: str) -> float:
    """μ from the command line: a finite number ≥ 0, else argparse's usage error."""
    value = float(text)
    if not np.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError(f"must be a finite number ≥ 0, got {text}")
    return value

if __name__ == "__main__":
    main()
