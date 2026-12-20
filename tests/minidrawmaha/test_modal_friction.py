"""The friction sweep's Modal launcher, loaded without `modal` (as `test_modal_rung3.py` does).

* **Latest table.** An arm resumes from its newest whole `table-<hands>h.npz`; a
  half-copied `.tmp` is never read as one.
* **Segments and the cap.** A call trains segment after segment to the target and
  spawns its own continuation when the next segment would not finish in time.
* **Claims.** `main` skips an arm whose claimed call is still running, and
  `status` names an arm whose call failed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "minidrawmaha" / "modal_friction.py"
ARM = {"name": "cfrplus-mu10-r10k-s0", "rule": "cfr+", "mu": 10.0, "reset_hands": 10_000, "seed": 0}

class FakeApp:
    """`modal.App` whose decorators return the function itself."""

    def __init__(self, name: str) -> None:
        self.name = name

    def function(self, **options):
        return lambda function: function

    def local_entrypoint(self):
        return lambda function: function

@pytest.fixture
def launcher(monkeypatch, tmp_path):
    fake_modal = mock.MagicMock()
    fake_modal.App = FakeApp
    fake_modal.current_function_call_id.return_value = "fc-test"
    fake_modal.exception.TimeoutError = type("ModalTimeoutError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "modal", fake_modal)
    spec = importlib.util.spec_from_file_location("modal_friction_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = tmp_path
    module.volume = mock.MagicMock()
    module.modal = fake_modal
    module.run_arm.spawn = mock.MagicMock(return_value=mock.Mock(object_id="fc-next"))
    clock = {"now": 0.0}
    monkeypatch.setattr(module, "time", mock.Mock(monotonic=lambda: clock["now"], time=lambda: 0.0))
    module.clock = clock
    return module

def table(module, hands: int) -> None:
    directory = module.ROOT / ARM["name"]
    directory.mkdir(exist_ok=True)
    (directory / f"table-{hands}h.npz").write_bytes(b"")

def test_the_latest_table_ignores_half_copied_files(launcher):
    directory = launcher.ROOT / ARM["name"]
    assert launcher.latest_table(directory) is None
    table(launcher, 1_000_000)
    table(launcher, 2_000_000)
    (directory / "table-3000000h.npz.tmp").write_bytes(b"")
    assert launcher.latest_table(directory) == 2_000_000

def test_a_call_trains_to_the_target_segment_by_segment(launcher, monkeypatch):
    table(launcher, 1_000_000)
    done = []

    def train(arm, marks, start, stop):
        done.append((start, stop))
        launcher.clock["now"] += 4 * 3600
        table(launcher, stop)

    monkeypatch.setattr(launcher, "_train_segment", train)
    assert "done at 5,000,000" in launcher.run_arm(ARM, [2_000_000, 5_000_000])
    assert done == [(1_000_000, 2_000_000), (2_000_000, 3_000_000), (3_000_000, 4_000_000),
                    (4_000_000, 5_000_000)]
    launcher.run_arm.spawn.assert_not_called()
    claim = json.loads((launcher.ROOT / ARM["name"] / "claim.json").read_text())
    assert claim["call"] == "fc-test"

def test_a_call_hands_over_before_a_segment_would_cross_the_cap(launcher, monkeypatch):
    table(launcher, 1_000_000)

    def train(arm, marks, start, stop):
        launcher.clock["now"] += 9 * 3600  # 1.25 × 9 h no longer fits after two segments
        table(launcher, stop)

    monkeypatch.setattr(launcher, "_train_segment", train)
    assert "continued" in launcher.run_arm(ARM, [5_000_000])
    assert launcher.latest_table(launcher.ROOT / ARM["name"]) == 3_000_000
    launcher.run_arm.spawn.assert_called_once()
    claim = json.loads((launcher.ROOT / ARM["name"] / "claim.json").read_text())
    assert claim["call"] == "fc-next"

def test_main_skips_an_arm_whose_claimed_call_is_still_running(launcher, monkeypatch):
    directory = launcher.ROOT / ARM["name"]
    directory.mkdir()
    (directory / "claim.json").write_text(json.dumps({"call": "fc-live"}))
    running = mock.MagicMock()
    launcher.modal.FunctionCall.from_id.return_value = running
    for timeout in (TimeoutError, launcher.modal.exception.TimeoutError):
        running.get.side_effect = timeout
        assert launcher.claim_state(directory) == "running"
    running.get.side_effect = RuntimeError("container crashed")
    assert launcher.claim_state(directory) == "failed: container crashed"
    running.get.side_effect = None
    assert launcher.claim_state(directory) == "finished"
    (directory / "claim.json").unlink()
    assert launcher.claim_state(directory) == "unclaimed"

def test_a_call_trains_past_the_sweep_to_a_larger_target(launcher, monkeypatch):
    table(launcher, 5_000_000)
    done = []

    def train(arm, marks, start, stop):
        done.append((start, stop))
        launcher.clock["now"] += 3600
        table(launcher, stop)

    monkeypatch.setattr(launcher, "_train_segment", train)
    assert "done at 7,000,000" in launcher.run_arm(ARM, [5_000_000, 6_000_000, 7_000_000], 7_000_000)
    assert done == [(5_000_000, 6_000_000), (6_000_000, 7_000_000)]

def test_extended_marks_add_one_per_segment_past_the_sweep(launcher):
    assert launcher.marks_to((1_000_000, 5_000_000), 7_000_000) == [1_000_000, 5_000_000, 6_000_000, 7_000_000]
    assert launcher.marks_to((1_000_000, 5_000_000), 5_000_000) == [1_000_000, 5_000_000]

def test_main_spawns_only_the_chosen_rule_to_the_target(launcher, monkeypatch):
    monkeypatch.setattr(launcher, "_remote_claim_state", lambda name: "finished")
    deployed = launcher.modal.Function.from_name.return_value
    deployed.spawn.reset_mock()
    launcher.main(rule="lcfr", target=7_000_000)
    calls = deployed.spawn.call_args_list
    assert calls and all(c.args[0]["rule"] == "lcfr" for c in calls)
    assert all(c.args[2] == 7_000_000 and c.args[1][-2:] == [6_000_000, 7_000_000] for c in calls)

def test_main_refuses_a_rule_no_arm_uses(launcher):
    with pytest.raises(SystemExit, match="cfrplus"):
        launcher.main(rule="cfrplus")
