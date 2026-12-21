"""The targeted-sampling race on Modal: one container per run, trained and graded on a Volume.

    uv run --with modal modal deploy scripts/deepcfr/modal_race.py                                # once, and after any code change
    uv run --with modal modal run scripts/deepcfr/modal_race.py::launch --tier table --arms all   # every arm × seeds 0, 1, 2
    uv run --with modal modal run scripts/deepcfr/modal_race.py::launch --tier net --arms none,random,line
    uv run --with modal modal run scripts/deepcfr/modal_race.py::status                           # where every run stands
    uv run --with modal modal run scripts/deepcfr/modal_race.py::pull                             # grade files → figures/rung4/targeting/
    uv run --with modal modal run scripts/deepcfr/modal_race.py::time_arms --arms none,pcs,pcs_b100 # each arm's seconds, one container
    uv run python scripts/deepcfr/targeting_analysis.py --tier table                              # the verdict, from those files alone

`targeting_experiment.py` is the race on this Mac, one run after another;
this script runs the same cells at once, one container each, and changes
nothing about a run: the container calls that script's own `train` and
`grade`, so a cell trained here is the cell the Mac would have trained, at
the same K, W, capacity, grid and seed (W = 8, the Mac's, because the walk
streams are split by worker). The grader-backed refresher
(`targeting_refresh.py`) ships in the image beside it, which is what kept
the race on the Mac until now.

**What runs where.** `race_run` trains one cell under `/runs/runs/<name>/`
on the Volume `drawmaha-race`, the layout `run_deep` writes on a Mac, then
grades its kept marks into `/runs/grades/<name>.json`, the file the Mac's
launcher writes under `figures/rung4/targeting/`. A table run is hours; a
net run is about thirty, past Modal's 24-hour cap, so `run_deep` stops an
hour before it (`DEADLINE_S`), saves, and the container spawns its own
continuation, which resumes from `resume/`. A run that reaches its target
too late to grade inside the cap (`GRADE_BY_S`) hands the grading to a
continuation the same way: it finds the run done and grades. Every save
commits the Volume and refreshes a heartbeat, and so does a thread every
ten minutes while grading, which has no save to beat from and takes about
an hour at the net tier. The heartbeat lives in `owner.json`; a second
container on a run with a fresh heartbeat refuses,
so a relaunch of a live cell is refused and a relaunch of a dead one
resumes it. The claim is advisory, not atomic: it is a read then a write on
a last-writer-wins Volume, so two launches of one cell within a minute of
each other could both take it. The launcher's own continuation releases
before it spawns, so only a hand relaunch can race, and one waits for
`status` to show the run stopped. A crash releases the claim; a
continuation that made no progress raises instead of respawning, so a run
that cannot move never spends containers in a loop.

**One shape for both tiers.** Ten cores and 48 GB: eight walk workers and
the parent, or the net tier's eight refit threads while the workers idle,
with room for two 50M-row advantage memories (24 bytes a row, 1.2 GB each,
`docs/wiki/implementation/deepcfr.md`), the policy memory, the compiled
game (1.5 GB, `modal_rung4.py`'s grader sizing) and the grader's walks.
The December race ran at 32 GB. A pcs arm's memories are 250M rows each and
fill to about 195M and 168M advantage rows and 88M policy rows by t = 200,
about 11 GB touched (the arrays are zeroed lazily, so only filled rows are
paged in), so the pcs dose curve of 2026-12-22 raised the shape to 48 GB, the
Mac's own memory, where the pcs race ran.

Deploy first: a launch spawns on the DEPLOYED app, whose calls outlive this
terminal. Every launch starts paid containers; only a person starts one
(`scripts/AGENTS.md`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import modal

# ---------------------------------------------------------------------------
# The race's own launcher, loaded by path (scripts are not a package)
# ---------------------------------------------------------------------------

def _sibling(name: str):
    """A script from this directory as a module: the container holds it beside this file, as the repo does.

    Registered in `sys.modules` before it runs, since `targeting_experiment`
    defines a dataclass whose string annotations resolve through its module.
    """
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

experiment = _sibling("targeting_experiment")
HERE = Path(__file__).parent

# ---------------------------------------------------------------------------
# The app, its Volume and the container
# ---------------------------------------------------------------------------

APP = "drawmaha-race"  # the deployed app's name, and its Volume's
ROOT = Path("/runs")  # the Volume's mount point
WORKERS = 8  # the Mac's W: the walk streams are split by worker, so W is part of a cell
CPU = 10
MEMORY_GIB = 48  # 32 held the December arms; a pcs arm banks ~360M advantage rows and ~88M policy rows by t = 200
MODAL_CAP_S = 24 * 3600
DEADLINE_S = MODAL_CAP_S - 3600  # run_deep stops here; the last hour saves and spawns
# A finished run grades on the same container only if it can finish inside
# the cap: at the net tier 5 marks × 3 columns × ~4.5 min and the ~3 min
# leak, about 1.2 h (the table tier's 5 × 2 is about 0.8 h); 2 h leaves room.
GRADE_BY_S = MODAL_CAP_S - 2 * 3600
# A live run beats at every save: each mark and every `DeepConfig.save_every_s`
# (30 min), but only at an iteration's end, and a random-arm refresh inside
# one iteration is about an hour on Modal (the Mac's 17 min × ~3.6). Three
# hours without a heartbeat is a dead container.
STALE_S = 3 * 3600
BEAT_S = 10 * 60  # the heartbeat's period while grading, well inside STALE_S

app = modal.App(APP)
volume = modal.Volume.from_name(APP, create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.2", "matplotlib==3.11.1")
    .pip_install("torch==2.14.1", extra_index_url="https://download.pytorch.org/whl/cpu")
    .add_local_python_source("drawmaha_solver")
    .add_local_file(HERE / "targeting_experiment.py", "/root/targeting_experiment.py")
    .add_local_file(HERE / "targeting_refresh.py", "/root/targeting_refresh.py")
)

def _runs() -> Path:
    """Where the run directories live on the Volume."""
    return ROOT / "runs"

def _grades() -> Path:
    """Where the grade files live on the Volume, one per run, as under figures/rung4/targeting/."""
    return ROOT / "grades"

# What the Volume raises for a path not written yet: Modal's own error, not the builtin.
MISSING = (FileNotFoundError, modal.exception.NotFoundError)

def _now() -> float:
    """Wall-clock seconds: the heartbeat's clock, a function so the tests can fix it."""
    return time.time()

# ---------------------------------------------------------------------------
# Launching
# ---------------------------------------------------------------------------

@app.local_entrypoint()
def launch(tier: str = "table", arms: str = "all", seeds: str = "0,1,2", target: int = experiment.TARGET) -> None:
    """Spawn one `race_run` per (arm, seed) on the deployed app, seed-major; re-run to resume.

    `arms` is a comma list or `all` (every arm in `experiment.ARMS`, the
    round-two line included). The cells are built here first, so an unknown
    tier or arm is refused on this machine and never starts a container.
    """
    names = list(experiment.ARMS) if arms == "all" else [arm for arm in arms.split(",") if arm]
    cells = experiment.matrix(tier, names, [int(s) for s in seeds.split(",") if s], workers=WORKERS)
    spawn = modal.Function.from_name(APP, "race_run").spawn
    for run in cells:
        spawn(run.tier, run.arm, run.seed, target)
        print(f"{run.name}: launched toward {target} iterations")

# ---------------------------------------------------------------------------
# The container
# ---------------------------------------------------------------------------

@app.function(image=image, cpu=CPU, memory=MEMORY_GIB * 1024, timeout=MODAL_CAP_S, volumes={str(ROOT): volume})
def race_run(tier: str, arm: str, seed: int, target: int) -> int:
    """Train one cell toward `target`, then grade it; returns the iteration it stopped at.

    Claims the run first and refuses one another container holds. Stopped
    by the deadline, or finished too late to grade inside the cap, it
    releases the claim and spawns its own continuation with the same
    arguments, unless it made no progress, which raises; otherwise it grades
    every kept mark into the run's grade file under a heartbeat and
    releases. Any crash once the claim is committed releases it before it propagates.
    """
    run = experiment.matrix(tier, [arm], [seed], workers=WORKERS)[0]
    run_dir = _runs() / run.name
    run_dir.mkdir(parents=True, exist_ok=True)
    volume.reload()
    _claim(run_dir)
    volume.commit()
    started, before = time.monotonic(), _reached(run_dir)

    def commit() -> None:
        _beat(run_dir)
        volume.commit()

    try:
        reached = experiment.train(run, _runs(), target=target, log=print, deadline_s=DEADLINE_S, commit=commit).t
        if reached < target and reached <= before:
            raise RuntimeError(
                f"{run.name} stopped at t = {reached} without finishing an iteration past t = {before} "
                "(deadline or signal): not respawning; relaunch by hand once the cause is known"
            )
        if reached < target or time.monotonic() - started > GRADE_BY_S:
            _release(run_dir)
            race_run.spawn(tier, arm, seed, target)
            return reached
        with _heartbeat(run_dir):
            experiment.grade(run, run_dir, _grades() / f"{run.name}.json", leak_at=target)
    except BaseException:
        try:
            _release(run_dir)
        except Exception as error:  # a failed release must not hide why the run failed
            print(f"{run.name}: release failed after the run raised: {error!r}")
        raise
    try:
        _release(run_dir)
    except Exception as error:  # the grade is on the Volume already (the heartbeat's last commit); a stale claim lapses
        print(f"{run.name}: release failed after grading: {error!r}")
    return reached

def _reached(run_dir: Path) -> int:
    """The last iteration the run's progress log records, 0 before its first: what a continuation must improve on."""
    log = run_dir / experiment.PROGRESS
    return progress(log.read_text())["t"] if log.exists() else 0

# ---------------------------------------------------------------------------
# The claim
# ---------------------------------------------------------------------------

def _claim(run_dir: Path) -> None:
    """Take the run in `run_dir`, or raise if another container's heartbeat on it is fresh.

    A heartbeat older than `STALE_S`, or this call's own, is taken: Modal
    restarts a preempted input under the same call, which resumes at once,
    and a heartbeat left by a container killed outright lapses for a relaunch
    by hand.
    """
    owner = run_dir / "owner.json"
    if owner.exists():
        held = json.loads(owner.read_text())
        if held["task"] != _task_id() and _now() - held["heartbeat"] < STALE_S:
            raise RuntimeError(f"{run_dir.name} is being trained by {held['task']}")
    _beat(run_dir)

def _beat(run_dir: Path) -> None:
    """Write this container's heartbeat: the claim, refreshed at every save; atomic, so a reader never sees half a file."""
    temporary = run_dir / "owner.json.tmp"
    temporary.write_text(json.dumps({"task": _task_id(), "heartbeat": _now()}))
    os.replace(temporary, run_dir / "owner.json")

@contextmanager
def _heartbeat(run_dir: Path, every_s: float = BEAT_S):
    """Beat and commit every `every_s` seconds on a daemon thread for the body's duration, and once at its end.

    Grading has no save to beat from: without this the claim lapses during a
    net run's hour of grading, and the grade file's per-mark writes reach
    the Volume only at the release, so a death mid-grade would lose them.
    """
    done = threading.Event()

    def beat() -> None:
        while not done.wait(every_s):
            try:
                _beat(run_dir)
                volume.commit()
            except Exception as error:  # one failed beat must not end them all and lapse the claim
                print(f"{run_dir.name}: heartbeat failed, retrying in {every_s:.0f} s: {error!r}")

    thread = threading.Thread(target=beat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()
        try:
            _beat(run_dir)
            volume.commit()
        except Exception as error:  # never mask the body's own error; a lost grade is re-graded on relaunch
            print(f"{run_dir.name}: final heartbeat failed: {error!r}")

def _release(run_dir: Path) -> None:
    """Drop the claim and commit, so the continuation (or a relaunch) takes the run at once."""
    (run_dir / "owner.json").unlink(missing_ok=True)
    volume.commit()

def _task_id() -> str:
    """The Modal function call this container serves: the name a claim is held under.

    The call id, not the container's task id: Modal restarts a preempted
    input in a new container under the same call, and keyed by container
    that restart found the dead container's fresh heartbeat and refused
    (five preemptions in the race's first three hours on 2026-12-03 left
    four cells stopped). A continuation or a relaunch is a new call.
    """
    return modal.current_function_call_id()

# ---------------------------------------------------------------------------
# Timing: every config on one container
# ---------------------------------------------------------------------------

# Seconds per iteration differ between Modal hosts, and the Mac shares its
# cores with whatever else runs. A cost multiple — a pcs iteration over a
# plain one — needs both iterations on the same hardware with nothing beside
# them, so one container trains each config for a few iterations, one after
# another, and keeps only the progress logs. Grades come from the race cells;
# the timing runs are never graded.

@app.local_entrypoint()
def time_arms(arms: str = "none,pcs", seed: int = 0, target: int = 20) -> None:
    """Spawn one `timing_run` on the deployed app for a comma list of arms; re-run to finish the ones not yet timed."""
    experiment.matrix("table", [arm for arm in arms.split(",") if arm], [seed], workers=WORKERS)  # refuse a bad arm here
    modal.Function.from_name(APP, "timing_run").spawn(arms, seed, target)
    print(f"timing {arms} at seed {seed} for {target} iterations each, on one container")

@app.function(image=image, cpu=CPU, memory=MEMORY_GIB * 1024, timeout=MODAL_CAP_S, volumes={str(ROOT): volume})
def timing_run(arms: str, seed: int, target: int) -> list[str]:
    """Train each arm for `target` table iterations on this one container; keep each progress log, drop each run.

    In: a comma list of arms, a seed, the iterations per arm (about 20).
    Out: the arms timed by this call, in order. Each arm's log lands at
    `/runs/timing/<arm>-s<seed>.jsonl` with every iteration's seconds by
    stage, which is all the cost multiples need; its run directory (memories
    of a few GB) is deleted once the log is kept. An arm whose log already
    exists is skipped, so a relaunch resumes. Every arm is checked before the
    first trains, so a typo costs no container time.
    """
    names = [arm for arm in arms.split(",") if arm]
    runs = experiment.matrix("table", names, [seed], workers=WORKERS, grid=(target,))
    timing = ROOT / "timing"
    (timing / "runs").mkdir(parents=True, exist_ok=True)
    volume.reload()
    done = []
    for arm, run in zip(names, runs):
        kept = timing / f"{arm}-s{seed}.jsonl"
        if kept.exists():
            continue
        run_dir = timing / "runs" / run.name
        shutil.rmtree(run_dir, ignore_errors=True)  # a half-timed arm restarts, since its clock was interrupted
        experiment.train(run, timing / "runs", target=target, log=print)
        shutil.copyfile(run_dir / experiment.PROGRESS, kept)
        shutil.rmtree(run_dir)
        volume.commit()
        done.append(arm)
    return done

# ---------------------------------------------------------------------------
# Status and pull
# ---------------------------------------------------------------------------

def progress(text: str) -> dict:
    """A run's `progress.jsonl` → its last iteration, the training seconds through it, and whether it last stopped.

    `seconds` sums each iteration's own clock, last line per t (a resumed
    iteration is logged again), as `marks.wall_clock_s` does.
    """
    per_t: dict[int, float] = {}
    stopped, stamp = False, None
    for raw in text.splitlines():
        line = json.loads(raw)
        stamp = line.get("time", stamp)
        if "seconds" in line:
            per_t[int(line["t"])] = float(line["seconds"]["iteration"])
            stopped = False
        elif line.get("stopped"):
            stopped = True
    return {"t": max(per_t, default=0), "seconds": sum(per_t.values()), "stopped": stopped, "time": stamp}

@app.local_entrypoint()
def status() -> None:
    """Print every run on the Volume: its iteration, its training hours, whether it last stopped, whether it is graded."""
    graded = {Path(entry.path).stem: _marks_graded(entry.path) for entry in _listdir("grades")}
    for entry in sorted(_listdir("runs"), key=lambda e: e.path):
        name = Path(entry.path).name
        try:
            text = b"".join(volume.read_file(f"runs/{name}/progress.jsonl")).decode()
        except MISSING:
            text = ""
        line = progress(text)
        flag = f"graded {graded[name]}/{len(experiment.RACE_GRID)}" if name in graded else ("stopped" if line["stopped"] else "")
        print(f"{name:24s} t = {line['t']:3d}  {line['seconds'] / 3600:5.1f} h  {line['time']}  {flag}")

def _marks_graded(path: str) -> int:
    """How many marks a grade file on the Volume holds: it is written mark by mark, so a run still grading shows fewer than five."""
    held = json.loads(b"".join(volume.read_file(path)))
    return len({key.split("/")[1] for key in held})

def _listdir(path: str) -> list:
    """The Volume's entries under `path`, or none before the first run has written it."""
    try:
        return list(volume.listdir(path))
    except MISSING:
        return []

@app.local_entrypoint()
def pull(dest: str = str(experiment.GRADES)) -> list[str]:
    """Copy every grade file off the Volume into `dest`, where `targeting_analysis.py` reads them; returns their names."""
    out = Path(dest)
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for entry in _listdir("grades"):
        name = Path(entry.path).name
        (out / name).write_bytes(b"".join(volume.read_file(entry.path)))
        names.append(name)
    print(f"{len(names)} grade files → {out}")
    return sorted(names)
