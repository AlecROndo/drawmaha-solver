"""Grading one kept mark of a Deep CFR run: the one grader the Modal fan-out, the local grade and the race share.

A run (`deepcfr.train.run_deep`) keeps a full save at each grid mark under
`marks/t{t:05d}/`: the three memories, the two models, the exact average's
sums and a `state.json`. This module turns one such mark into the graded
objects rung 4 is scored on, each a `FrozenStrategy` the exact meter reads:

- **exact** — the exact average (`ExactAverage.frozen`), the sums the loop
  accumulated at its observer hook, normalised per row;
- **pi** — Π, a fresh policy net fit on the policy memory as the mark left
  it under the run's own refit config (`policy.fit_policy`), frozen by
  running it over every key; needs torch and a learner with a `fit_config`;
- **current** — the current iterate: regret matching over the table the
  mark's models write (`train.current_iterate`).

It lived in `scripts/deepcfr/modal_rung4.py` as `grade_mark_dir`, which
graded every mark with `NetLearner` and all three objects. The
targeted-sampling race added a table tier (`deepcfr.table_learner`), whose
mark has no net to fit Π on and whose models the net learner cannot load,
so the grader now takes the learner and the column set, and lives here,
beside `analysis`, which already imports the meter — never under
`deepcfr/`, which must not (`deepcfr/AGENTS.md`). The Modal script imports
it under its old names; its tests are unchanged.

Beside each grade go `hands_per_seat` (t · K, the number that lines a mark
up with the tabular race), `wall_clock_s` (the training clock through t:
each iteration's seconds off `progress.jsonl`, last line per t, saves
excluded) and the run's config, so a grade file stands on its own. Each
strategy is saved under `frozen/` in the run's directory before it is
graded, so a grade that dies leaves the file, and any of them can be
released as rung 3's was.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path

from drawmaha_solver.deepcfr.average import ExactAverage
from drawmaha_solver.deepcfr.train import (
    MARKS,
    PROGRESS,
    STATE,
    DeepConfig,
    Learner,
    NetLearner,
    current_iterate,
    load_run,
    mark_name,
    saved_config,
)
from drawmaha_solver.minidrawmaha.answer import analysis
from drawmaha_solver.minidrawmaha.answer.analysis import DEEP_COLUMNS, Grade
from drawmaha_solver.minidrawmaha.answer.strategy import FrozenStrategy, save_strategy
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

# The graded strategies, beside `marks/` in a run's directory.
FROZEN = "frozen"
# What a table-tier mark can be graded on: no net, so no Π.
TABLE_COLUMNS = ("exact", "current")

def kept_marks(run_dir: Path) -> list[int]:
    """The marks under `run_dir/marks/` that reached their `state.json`, in order."""
    marks = Path(run_dir) / MARKS
    if not marks.exists():
        return []
    return sorted(int(mark.name[1:]) for mark in marks.iterdir() if (mark / STATE).exists())

def wall_clock_s(progress: Path, t: int) -> float:
    """The training clock through iteration t: each iteration's seconds, last line per t, summed.

    Saves and the opens are not in it; a crashed-and-resumed stretch counts
    the iterations it re-ran once, as `train` says a reader should. Refuses
    a t the log never reached.
    """
    seconds: dict[int, float] = {}
    for raw in Path(progress).read_text().splitlines():
        line = json.loads(raw)
        if "seconds" in line:
            seconds[int(line["t"])] = float(line["seconds"]["iteration"])
    if t not in seconds:
        raise ValueError(f"{progress} has no iteration {t}; it reached {max(seconds, default=0)}")
    return sum(s for at, s in seconds.items() if at <= t)

def config_record(config: DeepConfig) -> dict:
    """The config as plain data for a file or a spawn: JSON-clean, the grid a list."""
    return {**asdict(config), "grid": list(config.grid)}

def grade_mark(
    run_dir: Path,
    t: int,
    *,
    learner: Learner | None = None,
    columns: Sequence[str] = DEEP_COLUMNS,
    grade: Callable[[FrozenStrategy], Grade] = analysis.grade,
) -> dict[str, dict]:
    """The graded objects of mark t in `run_dir`, keyed by `columns` in their order.

    `learner` loads the mark's models and writes them into a table for the
    current iterate: `NetLearner` under the mark's own config when none is
    given (a Deep CFR run), or the race's `TableLearner`. `columns` is a
    subset of `exact`, `pi`, `current`; `pi` needs a learner with
    `fit_config` (Π's fit shares the run's refit config) and is refused by
    name with any other. The grade is the exact meter, two minutes a call;
    the tests hand in a stand-in.
    """
    columns = tuple(columns)
    unknown = [c for c in columns if c not in DEEP_COLUMNS]
    if unknown or not columns or len(set(columns)) != len(columns):
        raise ValueError(f"columns must be distinct names from {DEEP_COLUMNS}, got {columns!r}")
    mark = Path(run_dir) / MARKS / mark_name(t)
    config = saved_config(mark)
    if learner is None:
        learner = NetLearner(config)
    if "pi" in columns and not hasattr(learner, "fit_config"):
        raise ValueError(
            f"'pi' asks for a policy net fit under the run's refit config, and {type(learner).__name__} has no "
            "fit_config: grade a table-tier mark on TABLE_COLUMNS"
        )
    exact = ExactAverage()
    run = load_run(mark, learner=learner, observers=(exact,))
    if run.t != t:
        raise ValueError(f"{mark} holds iteration {run.t}, not {t}")
    beside = {
        "hands_per_seat": t * config.walks,
        "wall_clock_s": wall_clock_s(Path(run_dir) / PROGRESS, t),
        "config": config_record(config),
    }
    strategies: dict[str, Callable[[], FrozenStrategy]] = {
        "exact": lambda: exact.frozen(iteration=t, seed=config.seed),
        "pi": lambda: _pi(run, learner, t=t, seed=config.seed),
        "current": lambda: _current(run, learner, t=t, seed=config.seed),
    }
    frozen = Path(run_dir) / FROZEN
    frozen.mkdir(parents=True, exist_ok=True)
    graded = {}
    for column in columns:
        built = time.perf_counter()
        strategy = strategies[column]()
        built_s = time.perf_counter() - built
        save_strategy(strategy, frozen / f"{mark_name(t)}-{column}.npz")
        started = time.perf_counter()
        measured = grade(strategy)
        graded[column] = {**measured, **beside, "grade_s": round(time.perf_counter() - started, 1)}
        if column == "pi":
            graded[column]["pi_fit_s"] = round(built_s, 1)
    return graded

def _pi(run, learner, *, t: int, seed: int) -> FrozenStrategy:
    """Π fit fresh on the policy memory as the mark left it; torch is imported here, when asked."""
    from drawmaha_solver.deepcfr.policy import fit_policy, policy_strategy

    net = fit_policy(*run.policy.contents(), seed=seed, iteration=t, config=learner.fit_config())
    return policy_strategy(net, iteration=t, seed=seed)

def _current(run, learner, *, t: int, seed: int) -> FrozenStrategy:
    """The current iterate over the table the mark's models write."""
    table = PackedTable.whole_game(POT_LIMIT_26)
    learner.write(table, tuple(run.nets))
    return current_iterate(table, iteration=t, seed=seed)

def read_grades(path: Path) -> Mapping[str, dict]:
    """A grades file as a mapping, or empty when it does not exist yet."""
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else {}
