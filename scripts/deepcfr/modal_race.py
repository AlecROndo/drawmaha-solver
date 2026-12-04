"""The targeted-sampling race on Modal: one container per run, trained and graded on a Volume.

    uv run --with modal modal deploy scripts/deepcfr/modal_race.py                                # once, and after any code change
    uv run --with modal modal run scripts/deepcfr/modal_race.py::launch --tier table --arms all   # every arm × seeds 0, 1, 2
    uv run --with modal modal run scripts/deepcfr/modal_race.py::launch --tier net --arms none,random,line
    uv run --with modal modal run scripts/deepcfr/modal_race.py::status                           # where every run stands
    uv run --with modal modal run scripts/deepcfr/modal_race.py::pull                             # grade files → figures/rung4/targeting/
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
commits the Volume and refreshes a heartbeat in `owner.json`; a second
container on a run with a fresh heartbeat refuses, so a relaunch of a live
cell is harmless and a relaunch of a dead one resumes it.

**One shape for both tiers.** Ten cores and 32 GB: eight walk workers and
the parent, or the net tier's eight refit threads while the workers idle,
with room for two 50M-row advantage memories (1.2 GB each), the policy
memory, the compiled game (1.5 GB) and the grader's walks.

Deploy first: a launch spawns on the DEPLOYED app, whose calls outlive this
terminal. Every launch starts paid containers; only a person starts one
(`scripts/AGENTS.md`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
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
MEMORY_GIB = 32
MODAL_CAP_S = 24 * 3600
DEADLINE_S = MODAL_CAP_S - 3600  # run_deep stops here; the last hour saves and spawns
# A finished run grades on the same container only if it can finish inside
# the cap: ten grades of ~5 min and the leak, about 1.1 h at the net tier.
GRADE_BY_S = MODAL_CAP_S - 2 * 3600
# A live run saves at every mark and every 30 minutes; an hour without a
# heartbeat is a dead container.
STALE_S = 60 * 60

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
    arguments; otherwise it grades every kept mark into the run's grade
    file and releases.
    """
    run = experiment.matrix(tier, [arm], [seed], workers=WORKERS)[0]
    run_dir = _runs() / run.name
    run_dir.mkdir(parents=True, exist_ok=True)
    volume.reload()
    _claim(run_dir)
    volume.commit()
    started = time.monotonic()

    def commit() -> None:
        _beat(run_dir)
        volume.commit()

    reached = experiment.train(run, _runs(), target=target, log=print, deadline_s=DEADLINE_S, commit=commit).t
    if reached < target or time.monotonic() - started > GRADE_BY_S:
        _release(run_dir)
        race_run.spawn(tier, arm, seed, target)
        return reached
    experiment.grade(run, run_dir, _grades() / f"{run.name}.json", leak_at=target)
    _release(run_dir)
    return reached

# ---------------------------------------------------------------------------
# The claim
# ---------------------------------------------------------------------------

def _claim(run_dir: Path) -> None:
    """Take the run in `run_dir`, or raise if another container's heartbeat on it is fresh.

    A heartbeat older than `STALE_S`, or this container's own, is taken: a
    container killed mid-run leaves its heartbeat behind, and Modal's retry
    must be able to resume.
    """
    owner = run_dir / "owner.json"
    if owner.exists():
        held = json.loads(owner.read_text())
        if held["task"] != _task_id() and _now() - held["heartbeat"] < STALE_S:
            raise RuntimeError(f"{run_dir.name} is being trained by {held['task']}")
    _beat(run_dir)

def _beat(run_dir: Path) -> None:
    """Write this container's heartbeat: the claim, refreshed at every save."""
    (run_dir / "owner.json").write_text(json.dumps({"task": _task_id(), "heartbeat": _now()}))

def _release(run_dir: Path) -> None:
    """Drop the claim and commit, so the continuation (or a relaunch) takes the run at once."""
    (run_dir / "owner.json").unlink(missing_ok=True)
    volume.commit()

def _task_id() -> str:
    """This container's Modal task id, the name a claim is held under; never defaulted, so two containers never share one."""
    return os.environ["MODAL_TASK_ID"]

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
    graded = {Path(entry.path).stem for entry in _listdir("grades")}
    for entry in sorted(_listdir("runs"), key=lambda e: e.path):
        name = Path(entry.path).name
        try:
            text = b"".join(volume.read_file(f"runs/{name}/progress.jsonl")).decode()
        except MISSING:
            text = ""
        line = progress(text)
        flag = "graded" if name in graded else ("stopped" if line["stopped"] else "")
        print(f"{name:24s} t = {line['t']:3d}  {line['seconds'] / 3600:5.1f} h  {line['time']}  {flag}")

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
    for entry in volume.listdir("grades"):
        name = Path(entry.path).name
        (out / name).write_bytes(b"".join(volume.read_file(entry.path)))
        names.append(name)
    print(f"{len(names)} grade files → {out}")
    return sorted(names)
