"""The targeted-sampling race: train one tier's arm × seed matrix on this Mac and grade every kept mark.

    uv run python scripts/deepcfr/targeting_experiment.py --tier table --dry-run                  # the matrix, the hours, offers against capacity
    caffeinate -i uv run python scripts/deepcfr/targeting_experiment.py --tier table --seeds 0    # every arm at seed 0, then grade
    caffeinate -i uv run --extra deep python scripts/deepcfr/targeting_experiment.py --tier net \\
        --arms none,random,line --seeds 0,1,2 --device mps --workers 16                           # the final, once the table tier has picked the arms

Three launcher processes with disjoint `--seeds` run three seeds at once
(the budget below is for one at a time: the pre-registration's amendment
measured the refresh and the grader a third to several-fold slower beside
other work, and a pair has not been timed); each run is one directory
under `--out`, resumable by re-running the same
command, and each is graded into one file under `--grades` as soon as it
reaches its target, marks the file already holds skipped. `--grade-only`
grades without training.

**What the race asks** (`docs/notes/targeting-preregistration.md`, the
pre-registration this script serves and never changes): whether the boost
(`deepcfr.boost`: at B targeted infosets a seat an iteration, one play-out
against the opponent's whole range at the weight the walk's own samples
would have carried, those samples turned off) lowers the exact average's
exploitability faster than plain sampling, and how finely the aim must
name its rows. Five arms differ only in the aim (`ARMS`): none, random,
infoset, line, line × hand class; `line_r2` is the line arm kept to round
2, built and not run by default, and `pcs` (added 2026-12-18, the
pre-registration's amendment of that date) boosts every row of `PCS_BUDGET`
public spots a seat an iteration from one shared play-out each, at the
infoset arm's boost seconds, so it is run by name too.

**Two tiers.** The `table` tier is the loop with no network —
`deepcfr.table_learner.TableLearner`, LCFR's running bank over the memory —
so only the sampling differs between arms and an iteration costs seconds;
every arm runs here first. The `net` tier is rung 4's best Deep CFR config
to date (4 × 256, 16,000 Adam steps at 5e-4, regret targets ÷ √pot, the
`pot_0.5-256x4-s16000-lr5e-4` arm of `docs/notes/rung4-run-log.md`) and
races the baseline, the control and the table tier's qualifiers. Both tiers
walk K = 10,000 hands a seat an iteration into 50M-row memories to t = 200,
with marks at 10, 20, 50, 100 and 200 — the hands rung 4's other arms are
graded at, so these grades sit on the run log's ruler.

**Why seed-major.** The runs go every arm at seed 0, then seed 1, then seed
2: the first third of the matrix already shows every arm once, and a seed
is the same walks in every arm (the boost and the target draw run on their
own streams), so the first readable comparison is paired.

**What a grade file holds, and why only it.** One file a run,
`<tier>-<arm>-s<seed>.json`, keyed `deep/<t>/<column>` as
`figures/rung4/grades.json` is (`analysis.deep_key`), each entry the exact
meter's grade (`answer.marks.grade_mark`: the exact average and the current
iterate at the table tier, Π too at the net tier) with the hands, the
training clock and the config beside it, plus what the analysis needs and
`marks` does not write: the run's tier, arm and seed; the boost's counts
and seconds cumulative through the mark, read off `progress.jsonl` (the
boosted, skipped and turned-down rows a seat, the offers, the boost and
refresh seconds, how many refreshes); and at the last mark the exact
average's leak by stage and by line (`analysis.line_profile` over
`gains_by_row`, one grader pass, about three minutes). `targeting_analysis.py`
reads these files and nothing under `runs/`, so every number in the verdict
comes from a committed file, as the notes' rule has it.

**Why this Mac only.** The table tier is cheap enough to run here, and the
net tier's venue is Alec's decision. A Modal venue needs the grader-backed
refresher inside the container image — `targeting_refresh.GraderRefresher`
lives in `scripts/`, which the image does not mount — and is a follow-up PR
if chosen.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from drawmaha_solver.deepcfr.average import ExactAverage
from drawmaha_solver.deepcfr.boost import Boost
from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.targeting import TargetSpec
from drawmaha_solver.deepcfr.train import (
    MARKS,
    PROGRESS,
    DeepConfig,
    Learner,
    NetLearner,
    mark_name,
    run_deep,
    saved_config,
)
from drawmaha_solver.minidrawmaha.answer import analysis
from drawmaha_solver.minidrawmaha.answer import marks as grading
from drawmaha_solver.minidrawmaha.answer.analysis import DEEP_COLUMNS, deep_key
from drawmaha_solver.minidrawmaha.answer.strategy import FrozenStrategy, load_strategy

def _sibling(name: str):
    """A module from this directory, loaded by path: scripts are run from the repo root and are not a package."""
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

GraderRefresher = _sibling("targeting_refresh").GraderRefresher

# ---------------------------------------------------------------------------
# The arms, the tiers, the grid
# ---------------------------------------------------------------------------

# Each arm's aim: `TargetSpec`'s defaults are the values settled on 2026-11-09
# (B = 500, R = 25, leak on the exact average, draws ∝ arrival); α = 0 the same day.
# The pcs arm's budget counts SPOTS a seat an iteration, set so its boost
# costs what the infoset arm's did on this Mac, about 57 s an iteration for
# both seats (35 + 22 s at t = 200): a two-iteration whole-game smoke at 435
# spots read 31 + 19 s and 29 + 22 s (2026-12-18), so 490 lands on 57; the
# pre-registration's amendment of that date records the calibration.
PCS_BUDGET = 490
# A drawn spot yields about 1,400–1,650 rows (the smoke banked 495,000–730,000
# a seat at 435 spots; the race's first iterations 740,000–810,000 at 490), so
# the pcs arm offers up to about 800,000 boosted rows a seat an iteration on
# top of the walk's — 160M by t = 200 — and its memories need this capacity to
# never evict (the table learner refuses a full memory). Nothing else changes:
# a plain run at 50M and at 250M is the same run while neither evicts, since
# the reservoir draws nothing before it is full.
PCS_CAPACITY = 250_000_000
PCS_ROWS_PER_ITERATION = 800_000

ARMS: Mapping[str, TargetSpec | None] = {
    "none": None,
    "random": TargetSpec(granularity="random", alpha=0.0),
    "infoset": TargetSpec(granularity="infoset", alpha=0.0),
    "line": TargetSpec(granularity="line", alpha=0.0),
    "line_class": TargetSpec(granularity="line_class", alpha=0.0),
    "line_r2": TargetSpec(granularity="line", alpha=0.0, round_two_only=True),
    "pcs": TargetSpec(granularity="pcs", alpha=0.0, budget=PCS_BUDGET),
    # The pcs dose curve (2026-12-22): the same arm at fewer spots, and kept to
    # round 2. pcs is its B = 490 cell. A pcs boost's cost grows with the spots
    # drawn, and the few round-1 and draw spots (55 of seat 0's 2,575, 90 of
    # seat 1's 2,610) are both drawn most often, since draws go ∝ arrival and
    # nearly every walk crosses them, and dearest, since their play-out spans
    # the second board card and the draws. So B and round_two_only are the two
    # levers on a pcs iteration's cost, and the curve asks how much of the
    # per-hand gain each keeps.
    "pcs_b250": TargetSpec(granularity="pcs", alpha=0.0, budget=250),
    "pcs_b100": TargetSpec(granularity="pcs", alpha=0.0, budget=100),
    "pcs_r2": TargetSpec(granularity="pcs", alpha=0.0, budget=PCS_BUDGET, round_two_only=True),
    "pcs_b250_r2": TargetSpec(granularity="pcs", alpha=0.0, budget=250, round_two_only=True),
    "pcs_b100_r2": TargetSpec(granularity="pcs", alpha=0.0, budget=100, round_two_only=True),
}
PCS_DOSE_ARMS = ("pcs_b250", "pcs_b100", "pcs_r2", "pcs_b250_r2", "pcs_b100_r2")
DEFAULT_ARMS = ("none", "random", "infoset", "line", "line_class")
TIERS = ("table", "net")
RACE_GRID = (10, 20, 50, 100, 200)
TARGET = 200
WALKS = 10_000
CAPACITY = 50_000_000
RUNS = Path("runs/targeting")
GRADES = Path("figures/rung4/targeting")

# The net tier's refit: the ÷ √pot arm's, rung 4's best config to date.
NET = dict(width=256, depth=4, steps=16_000, lr=5e-4, pot_power=0.5)

# The budget's inputs, seconds, from the pre-registration's amendment of
# 2026-12-01: this launcher's own whole-game smoke at K = 10,000 on this Mac
# with nothing else running (a plain table iteration is the walks and the
# merge; a boosted one adds the ~65 s boost; a refresh is two grader walks
# and the pool's arrivals, the random arm's arrivals covering a whole seat,
# #93's 16 min 52 s), and the run log's net iterations (175–240 s on mps).
# Under concurrent load the refresh and the grader read a third to
# several-fold slower, so the hours are for one launcher at a time.
SECONDS_PER_ITERATION = {"table": {"plain": 24.0, "boosted": 90.0}, "net": {"plain": 200.0, "boosted": 265.0}}
REFRESH_S = {"random": 1_020.0, "other": 206.0}
FIRST_REFRESH_S = 206.0  # the first refresh costs what the others do; the handoff's 1,380 s was concurrent load
GRADE_S = 270.0  # one exact grade of one column at one mark
LEAK_S = 190.0  # the leak by line at the last mark
OFFERS_PER_ITERATION = 173_115  # seat 0's advantage rows an iteration at K = 10,000 (seat 1 offers 100,367)

@dataclass(frozen=True)
class Run:
    """One cell of the matrix: a tier, an arm, a seed, and the config the loop runs."""

    tier: str
    arm: str
    seed: int
    config: DeepConfig

    @property
    def name(self) -> str:
        """The run's directory under `--out` and its grade file's stem: `table-line-s0`."""
        return f"{self.tier}-{self.arm}-s{self.seed}"

def run_config(
    tier: str,
    arm: str,
    seed: int,
    *,
    workers: int,
    walks: int = WALKS,
    device: str = "cpu",
    grid: Sequence[int] = RACE_GRID,
    capacity: int = CAPACITY,
) -> DeepConfig:
    """The config of one run: the tier's learner settings, the arm's aim, the seed; refused by name for an unknown tier or arm.

    Every pcs arm's memories are at least `PCS_CAPACITY`, since its boosted
    rows would fill 50M before t = 200 and the table learner refuses a full
    memory; a larger `capacity` given is kept.
    """
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}, got {tier!r}")
    if arm not in ARMS:
        raise ValueError(f"arm must be one of {tuple(ARMS)}, got {arm!r}")
    if _is_pcs(arm):
        capacity = max(int(capacity), PCS_CAPACITY)
    refit = NET if tier == "net" else {}
    return DeepConfig(
        seed=seed, walks=walks, workers=workers, capacity=capacity, device=device, grid=tuple(grid),
        target=ARMS[arm], **refit,
    )

def _is_pcs(arm: str) -> bool:
    """Whether an arm boosts whole public spots: pcs and its dose-curve variants, which share its capacity floor.

    In: an arm name already checked against `ARMS`. Out: True for every
    `granularity="pcs"` arm. The floor and the offer count key on this, not on
    the name `pcs`, so a dose arm cannot fill its memories before t = 200.
    """
    spec = ARMS[arm]
    return spec is not None and spec.granularity == "pcs"

def matrix(tier: str, arms: Sequence[str], seeds: Sequence[int], **kw) -> list[Run]:
    """Every (arm, seed) of the tier, seed-major: all arms at the first seed, then the next."""
    return [Run(tier, arm, int(seed), run_config(tier, arm, int(seed), **kw)) for seed in seeds for arm in arms]

def learner_for(run: Run) -> Learner:
    """The tier's learner for the run: the running table bank, or the real refit under the run's config."""
    return TableLearner(capacity=run.config.capacity) if run.tier == "table" else NetLearner(run.config)

def columns_for(tier: str) -> tuple[str, ...]:
    """What the tier's marks are graded on: no Π without a net."""
    return grading.TABLE_COLUMNS if tier == "table" else DEEP_COLUMNS

# ---------------------------------------------------------------------------
# Training one run
# ---------------------------------------------------------------------------

def train(
    run: Run,
    out: Path,
    *,
    target: int,
    log: Callable[[str], None] = print,
    deadline_s: float | None = None,
    commit: Callable[[], None] = lambda: None,
):
    """Train `run` under `out/<name>` to `target`, resuming if it is there; returns what `run_deep` returns.

    `deadline_s` and `commit` pass straight to `run_deep`: the Modal launcher
    (`modal_race.py`) stops a run an hour before the 24-hour cap and commits
    its Volume at every save, and a Mac run needs neither.

    The exact average rides along from iteration 1, as every rung-4 run's
    does; an aimed arm's boost measures its leak on that same average
    through the grader-backed refresher. The table tier keeps its models
    at the marks and the resume only (a model is a 200 MB regret array).
    """
    config = run.config
    average = ExactAverage()
    boost = None
    if config.target is not None:
        boost = Boost(GraderRefresher(config.target, walks=config.walks, average=average, seed=config.seed))
    return run_deep(
        Path(out) / run.name, config, target=target, learner=learner_for(run), observers=(average,), boost=boost,
        keep_nets=run.tier == "net", log=log, deadline_s=deadline_s, commit=commit,
    )

# ---------------------------------------------------------------------------
# Grading one run
# ---------------------------------------------------------------------------

def boost_summary(progress: Path, t: int) -> dict:
    """The boost's counts and seconds cumulative through iteration t, last line per t, off `progress.jsonl`.

    `rows`: boosted, skipped and turned-down rows a seat summed over the
    iterations, and the offers each advantage memory has seen at t;
    `seconds`: the boost a seat and the refresh summed, how many refreshes
    ran (lines whose refresh is positive), and the training clock
    (`marks.wall_clock_s`'s sum). Refuses a t the log never reached.
    """
    lines: dict[int, dict] = {}
    for raw in Path(progress).read_text().splitlines():
        line = json.loads(raw)
        if "seconds" in line:
            lines[int(line["t"])] = line
    if t not in lines:
        raise ValueError(f"{progress} has no iteration {t}; it reached {max(lines, default=0)}")
    through = [lines[at] for at in sorted(lines) if at <= t]
    per_seat = lambda field, part: [sum(line[part][field][seat] for line in through) for seat in (0, 1)]  # noqa: E731
    return {
        "rows": {
            "boosted": per_seat("boosted", "rows"),
            "skipped": per_seat("skipped", "rows"),
            "turned_down": per_seat("turned_down", "rows"),
            "advantage": list(lines[t]["rows"]["advantage"]),
        },
        "seconds": {
            "boost": per_seat("boost", "seconds"),
            "refresh": sum(line["seconds"]["refresh"] for line in through),
            "refreshes": sum(1 for line in through if line["seconds"]["refresh"] > 0),
            "iteration": sum(line["seconds"]["iteration"] for line in through),
        },
    }

def leak_summary(strategy: FrozenStrategy, *, game=None) -> dict:
    """Where the strategy's exploitability lives: `analysis.line_profile` over the 141 lines, plus the three stages' sums.

    One `gains_by_row` pass (two grader walks, about three minutes on the
    whole game); the result is what the verdict's by-line figure reads.
    """
    gain, frequency = analysis.gains_by_row(strategy, game=game)
    profile = analysis.line_profile(gain, frequency)
    by_stage = {stage: 0.0 for stage in ("round 1", "draw", "round 2")}
    for line in profile["lines"]:
        by_stage[line["stage"]] += line["exploitability"]
    return {**profile, "by_stage": by_stage}

def grade(
    run: Run,
    run_dir: Path,
    grades_path: Path,
    *,
    marks: Sequence[int] | None = None,
    grade: Callable[[FrozenStrategy], analysis.Grade] = analysis.grade,
    leak: Callable[[FrozenStrategy], dict] = leak_summary,
    leak_at: int = TARGET,
) -> dict:
    """Grade the run's kept marks the file lacks into `grades_path`, keyed `deep/<t>/<column>`; returns the file's contents.

    `marks` lists the marks to consider; None means every kept one. A mark
    the run has not kept is refused by name, as is a run directory whose
    saved aim or seed is not `run`'s. Each entry carries the `run`, the
    `boost` summary through its mark, and at `leak_at` the exact column
    carries the leak by line. The file is written whole and atomically
    after each mark, sorted, so a re-run after a stop grades only what is
    new.
    """
    run_dir, grades_path = Path(run_dir), Path(grades_path)
    kept = grading.kept_marks(run_dir)
    asked = kept if marks is None else sorted(int(m) for m in marks)
    missing = [t for t in asked if t not in kept]
    if missing:
        raise ValueError(f"{run_dir} has kept no mark at {missing}; its marks are {kept}")
    columns = columns_for(run.tier)
    held = dict(grading.read_grades(grades_path))
    for t in asked:
        if all(deep_key(t, column) in held for column in columns):
            continue
        _require_same_run(run, run_dir, t)
        graded = grading.grade_mark(run_dir, t, learner=learner_for(run), columns=columns, grade=grade)
        boost = boost_summary(run_dir / PROGRESS, t)
        for column, entry in graded.items():
            entry = {**entry, "run": {"tier": run.tier, "arm": run.arm, "seed": run.seed, "name": run.name}, "boost": boost}
            if column == "exact" and t == leak_at:
                entry["leak"] = leak(load_strategy(run_dir / grading.FROZEN / f"{mark_name(t)}-exact.npz"))
            held[deep_key(t, column)] = entry
            print(f"{run.name} {deep_key(t, column)}: {entry.get('exploitability', float('nan')):.4f}")
        _write(grades_path, held)
    return dict(sorted(held.items()))

def _require_same_run(run: Run, run_dir: Path, t: int) -> None:
    """Refuse a mark whose saved config is another arm's aim or another seed: the directory was renamed or mixed up."""
    saved = saved_config(run_dir / MARKS / mark_name(t))
    if saved.target != ARMS[run.arm]:
        raise ValueError(f"{run_dir}'s mark {t} was trained under the aim {saved.target!r}, not the arm {run.arm!r}'s {ARMS[run.arm]!r}")
    if saved.seed != run.seed:
        raise ValueError(f"{run_dir}'s mark {t} was trained at seed {saved.seed}, not {run.seed}")

def _write(path: Path, held: Mapping[str, dict]) -> None:
    """The whole file, sorted, through a temp file renamed into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(dict(sorted(held.items())), indent=2) + "\n")
    os.replace(temporary, path)

# ---------------------------------------------------------------------------
# The budget
# ---------------------------------------------------------------------------

def budget(runs: Sequence[Run], *, target: int) -> dict:
    """Hours per run and in all from the measured seconds, and seat 0's offers through `target` against capacity.

    A run with an aim refreshes at t = 1 and every R after (R its spec's),
    the first at `FIRST_REFRESH_S`, the rest at the arm's `REFRESH_S`; a
    plain run never refreshes. `grading_hours` is a grade per column per
    mark plus the leak at the last one, outside `hours`. The offers line is
    the eviction check: the table learner refuses once a memory is full,
    and the pairing with the baseline breaks there; with the pcs arm among
    the runs it counts that arm's boosted rows too, against the first
    run's capacity.
    """
    per_run = {}
    for run in runs:
        seconds = SECONDS_PER_ITERATION[run.tier]
        if run.config.target is None:
            refreshes, s = 0, target * seconds["plain"]
        else:
            refreshes = len(range(1, target + 1, run.config.target.refresh))
            every = REFRESH_S["random" if run.config.target.granularity == "random" else "other"]
            first = every if run.config.target.granularity == "random" else FIRST_REFRESH_S
            s = target * seconds["boosted"] + first + (refreshes - 1) * every
        grading = len(run.config.grid) * len(columns_for(run.tier)) * GRADE_S + LEAK_S
        per_run[run.name] = {"hours": s / 3600, "refreshes": refreshes, "grading_hours": grading / 3600}
    capacity = runs[0].config.capacity if runs else CAPACITY
    boosted = PCS_ROWS_PER_ITERATION if any(_is_pcs(run.arm) for run in runs) else 0
    offers = target * (OFFERS_PER_ITERATION + boosted)
    return {
        "runs": per_run,
        "hours": sum(r["hours"] for r in per_run.values()),
        "grading_hours": sum(r["grading_hours"] for r in per_run.values()),
        "offers_per_seat": offers,
        "capacity": capacity,
        "offers_share_of_capacity": offers / capacity,
    }

# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

def torch_available() -> bool:
    """Whether the net tier can run here: torch importable (the `deep` extra)."""
    return importlib.util.find_spec("torch") is not None

def _ints(text: str) -> list[int]:
    return [int(part) for part in text.split(",") if part]

def parse(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """The command line: the tier, the arms, the seeds, the run's shape, where the runs and grades go."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tier", choices=TIERS, required=True)
    parser.add_argument("--arms", default=",".join(DEFAULT_ARMS), help=f"comma list from {', '.join(ARMS)}")
    parser.add_argument("--seeds", default="0,1,2", help="comma list; one launcher process per seed runs them at once")
    parser.add_argument("--target", type=int, default=TARGET, help="iterations to reach")
    parser.add_argument("--walks", type=int, default=WALKS, help="K walks per seat per iteration")
    parser.add_argument("--workers", type=int, default=8, help="W walk processes")
    parser.add_argument("--capacity", type=int, default=CAPACITY, help="rows per memory")
    parser.add_argument("--device", choices=("cpu", "mps"), default="cpu", help="the net tier's refit device")
    parser.add_argument("--grid", default=",".join(map(str, RACE_GRID)), help="comma list of marks")
    parser.add_argument("--out", type=Path, default=RUNS, help="one run directory per cell under here")
    parser.add_argument("--grades", type=Path, default=GRADES, help="one grade file per run under here")
    parser.add_argument("--dry-run", action="store_true", help="print the matrix and the budget, run nothing")
    parser.add_argument("--grade-only", action="store_true", help="grade the kept marks, train nothing")
    args = parser.parse_args(argv)
    args.arms = [arm for arm in args.arms.split(",") if arm]
    unknown = [arm for arm in args.arms if arm not in ARMS]
    if unknown:
        parser.error(f"unknown arms {unknown}; the arms are {', '.join(ARMS)}")
    args.seeds = _ints(args.seeds)
    args.grid = _ints(args.grid)
    if args.tier == "net" and not torch_available():
        parser.error("the net tier refits a network: run under `uv run --extra deep`")
    return args

def main(argv: Sequence[str] | None = None) -> None:
    args = parse(argv)
    runs = matrix(
        args.tier, args.arms, args.seeds, workers=args.workers, walks=args.walks, device=args.device,
        grid=args.grid, capacity=args.capacity,
    )
    if args.dry_run:
        plan = budget(runs, target=args.target)
        for run in runs:
            cell = plan["runs"][run.name]
            print(f"{run.name}: {cell['hours']:.1f} hours training, {cell['refreshes']} refreshes, {cell['grading_hours']:.1f} hours grading")
        print(f"{len(runs)} runs, {plan['hours']:.1f} hours training and {plan['grading_hours']:.1f} grading, one launcher at a time")
        print(
            f"seat 0 offers about {plan['offers_per_seat']:,} rows through t = {args.target} against a capacity of "
            f"{plan['capacity']:,} ({100 * plan['offers_share_of_capacity']:.0f}%); the table learner refuses a full memory"
        )
        return
    for run in runs:
        if not args.grade_only:
            train(run, args.out, target=args.target, log=print)
        grade(run, args.out / run.name, args.grades / f"{run.name}.json", leak_at=args.target)

if __name__ == "__main__":
    main()
