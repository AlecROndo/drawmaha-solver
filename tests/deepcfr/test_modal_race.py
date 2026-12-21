"""The race's Modal launcher without Modal: the launch, the claim, the train-then-grade container, the pull.

`scripts/deepcfr/modal_race.py` imports `modal` at the top, so the module is
loaded with a stand-in whose decorators hand the functions back unchanged,
as `tests/deepcfr/test_modal_rung4.py` does (restated: test modules never
import one another). Training and grading are `targeting_experiment`'s own
`train` and `grade`, tested there; here they are stubbed, and what is tested
is the launcher's bookkeeping around them: a bad arm refused before any
spawn, one container per cell, a live claim refused, a run past the deadline
handed to a continuation instead of graded, a finished run graded into the
Volume's grade directory, and the pull writing those files where
`targeting_analysis.py` reads them.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deepcfr" / "modal_race.py"
NOW = 1_000_000.0


class FakeApp:
    """`modal.App` whose decorators return the function itself."""

    def __init__(self, name: str) -> None:
        self.name = name

    def function(self, **options):
        return lambda function: function

    def local_entrypoint(self):
        return lambda function: function


@pytest.fixture
def race(monkeypatch, tmp_path):
    """The launcher loaded under a stand-in `modal`, its Volume root moved to a temp dir and its clock fixed."""
    fake_modal = mock.MagicMock()
    fake_modal.App = FakeApp
    fake_modal.exception.NotFoundError = type("NotFoundError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "modal", fake_modal)
    spec = importlib.util.spec_from_file_location("modal_race_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "_now", lambda: NOW)
    module.modal.current_function_call_id = lambda: "ta-me"
    yield module
    sys.modules.pop(spec.name, None)


# ---------------------------------------------------------------------------
# Launching
# ---------------------------------------------------------------------------


def test_launch_spawns_one_container_per_cell_seed_major(race):
    spawned = []
    race.modal.Function.from_name.return_value.spawn.side_effect = lambda *a: spawned.append(a)
    race.launch(tier="table", arms="none,line", seeds="0,1", target=200)
    assert spawned == [
        ("table", "none", 0, 200),
        ("table", "line", 0, 200),
        ("table", "none", 1, 200),
        ("table", "line", 1, 200),
    ]


def test_launch_all_means_every_arm_including_the_round_two_line(race):
    spawned = []
    race.modal.Function.from_name.return_value.spawn.side_effect = lambda *a: spawned.append(a)
    race.launch(tier="table", arms="all", seeds="0", target=200)
    assert [arm for _, arm, _, _ in spawned] == list(race.experiment.ARMS)
    assert "line_r2" in race.experiment.ARMS


def test_launch_refuses_an_unknown_arm_before_any_spawn(race):
    with pytest.raises(ValueError, match="exact"):
        race.launch(tier="table", arms="none,exact", seeds="0", target=200)
    race.modal.Function.from_name.return_value.spawn.assert_not_called()


# ---------------------------------------------------------------------------
# The claim
# ---------------------------------------------------------------------------


def test_a_fresh_claim_by_another_container_is_refused_and_a_stale_one_taken(race, tmp_path):
    run_dir = tmp_path / "table-line-s0"
    run_dir.mkdir()
    (run_dir / "owner.json").write_text(json.dumps({"task": "ta-other", "heartbeat": NOW - 60}))
    with pytest.raises(RuntimeError, match="ta-other"):
        race._claim(run_dir)
    (run_dir / "owner.json").write_text(json.dumps({"task": "ta-other", "heartbeat": NOW - race.STALE_S - 1}))
    race._claim(run_dir)
    assert json.loads((run_dir / "owner.json").read_text()) == {"task": "ta-me", "heartbeat": NOW}


def test_a_preempted_containers_restart_takes_its_own_fresh_claim(race, tmp_path):
    """Modal restarts a preempted input in a new container under the same call id; the claim must not lock it out."""
    run_dir = tmp_path / "table-line-s0"
    run_dir.mkdir()
    (run_dir / "owner.json").write_text(json.dumps({"task": "ta-me", "heartbeat": NOW - 60}))
    race._claim(run_dir)
    assert json.loads((run_dir / "owner.json").read_text())["task"] == "ta-me"


# ---------------------------------------------------------------------------
# The container: train, then grade or continue
# ---------------------------------------------------------------------------


def stub_experiment(race, monkeypatch, *, reached: int):
    """`train` returns a run at `reached`; `grade` records its call. Returns the call log."""
    calls = []

    def train(run, out, *, target, log, deadline_s, commit):
        calls.append(("train", run.name, out, target, deadline_s))
        commit()
        return SimpleNamespace(t=reached)

    def grade(run, run_dir, grades_path, *, leak_at):
        calls.append(("grade", run.name, run_dir, grades_path, leak_at))

    monkeypatch.setattr(race.experiment, "train", train)
    monkeypatch.setattr(race.experiment, "grade", grade)
    return calls


def test_a_run_that_reaches_its_target_is_graded_into_the_volumes_grade_directory(race, monkeypatch, tmp_path):
    calls = stub_experiment(race, monkeypatch, reached=200)
    race.race_run = mock.MagicMock(side_effect=race.race_run)
    assert race.race_run("table", "line", 0, 200) == 200
    assert calls == [
        ("train", "table-line-s0", tmp_path / "runs", 200, race.DEADLINE_S),
        ("grade", "table-line-s0", tmp_path / "runs" / "table-line-s0", tmp_path / "grades" / "table-line-s0.json", 200),
    ]
    assert not (tmp_path / "runs" / "table-line-s0" / "owner.json").exists()  # released
    race.race_run.spawn.assert_not_called()


def test_a_run_stopped_by_the_deadline_spawns_its_continuation_and_is_not_graded(race, monkeypatch, tmp_path):
    calls = stub_experiment(race, monkeypatch, reached=120)
    race.race_run = mock.MagicMock(side_effect=race.race_run)
    assert race.race_run("net", "none", 1, 200) == 120
    assert [c[0] for c in calls] == ["train"]
    race.race_run.spawn.assert_called_once_with("net", "none", 1, 200)


def test_a_run_finished_too_late_to_grade_hands_the_grading_to_a_continuation(race, monkeypatch, tmp_path):
    calls = stub_experiment(race, monkeypatch, reached=200)
    clock = {"now": 0.0}
    train = race.experiment.train

    def slow_train(*args, **kwargs):
        clock["now"] = race.GRADE_BY_S + 1  # training ate the hours grading needed
        return train(*args, **kwargs)

    monkeypatch.setattr(race.experiment, "train", slow_train)
    monkeypatch.setattr(race.time, "monotonic", lambda: clock["now"])
    race.race_run = mock.MagicMock(side_effect=race.race_run)
    race.race_run("net", "line", 2, 200)
    assert [c[0] for c in calls] == ["train"]
    race.race_run.spawn.assert_called_once_with("net", "line", 2, 200)


def test_a_continuation_that_made_no_progress_is_not_respawned(race, monkeypatch, tmp_path):
    """A container stopped before a single new iteration would otherwise respawn paid containers forever."""
    stub_experiment(race, monkeypatch, reached=120)
    run_dir = tmp_path / "runs" / "net-none-s1"
    run_dir.mkdir(parents=True)
    (run_dir / "progress.jsonl").write_text(json.dumps({"t": 120, "seconds": {"iteration": 1.0}}) + "\n")
    race.race_run = mock.MagicMock(side_effect=race.race_run)
    with pytest.raises(RuntimeError, match="without finishing an iteration"):
        race.race_run("net", "none", 1, 200)
    race.race_run.spawn.assert_not_called()
    assert not (run_dir / "owner.json").exists()


@pytest.mark.parametrize("failing", ["train", "grade"])
def test_a_crash_in_training_or_grading_releases_the_claim(race, monkeypatch, tmp_path, failing):
    """Without the release, a relaunch would be refused for an hour by the dead container's own claim."""
    stub_experiment(race, monkeypatch, reached=200)

    def boom(*args, **kwargs):
        raise OSError("disk")

    monkeypatch.setattr(race.experiment, failing, boom)
    with pytest.raises(OSError):
        race.race_run("table", "line", 0, 200)
    assert not (tmp_path / "runs" / "table-line-s0" / "owner.json").exists()


def test_the_heartbeat_beats_and_commits_while_grading(race, monkeypatch, tmp_path):
    """Grading a net run takes about an hour with no save to beat from; the thread keeps the claim and the partial grades."""
    run_dir = tmp_path / "table-line-s0"
    run_dir.mkdir()
    commits = []
    race.volume.commit.side_effect = lambda: commits.append((run_dir / "owner.json").exists())
    with race._heartbeat(run_dir, every_s=0.01):
        race.time.sleep(0.1)
    assert len(commits) >= 3 and all(commits)


def test_a_failed_beat_does_not_stop_the_heartbeat(race, tmp_path):
    run_dir = tmp_path / "table-line-s0"
    run_dir.mkdir()
    outcomes = iter([OSError("volume busy")] + [None] * 100)

    def commit():
        outcome = next(outcomes)
        if outcome is not None:
            raise outcome
        commits.append(1)

    commits = []
    race.volume.commit.side_effect = commit
    with race._heartbeat(run_dir, every_s=0.01):
        race.time.sleep(0.1)
    assert len(commits) >= 2


def test_a_failed_final_beat_does_not_mask_the_bodys_error(race, tmp_path):
    run_dir = tmp_path / "table-line-s0"
    run_dir.mkdir()
    race.volume.commit.side_effect = OSError("commit failed")
    with pytest.raises(ValueError, match="grading broke"):
        with race._heartbeat(run_dir, every_s=60):
            raise ValueError("grading broke")


def test_a_failed_release_does_not_hide_the_runs_own_error(race, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("the real error")

    monkeypatch.setattr(race.experiment, "train", boom)
    race.volume.commit.side_effect = [None, OSError("commit failed")]
    with pytest.raises(ValueError, match="the real error"):
        race.race_run("table", "line", 0, 200)


# ---------------------------------------------------------------------------
# Status and pull
# ---------------------------------------------------------------------------


def test_progress_reads_the_last_iteration_and_whether_it_stopped(race):
    text = "\n".join(
        [
            json.dumps({"t": 1, "seconds": {"iteration": 9.0}, "time": "a"}),
            json.dumps({"t": 2, "seconds": {"iteration": 9.5}, "time": "b"}),
            json.dumps({"stopped": True, "t": 2, "time": "c"}),
        ]
    )
    assert race.progress(text) == {"t": 2, "seconds": 18.5, "stopped": True, "time": "c"}
    assert race.progress("") == {"t": 0, "seconds": 0.0, "stopped": False, "time": None}


def test_pull_writes_every_grade_file_where_the_analysis_reads_them(race, tmp_path):
    files = {"table-none-s0.json": b'{"a": 1}\n', "table-line-s0.json": b'{"b": 2}\n'}
    race.volume.listdir.return_value = [SimpleNamespace(path=f"grades/{name}") for name in files]
    race.volume.read_file.side_effect = lambda path: iter([files[Path(path).name]])
    dest = tmp_path / "figures"
    assert race.pull(dest=str(dest)) == sorted(files)
    assert {p.name: p.read_bytes() for p in dest.iterdir()} == files


def test_marks_graded_counts_distinct_marks_not_entries(race):
    held = {"deep/10/exact": {}, "deep/10/current": {}, "deep/20/exact": {}, "deep/20/current": {}}
    race.volume.read_file.side_effect = lambda path: iter([json.dumps(held).encode()])
    assert race._marks_graded("grades/table-line-s0.json") == 2


def test_pull_before_any_grade_reports_none(race, tmp_path):
    race.volume.listdir.side_effect = race.modal.exception.NotFoundError("grades")
    assert race.pull(dest=str(tmp_path / "figures")) == []


# ---------------------------------------------------------------------------
# Timing: every config on one container
# ---------------------------------------------------------------------------


def stub_timed_train(race, monkeypatch):
    """`train` writes a two-line progress log into the run's directory and records its call. Returns the call log."""
    calls = []

    def train(run, out, *, target, log):
        calls.append((run.name, out, target, run.config.grid))
        run_dir = out / run.name
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / race.experiment.PROGRESS).write_text(
            "\n".join(json.dumps({"t": t, "seconds": {"iteration": 1.0}}) for t in (1, 2))
        )
        return SimpleNamespace(t=target)

    monkeypatch.setattr(race.experiment, "train", train)
    return calls


def test_timing_trains_each_arm_on_one_container_keeps_its_log_and_drops_its_run(race, monkeypatch, tmp_path):
    calls = stub_timed_train(race, monkeypatch)
    done = race.timing_run("none,pcs_b100", 0, 20)
    assert [c[0] for c in calls] == ["table-none-s0", "table-pcs_b100-s0"]
    assert all(c[1] == tmp_path / "timing" / "runs" and c[2] == 20 and c[3] == (20,) for c in calls)
    assert done == ["none", "pcs_b100"]
    for arm in done:
        assert len((tmp_path / "timing" / f"{arm}-s0.jsonl").read_text().splitlines()) == 2
    assert not list((tmp_path / "timing" / "runs").iterdir())  # each run directory removed once its log is kept


def test_timing_skips_an_arm_already_timed_and_refuses_an_unknown_one_before_training(race, monkeypatch, tmp_path):
    calls = stub_timed_train(race, monkeypatch)
    (tmp_path / "timing").mkdir()
    (tmp_path / "timing" / "none-s0.jsonl").write_text("{}")
    assert race.timing_run("none,pcs", 0, 20) == ["pcs"]
    assert [c[0] for c in calls] == ["table-pcs-s0"]
    with pytest.raises(ValueError, match="arm must be one of"):
        race.timing_run("pcs,nope", 0, 20)
    assert len(calls) == 1
