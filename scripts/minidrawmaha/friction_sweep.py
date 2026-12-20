"""The 5M-hand friction sweep: sixteen arms of `friction_experiment.py`, one process each.

    caffeinate -i uv run python scripts/minidrawmaha/friction_sweep.py --out runs/friction-10m

Why these arms. The 1M-hand runs (figures/rung3/friction_mini.jsonl) left four open
questions, and each arm answers one of them at 5M hands per seat:

- Does the late gain at μ = 10 grow, hold or vanish? μ = 0 against μ = 10 under CFR+
  and LCFR, at the 10k-hand reset the 1M runs used.
- Does the reset period matter? μ = 10 at half (5k) and double (20k) that reset.
- Where between "helps late" (μ = 10) and "hurts" (μ = 100) does it turn? μ = 3 and μ = 30.
- Is a 2–4% gap bigger than seed noise? μ = 0 and μ = 10 again on seed 1, paired.

W = 10 throughout: W = 100 tracked W = 10 within 1.6% at 1M. Every arm writes its
grades, its dynamics log and its table at 1M and 5M hands under `--out`.
(The sweep first ran to 10M on this machine; it was cut to 5M on 2026-12-01 and
moved to Modal from the 1M tables: `modal_friction.py`.)
Each process needs about 0.6 GB, plus 1.5 GB while it grades; sixteen fit in 48 GB.
Launches and waits; `--dry-run` prints the commands instead. Stopping the launcher
stops every arm, and a rerun needs a fresh `--out` (an arm never appends to old files).
"""

from __future__ import annotations

import argparse
import os
import shlex
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

SCRIPT = Path(__file__).with_name("friction_experiment.py")
MARKS = (50_000, 100_000, 250_000, 500_000, 1_000_000, 1_500_000, 2_000_000, 2_500_000,
         3_000_000, 4_000_000, 5_000_000)
SAVES = (1_000_000, 5_000_000)

@dataclass(frozen=True, slots=True)
class Arm:
    """One run of the sweep: inner rule, friction strength μ, reset period, seed."""

    rule: str
    mu: float
    reset_hands: int = 10_000
    seed: int = 0

    @property
    def name(self) -> str:
        """File stem, e.g. `cfrplus-mu10-r10k-s0`."""
        rule = "cfrplus" if self.rule == "cfr+" else self.rule
        return f"{rule}-mu{self.mu:g}-r{self.reset_hands // 1000}k-s{self.seed}"

def arms() -> list[Arm]:
    """The sixteen arms, controls first; see the module docstring for what each answers."""
    out: list[Arm] = []
    for rule in ("cfr+", "lcfr"):
        out += [Arm(rule, 0.0), Arm(rule, 0.0, seed=1)]
        out += [Arm(rule, 10.0, reset) for reset in (5_000, 10_000, 20_000)]
        out += [Arm(rule, 10.0, seed=1), Arm(rule, 3.0), Arm(rule, 30.0)]
    return out

def command(arm: Arm, out: Path) -> list[str]:
    """The `friction_experiment.py` command line for one arm writing under `out`."""
    stem = out / arm.name
    return [sys.executable, str(SCRIPT), "--rule", arm.rule, "--workers", "10",
            "--mu", f"{arm.mu:g}", "--reset-hands", str(arm.reset_hands),
            "--seed", str(arm.seed), "--marks", *map(str, MARKS),
            "--out", f"{stem}.jsonl", "--dynamics", f"{stem}.dynamics.jsonl",
            "--save-table", f"{stem}.npz", "--save-at", *map(str, SAVES)]

def main() -> None:
    """Start every arm as its own process, logging to `<out>/<arm>.log`, and wait.

    A failed arm is reported by name as soon as it exits, not after the others finish.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    if args.dry_run:
        for arm in arms():
            print(shlex.join(command(arm, args.out)))
        return
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # unwind into `finally` too
    running: dict[str, subprocess.Popen] = {}
    failed = []
    try:
        for arm in arms():
            with (args.out / f"{arm.name}.log").open("w") as log:
                running[arm.name] = subprocess.Popen(
                    command(arm, args.out), stdout=log, stderr=subprocess.STDOUT, env=env)
        while running:
            for name, proc in list(running.items()):
                if proc.poll() is not None:
                    del running[name]
                    if proc.returncode != 0:
                        failed.append(name)
                        print(f"{name} exited {proc.returncode}; see {name}.log", flush=True)
            time.sleep(30)
    finally:  # Ctrl-C, SIGTERM or a crash of the launcher takes the arms down with it
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # a second SIGTERM must not cut cleanup short
        for proc in running.values():
            proc.terminate()
        for proc in running.values():
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                proc.kill()
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")

if __name__ == "__main__":
    main()
