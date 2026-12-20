"""The label study: a memory's rows subsampled for the refit, aligned across its four arrays.

The refit itself needs torch and runs under `MINIDRAWMAHA_FULL_DEEP=1`; the
pure parts are tested here.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deepcfr" / "vr_labels.py"

@pytest.fixture(scope="module")
def labels():
    spec = importlib.util.spec_from_file_location("vr_labels", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module

def test_subsampled_keeps_a_share_of_the_rows_aligned_across_the_four_arrays(labels):
    n = 1_000
    rows = np.arange(n, dtype=np.int32)
    t = (rows // 10 + 1).astype(np.int32)
    targets = np.stack([rows, 2 * rows, 3 * rows, 4 * rows], axis=1).astype(np.float32)
    weight = np.ones(n, dtype=np.float32)
    out = labels.subsampled(rows, t, targets, weight, share=0.25, seed=3)
    kept_rows, kept_t, kept_targets, kept_weight = out
    assert kept_rows.shape == (250,) and kept_t.shape == (250,) and kept_targets.shape == (250, 4) and kept_weight.shape == (250,)
    assert np.unique(kept_rows).size == 250  # without replacement
    np.testing.assert_array_equal(kept_t, kept_rows // 10 + 1)
    np.testing.assert_array_equal(kept_targets[:, 1], 2 * kept_rows)
    again = labels.subsampled(rows, t, targets, weight, share=0.25, seed=3)
    np.testing.assert_array_equal(again[0], kept_rows)
    assert labels.subsampled(rows, t, targets, weight, share=1.0, seed=3)[0].shape == (n,)
    with pytest.raises(ValueError):
        labels.subsampled(rows, t, targets, weight, share=0.0, seed=3)

def test_the_refit_config_is_the_race_launchers_net_tier(labels):
    spec = importlib.util.spec_from_file_location("targeting_experiment", SCRIPT.with_name("targeting_experiment.py"))
    experiment = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = experiment
    spec.loader.exec_module(experiment)
    assert labels.NET == experiment.NET
