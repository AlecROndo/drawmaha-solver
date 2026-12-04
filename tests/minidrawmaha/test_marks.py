"""The mark grader with a learner and a column set: the table tier's case, and the helpers.

The net tier's case (every column, `NetLearner`, torch) stays in
`tests/deepcfr/test_modal_rung4.py`, which grades through the Modal script's
old names. Here the grader is stubbed, as there: the real one is two minutes
a call.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from drawmaha_solver.deepcfr.average import ExactAverage
from drawmaha_solver.deepcfr.table_learner import TableLearner
from drawmaha_solver.deepcfr.train import MARKS, PROGRESS, STATE, DeepConfig, mark_name, run_deep
from drawmaha_solver.minidrawmaha.answer import marks
from drawmaha_solver.minidrawmaha.answer.strategy import load_strategy

TINY = DeepConfig(seed=9, walks=20, workers=0, capacity=100_000, grid=(1, 2))

def a_table_run(out: Path) -> list[str]:
    lines: list[str] = []
    run_deep(
        out, TINY, target=2, learner=TableLearner(capacity=TINY.capacity), observers=(ExactAverage(),),
        log=lines.append, keep_nets=False,
    )
    return lines

def fake_grader():
    graded = []

    def grade(strategy):
        graded.append(strategy)
        return {"br0": 0.0, "br1": 0.0, "exploitability": float(len(graded)), "value_p0": 0.0}

    return graded, grade

def test_grade_mark_with_a_table_learner_grades_the_exact_average_and_the_current_iterate(tmp_path):
    lines = a_table_run(tmp_path)
    graded, grade = fake_grader()
    result = marks.grade_mark(tmp_path, 2, learner=TableLearner(capacity=TINY.capacity), columns=marks.TABLE_COLUMNS, grade=grade)
    assert list(result) == ["exact", "current"]
    assert [s.info.column for s in graded] == ["exact", "current"]
    assert all(s.info.rule == "deep" and s.info.iteration == 2 and s.info.seed == 9 for s in graded)
    clock = sum(json.loads(l)["seconds"]["iteration"] for l in lines if l.startswith("{") and "seconds" in l)
    for column, entry in result.items():
        assert entry["hands_per_seat"] == 2 * 20
        assert entry["config"] == marks.config_record(TINY)
        assert entry["wall_clock_s"] == pytest.approx(clock)
        assert entry["grade_s"] >= 0.0 and "pi_fit_s" not in entry
        frozen = load_strategy(tmp_path / marks.FROZEN / f"{mark_name(2)}-{column}.npz")
        np.testing.assert_array_equal(frozen.probabilities, graded[list(result).index(column)].probabilities)
    assert result["exact"]["exploitability"] == 1.0 and result["current"]["exploitability"] == 2.0

def test_the_columns_come_back_in_the_order_asked(tmp_path):
    a_table_run(tmp_path)
    _, grade = fake_grader()
    result = marks.grade_mark(tmp_path, 1, learner=TableLearner(capacity=TINY.capacity), columns=("current", "exact"), grade=grade)
    assert list(result) == ["current", "exact"]

def test_pi_is_refused_by_name_with_a_learner_that_has_no_fit_config(tmp_path):
    a_table_run(tmp_path)
    with pytest.raises(ValueError, match="fit_config"):
        marks.grade_mark(tmp_path, 2, learner=TableLearner(capacity=TINY.capacity), grade=lambda s: pytest.fail("graded"))

@pytest.mark.parametrize("columns", [(), ("exact", "exact"), ("mean",)])
def test_bad_columns_are_refused_by_name(tmp_path, columns):
    with pytest.raises(ValueError, match="columns"):
        marks.grade_mark(tmp_path, 2, learner=TableLearner(capacity=10), columns=columns, grade=lambda s: pytest.fail("graded"))

def test_a_mark_that_was_not_kept_is_refused(tmp_path):
    with pytest.raises(ValueError, match="state.json"):
        marks.grade_mark(tmp_path, 7, learner=TableLearner(capacity=10), columns=marks.TABLE_COLUMNS, grade=lambda s: pytest.fail("graded"))

def test_kept_marks_lists_marks_that_reached_their_state_in_order(tmp_path):
    assert marks.kept_marks(tmp_path) == []
    for t in (20, 5, 10):
        (tmp_path / MARKS / mark_name(t)).mkdir(parents=True)
        (tmp_path / MARKS / mark_name(t) / STATE).write_text("{}")
    (tmp_path / MARKS / mark_name(50)).mkdir()  # a save that died before its state
    assert marks.kept_marks(tmp_path) == [5, 10, 20]

def test_the_training_clock_is_the_sum_of_the_last_line_per_iteration(tmp_path):
    progress = tmp_path / PROGRESS
    lines = [
        {"t": 1, "seconds": {"iteration": 10.0}},
        {"t": 2, "seconds": {"iteration": 10.0}},
        {"t": 2, "stopped": "signal"},
        {"t": 2, "seconds": {"iteration": 12.0}},  # a resumed re-run of iteration 2 replaces the first
        {"t": 3, "seconds": {"iteration": 5.0}},
    ]
    progress.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    assert marks.wall_clock_s(progress, 2) == 22.0
    assert marks.wall_clock_s(progress, 3) == 27.0
    with pytest.raises(ValueError, match="no iteration 4"):
        marks.wall_clock_s(progress, 4)

def test_read_grades_is_empty_for_a_file_that_does_not_exist_yet(tmp_path):
    assert marks.read_grades(tmp_path / "none.json") == {}
    (tmp_path / "some.json").write_text('{"deep/00010/exact": {"exploitability": 0.5}}')
    assert marks.read_grades(tmp_path / "some.json") == {"deep/00010/exact": {"exploitability": 0.5}}
