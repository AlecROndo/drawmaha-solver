"""The VR measurements shared by the ceiling script and the label study: the below-row spread pooled over deals."""

from __future__ import annotations

import numpy as np

from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.baseline import new_baseline
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.solver.vr_measure import STAGES, deal_spreads

def test_deal_spreads_pools_the_below_row_spread_by_stage_and_a_zero_store_is_plain():
    table = PackedTable.whole_game(POT_LIMIT_26)
    table.cumulative_regret[:] = np.random.default_rng(4).standard_normal(table.cumulative_regret.size)
    plain = deal_spreads(table, None, seed=2, deals=3, rewalks=4)
    assert set(plain) == set(STAGES)
    # A deal fixes the hands and the deck still deals the first board card, so an opening row
    # counts only when two re-walks drew the same card; some always do over three deals.
    assert plain["round 1"]["n"] >= 1
    assert plain["round 1"]["mean_spread"] >= 0.0
    zero = deal_spreads(table, new_baseline("both", table), seed=2, deals=3, rewalks=4)
    assert zero == plain
