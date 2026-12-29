"""The Leduc control: VR-MCCFR with a per-history baseline against plain MCCFR, graded by the LP referee.

Where the baseline's key is the full history (Schmid et al.'s setting) the
method is known to work; this race is the report's positive control for
the walk's implementation. Tiny here: two seeds, two short marks.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "minidrawmaha" / "vr_leduc.py"

@pytest.fixture(scope="module")
def leduc():
    spec = importlib.util.spec_from_file_location("vr_leduc", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def test_the_race_grades_both_arms_at_every_mark_for_every_seed(leduc):
    out = leduc.race(seeds=(0, 1), marks=(500, 1_000), rule="lcfr", column="linear")
    assert set(out["arms"]) == {"plain", "vr"}
    for arm in ("plain", "vr"):
        assert sorted(out["arms"][arm]) == [0, 1]
        for seed in (0, 1):
            graded = out["arms"][arm][seed]
            assert sorted(graded) == [500, 1_000]
            assert all(0.0 < graded[t]["exploitability"] < 2.0 for t in graded)
            assert all(abs(graded[t]["value_p0"] - out["lp_value"]) < 0.5 for t in graded)
    assert out["rule"] == "lcfr" and out["column"] == "linear"
    # The baselined arm's store filled: it recorded samples at Leduc's chance and opponent nodes.
    assert out["store_positions"] > 0

def test_a_history_index_gives_every_history_and_outcome_its_own_position(leduc):
    from drawmaha_solver.leduc.game import DEALS, LeducState

    index = leduc.LeducHistoryIndex()
    root = LeducState(cards=DEALS[0])
    first = index.locate(root, 0)
    assert first.shape == (len(root.legal_actions()),)
    assert index.locate(root, 1).tolist() == first.tolist()  # the key is the history, not the traverser
    other = index.locate(LeducState(cards=DEALS[1]), 0)
    assert not set(first.tolist()) & set(other.tolist())
