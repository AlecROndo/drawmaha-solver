"""The friction sweep on Modal: each arm resumed from a saved table and run in 1M-hand segments.

    uv run --with modal modal deploy scripts/minidrawmaha/modal_friction.py             # once, and after any code change
    uv run --with modal modal volume put drawmaha-friction runs/friction-10m/<arm>-1000000h.npz <arm>/table-1000000h.npz
    uv run --with modal modal run scripts/minidrawmaha/modal_friction.py::main          # spawn every unfinished arm
    uv run --with modal modal run scripts/minidrawmaha/modal_friction.py::main --rule lcfr --target 20000000   # extend one rule
    uv run --with modal modal run scripts/minidrawmaha/modal_friction.py::status        # where each arm stands
    uv run --with modal modal volume get drawmaha-friction <arm>/ runs/friction-modal/

Deploy first: `main` spawns on the DEPLOYED app, so the calls outlive this terminal.

One container per arm (`friction_sweep.arms()`), one core, because friction is not
parallelised. An arm's state on the `drawmaha-friction` Volume is its tables,
`<arm>/table-<hands>h.npz`; a call resumes from the latest one and trains to the
next segment end (`friction_experiment.py --resume-from`, which continues the
uninterrupted run exactly). Each segment writes into the container's own disk and
is copied to the Volume and committed only when it finishes, as
`<arm>/seg-<hands>h.jsonl`, `.dynamics.jsonl` and the next table. So a container
that dies loses at most the segment it was in, and a rerun repeats that segment
cleanly. Before starting a segment a call checks it can finish inside Modal's
24-hour cap (at 1.25 times its slowest segment so far, or 8 hours before it has
timed one); if not it spawns its own continuation and returns.

Each call writes its id to `<arm>/claim.json` when it starts. `main` skips an arm
whose claimed call is still running, so a second launch never doubles an arm, and
`status` reports a claimed call that failed (a segment's run exiting non-zero
raises, ending the call with no continuation; the arm then waits for a relaunch,
which repeats the failed segment).

The segments continue each run on Modal's x86 CPUs from a table trained on an
Apple CPU, so past 1M a run is the same run statistically, not bit for bit
(`friction_experiment.py`). NumPy in the image is pinned to the local install's
version, so the sampling code is the same.

Measured 2026-09-30 (`modal_rung3.py`): a Modal core walks about 4.4 times slower
than an M5 Pro core, so a 1M-hand segment takes roughly 6–8 hours here.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import modal

APP = "drawmaha-friction"
ROOT = Path("/runs")
EXPERIMENT = Path("/root/friction_experiment.py")
SEGMENT_HANDS = 1_000_000
TARGET_HANDS = 5_000_000
MODAL_CAP_S = 24 * 3600
DEADLINE_S = MODAL_CAP_S - 1800  # room to copy, commit and spawn
FIRST_SEGMENT_GUESS_S = 8 * 3600
# The 1M tables were trained on this machine before tables recorded their run;
# their flags were checked against the launch commands by hand (2026-12-01).
UNRECORDED_HANDS = 1_000_000

app = modal.App(APP)
volume = modal.Volume.from_name(APP, create_if_missing=True)
_HERE = Path(__file__).resolve().parent
image = (
    modal.Image.debian_slim(python_version="3.13")
    .pip_install(f"numpy=={importlib.metadata.version('numpy')}")
    .add_local_python_source("drawmaha_solver")
    .add_local_file(_HERE / "friction_experiment.py", str(EXPERIMENT))
)

# ---------------------------------------------------------------------------
# One arm, segment by segment
# ---------------------------------------------------------------------------

@app.function(image=image, cpu=1.0, memory=6144, timeout=MODAL_CAP_S, volumes={str(ROOT): volume})
def run_arm(arm: dict, marks: list[int], target: int = TARGET_HANDS) -> str:
    """Train one arm from its latest table to `target` hands per seat, a segment at a time.

    In: the arm (`name`, `rule`, `mu`, `reset_hands`, `seed`, as `friction_sweep.Arm`),
    the grading marks and the target, both in hands per seat. Out: a one-line summary.
    Purpose: the container body; it spawns its own continuation when the next
    segment would not finish inside the cap.
    """
    started = time.monotonic()
    slowest: float | None = None
    _claim(ROOT / arm["name"])
    while True:
        volume.reload()
        start = latest_table(ROOT / arm["name"])
        if start is None:
            return f"{arm['name']}: no table on the Volume to resume from"
        if start >= target:
            return f"{arm['name']}: done at {start:,} hands"
        if time.monotonic() - started + 1.25 * (slowest or FIRST_SEGMENT_GUESS_S) > DEADLINE_S:
            successor = run_arm.spawn(arm, marks, target)
            _claim(ROOT / arm["name"], successor.object_id)  # no window where the arm looks free
            return f"{arm['name']}: continued in a new call from {start:,} hands"
        segment_started = time.monotonic()
        stop = min(start + SEGMENT_HANDS, target)
        _train_segment(arm, marks, start, stop)
        slowest = max(slowest or 0.0, time.monotonic() - segment_started)

def _train_segment(arm: dict, marks: list[int], start: int, stop: int) -> None:
    """Run `friction_experiment.py` from `start` to `stop` hands locally, then publish it.

    In: the arm, the marks, and the segment's ends in hands per seat. Out: nothing;
    the segment's records and its end table land on the Volume, committed, only
    once the run exits cleanly. Purpose: a half-finished segment never reaches the
    Volume, so the next call resumes from the last whole one.
    """
    directory = ROOT / arm["name"]
    inside = [m for m in marks if start < m <= stop]
    if not inside or inside[-1] != stop:
        inside.append(stop)
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch)
        names = {"out": f"seg-{stop}h.jsonl", "dynamics": f"seg-{stop}h.dynamics.jsonl",
                 "table": f"table-{stop}h.npz"}
        subprocess.run(
            [sys.executable, str(EXPERIMENT), "--rule", arm["rule"], "--workers", "10",
             "--mu", str(arm["mu"]), "--reset-hands", str(arm["reset_hands"]),
             "--seed", str(arm["seed"]), "--marks", *map(str, inside),
             "--out", str(work / names["out"]), "--dynamics", str(work / names["dynamics"]),
             "--save-table", str(work / names["table"]),
             "--resume-from", str(directory / f"table-{start}h.npz"),
             "--resume-hands", str(start),
             *(["--trust-unrecorded"] if start == UNRECORDED_HANDS else [])],
            check=True,
        )
        for name in names.values():
            shutil.copyfile(work / name, directory / (name + ".tmp"))
            (directory / (name + ".tmp")).rename(directory / name)
    volume.commit()
    print(json.dumps({"arm": arm["name"], "segment_done": stop}), flush=True)

def _claim(directory: Path, call_id: str | None = None) -> None:
    """Record a call (this one by default) as the arm's owner, committed, for `main` and `status`."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "claim.json").write_text(json.dumps(
        {"call": call_id or modal.current_function_call_id(), "at": time.time()}))
    volume.commit()

def claim_state(directory: Path) -> str:
    """Whether the arm's claimed call is "running", "finished", "failed: …" or "unclaimed".

    In: the arm's directory (on the Volume, or a local copy of it). Out: the state
    word. Purpose: `main` must not spawn a second call beside a live one, and
    `status` must show an arm whose call died.
    """
    path = directory / "claim.json"
    if not path.exists():
        return "unclaimed"
    call = modal.FunctionCall.from_id(json.loads(path.read_text())["call"])
    try:
        call.get(timeout=0)
    except (TimeoutError, modal.exception.TimeoutError):  # Modal's is not the builtin
        return "running"
    except Exception as error:  # the call's own failure, re-raised by get()
        return f"failed: {error}"
    return "finished"

def latest_table(directory: Path) -> int | None:
    """The hand count of the newest `table-<hands>h.npz` in `directory`, None when there is none."""
    hands = [int(p.name[len("table-"):-len("h.npz")]) for p in directory.glob("table-*h.npz")]
    return max(hands) if hands else None

# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def _sweep():
    """The local `friction_sweep` module, loaded by path (it is not in the image)."""
    spec = importlib.util.spec_from_file_location("friction_sweep", _HERE / "friction_sweep.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up by name
    spec.loader.exec_module(module)
    return module

def marks_to(base: tuple[int, ...], target: int) -> list[int]:
    """The sweep's marks, then one every segment past its last mark up to `target` (hands per seat).

    Purpose: a run extended past the sweep's end is still graded at every segment end.
    """
    return [*base, *range(base[-1] + SEGMENT_HANDS, target + 1, SEGMENT_HANDS)]

@app.local_entrypoint()
def main(rule: str = "", target: int = TARGET_HANDS) -> None:
    """Spawn one call per arm (only `rule`'s arms when given, e.g. `--rule lcfr`) to `target` hands.

    An arm already at the target returns at once; one with a live call is skipped
    (and stays where it is), so extend a rule only after its arms finished the sweep.
    A rule name no arm uses is refused rather than spawning nothing.
    """
    sweep = _sweep()
    rules = {arm.rule for arm in sweep.arms()}
    if rule and rule not in rules:
        raise SystemExit(f"--rule {rule!r}: the sweep's rules are {sorted(rules)}")
    deployed = modal.Function.from_name(APP, "run_arm")
    marks = marks_to(sweep.MARKS, target)
    for arm in sweep.arms():
        if rule and arm.rule != rule:
            continue
        state = _remote_claim_state(arm.name)
        if state == "running":
            print(f"{arm.name}: a call is already running; skipped")
            continue
        payload = {"name": arm.name, "rule": arm.rule, "mu": arm.mu,
                   "reset_hands": arm.reset_hands, "seed": arm.seed}
        call = deployed.spawn(payload, marks, target)
        print(f"{arm.name}: spawned {call.object_id}")

@app.local_entrypoint()
def status() -> None:
    """Each arm's newest table, its finished segments and its claimed call's state."""
    paths = [Path(entry.path) for entry in volume.listdir("/", recursive=True)]  # one listing
    for arm in _sweep().arms():
        names = [p.name for p in paths if p.parent.name == arm.name]
        tables = sorted(int(n[len("table-"):-len("h.npz")]) for n in names
                        if n.startswith("table-") and n.endswith("h.npz"))
        print(f"{arm.name:24} newest table: {tables[-1] if tables else '—':>9}  segments: "
              f"{sum(n.startswith('seg-') and n.endswith('h.jsonl') for n in names)}  "
              f"call: {_remote_claim_state(arm.name) if 'claim.json' in names else 'unclaimed'}")

def _remote_claim_state(name: str) -> str:
    """`claim_state` for an arm on the Volume, read from this machine."""
    with tempfile.TemporaryDirectory() as scratch:
        local = Path(scratch)
        try:
            (local / "claim.json").write_bytes(b"".join(volume.read_file(f"{name}/claim.json")))
        except FileNotFoundError:
            pass
        return claim_state(local)
