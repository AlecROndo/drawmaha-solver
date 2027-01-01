"""Reading a walk sample's noise: what sits below the row, and what a baseline leaves behind.

The VR-MCCFR test (`docs/notes/vr-preregistration.md`) asks two things of
the walk itself, before and after training a baseline (`baseline.py`):

- **How noisy is the regret a visit banks, and where does the noise come
  from?** The boost engine's `Sampling` knobs isolate each source below a
  row: `WALK` is the walk's own sample (one dealt opponent hand, one board
  card, one replacement a throw, one opponent line); `HAND_ONLY` deals one
  hand and enumerates everything below it, so its spread across hands is the
  part no scalar baseline can touch; the samplings in `SOURCES` keep the hand
  and one source below, the rest enumerated. `spread` is the one number read
  from a stack of play-outs: the variance summed over the regret's columns.
- **How much of the below-row spread does a store remove?** `rewalk_spread`
  re-walks ONE dealt position on fresh streams: both hands fixed, so the
  variance of a row's banked regret over its re-walks is exactly the
  below-row part, plain (`baseline=None`) or under a store; a baseline reads
  the stream and never consumes it, so the same re-walks visit the same rows
  either way and the two spreads align row for row. `warm_baseline` moves a
  store with plain walks under a frozen σ without banking a regret.

Rules-only beneath: this module imports the rules, the walk and the
baseline store, never the grader.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache

import numpy as np

from drawmaha_solver.minidrawmaha.rules.enumeration import private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.game import Dealer, MiniState, random_deal
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.baseline import Baseline
from drawmaha_solver.minidrawmaha.solver.boost_target import TARGET_WIDTH, Sampling
from drawmaha_solver.minidrawmaha.solver.lockstep import walk
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

STAGES = ("round 1", "draw", "round 2")

# The walk's own sample at a row: one dealt opponent hand, one board card, one
# replacement a throw, one opponent line.
WALK = Sampling(opponent_range=1)
# One dealt opponent hand and everything below the row enumerated: the
# conditional mean given the hand, whose spread no scalar baseline can remove.
HAND_ONLY = Sampling(opponent_range=1, board_cards=None, opponent_draws=None, hero_draws=None, opponent_actions=None)
# The hand and ONE source below sampled, the rest enumerated: that source's own share, less the hand's.
SOURCES: Mapping[str, Sampling] = {
    "board_card": Sampling(opponent_range=1, board_cards=1, opponent_draws=None, hero_draws=None, opponent_actions=None),
    "opponent_draws": Sampling(opponent_range=1, board_cards=None, opponent_draws=1, hero_draws=None, opponent_actions=None),
    "hero_draws": Sampling(opponent_range=1, board_cards=None, opponent_draws=None, hero_draws=1, opponent_actions=None),
    "opponent_actions": Sampling(opponent_range=1, board_cards=None, opponent_draws=None, hero_draws=None, opponent_actions=1),
}

def spread(draws: np.ndarray) -> np.ndarray:
    """Per row, the variance of the regret vector over play-outs, summed over its columns.

    `draws` is `(M, n, 4)` float64: M play-outs of n rows' regret vectors in
    chips, zero past each row's width (a zero column has no variance, so the
    padding adds nothing). Returns `(n,)` in chips², ddof 1. This is the
    one number every VR measurement reads as "a row's noise".
    """
    return draws.var(axis=0, ddof=1).sum(axis=-1)

@cache
def _stages() -> tuple[np.ndarray, np.ndarray]:
    """Where each public point's rows start in the whole-game table (142 entries, the end last), and each point's stage name."""
    points = public_decision_points(POT_LIMIT_26)
    sizes = [len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in points]
    offsets = np.concatenate([[0], np.cumsum(sizes)]).astype(np.int64)
    stage = np.array(["round 2" if p.board_cards == 2 else "draw" if p.is_draw_decision else "round 1" for p in points])
    return offsets, stage

def stage_of_rows(rows: np.ndarray) -> np.ndarray:
    """Each table row's stage name — "round 1", "draw" or "round 2" — from the public point that owns it."""
    offsets, stage = _stages()
    return stage[np.searchsorted(offsets, np.asarray(rows), side="right") - 1]

class _Fixed:
    """A root sampler that deals one fixed position and leaves the stream untouched, so re-walks differ only below the deal."""

    def __init__(self, root: MiniState) -> None:
        self.root = root

    def __call__(self, rng: np.random.Generator) -> MiniState:
        return self.root

def rewalk_spread(
    table: PackedTable, root: MiniState, *, seat: int, seed: int, rewalks: int, baseline: Baseline | None, t: int = 1
) -> tuple[np.ndarray, np.ndarray]:
    """Re-walk one dealt position `rewalks` times for `seat` (streams `(seed, t, seat, m)`), reading `baseline` and writing nothing.

    Returns the traverser rows visited by at least two re-walks, in row
    order, and per row the variance of its banked regret vector over the
    re-walks that visited it, summed over its columns (chips²): the spread
    sampled below the row, both hands fixed. Round-1 rows are visited by
    every re-walk; a round-2 row only when the deck and the opponent lead
    there again, so its variance rests on few visits and is read pooled
    over many deals, never alone. With `baseline=None` it is the plain
    walk's; a store of zeros reads the same bytes.
    """
    if rewalks < 2:
        raise ValueError(f"rewalks must be at least 2 to read a variance, got {rewalks}")
    deal = _Fixed(root)
    samples: dict[int, list[np.ndarray]] = {}
    for m in range(rewalks):
        recorded = walk(table, deal, seed, t, seat, m, (), baseline=baseline)
        for _, slot, r in recorded.regret:
            padded = np.zeros(TARGET_WIDTH)
            padded[: r.shape[0]] = r
            samples.setdefault(int(slot[0]), []).append(padded)
    rows = np.array(sorted(row for row, seen in samples.items() if len(seen) >= 2), dtype=np.int64)
    variance = np.array([spread(np.stack(samples[int(row)])[:, None, :])[0] for row in rows], dtype=np.float64)
    return rows, variance

def warm_baseline(table: PackedTable, baseline: Baseline, *, seed: int, walks: int, t: int = 1) -> None:
    """Move `baseline` with `walks` plain walks a seat under the table's σ, folding each walk's records in; the regrets are never banked."""
    for k in range(walks):
        for seat in (0, 1):
            baseline.update(walk(table, Dealer(POT_LIMIT_26), seed, t, seat, k, (), baseline=baseline).baseline)

def deal_spreads(
    table: PackedTable, baseline: Baseline | None, *, seed: int, deals: int, rewalks: int
) -> dict[str, dict[str, float | int | None]]:
    """The below-row spread pooled by stage over `deals` root deals, both seats traversing, each re-walked `rewalks` times under the table's σ and `baseline`.

    Per stage: `n`, the matched (deal, row) pairs, and `mean_spread`, their
    pooled variance in chips² (None with no rows) — the label noise a memory
    row banked there carries, plain or under a trained store. Deal d is
    `random_deal` on the stream `[seed, d]`, so two calls with the same seed
    read the same deals and the same visits, with or without a store.
    """
    total = {stage: 0.0 for stage in STAGES}
    count = {stage: 0 for stage in STAGES}
    for d in range(deals):
        root = random_deal(np.random.default_rng([seed, d]), POT_LIMIT_26)
        for seat in (0, 1):
            rows, variance = rewalk_spread(table, root, seat=seat, seed=seed + 11 + d, rewalks=rewalks, baseline=baseline)
            stage = stage_of_rows(rows)
            for name in STAGES:
                at = stage == name
                total[name] += float(variance[at].sum())
                count[name] += int(at.sum())
    return {
        name: {"n": count[name], "mean_spread": (total[name] / count[name]) if count[name] else None} for name in STAGES
    }
