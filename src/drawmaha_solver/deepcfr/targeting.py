"""Targeting: which table rows the boost stage boosts, and how they are drawn.

The boost stage (`deepcfr.boost`) adds, at a chosen infoset, one boosted row —
a sampled play-out against the opponent's whole range, the hidden hand summed
out — at the weight the walk's own samples would have carried there in
expectation, and turns those samples down to α. It can afford that at B
infosets per seat per iteration. This module decides which B:
it turns "where does the strategy leak, and how noisy are the walk's samples
there" into a frozen list, refreshed every R iterations, and draws from it.

**Four ways to aim the same budget.** Full Drawmaha cannot name exact infosets;
it can name betting lines and hand classes. So the experiment races four arms
that differ only in the GROUP they rank:

- `infoset` — a group is one table row. The B best rows, fixed for R
  iterations. The most concentration possible; it cannot carry to the full game.
- `line` — a group is a public point, a betting line with the draw counts
  (141 in the whole game, both seats).
- `line_class` — a public point × the `InnerCategory` of the three private cards
  × the `OuterCategory` they make with both board cards (3,870 non-empty
  groups). Where only one board card is out (round 1 and the draw) there is no
  outer hand, and the class is the inner category alone.
- `random` — one group per seat: B rows drawn from the whole seat by how often
  the walk arrives there. Same boosted rows, no aim; without it a win could
  just mean "boosted rows help anywhere".
- `pcs` — a group is a public SPOT, a public point and the suit pattern of
  its board (`boost_target.spots`, 5,185 in the whole game), and the budget
  B counts spots, not rows: every row of a drawn spot is boosted, from one
  shared play-out (`BoostTargets.spot_targets`, Johanson's public chance
  sampling). The arm asks whether the boost's compute buys more as many
  rows at once than as one row at a time: at equal seconds it banks about a
  thousand boosted rows for each one the other arms bank — rows that share
  one spot's public draws and so are correlated, far fewer independent
  samples than their count, each still unbiased; what the arm adds is a
  row for every hand at the spot, not a thousand independent ones.

"Off" is not a sixth granularity: a run without targeting has no `TargetSpec`.

**The score of a group** is leak × noise per reached infoset,

    score(g) = leak(g) · min(noise(g), cap) / reached(g)

where leak(g) is the summed one-step best-response gain over g's rows (chips
per hand; the grader computes it, never this module), reached(g) counts g's
rows with positive play frequency, and noise(g) is how badly the walk's
samples at g estimate their own mean (below). Dividing by reached(g) makes it
a density — the leak a budget of one infoset buys inside g — so a line that
leaks a lot only because it holds a hundred thousand infosets does not outrank
a small one that leaks more per row. Multiplying by noise sends the budget
where a boosted row removes the most error: a leak the samples already see
clearly will be learned without help.

**The noise of a group** is the relative standard error of what one walk banks
there. A walk visits g with probability p (visits per walk) and banks a regret
sample r each time; read as one visit or none, its per-walk total has mean p·μ
and variance p·E[r²] − p²·μ² = p·σ² + p·(1 − p)·μ². Their ratio,

    noise(g) = √(E[r²] / p − μ²) / |μ|,      μ = E[r],

grows as the samples scatter (E[r²] ≫ μ²), as the mean they estimate shrinks,
and as visits get rarer (≈ 1/√p for small p). At p = 1 — seat 0's opening
spot, which every walk reaches — it is σ/|μ|, the scatter of one visit. A
line a walk can reach more than once (two throws to one point) has p > 1,
where the one-visit reading is an approximation; a negative variance there
reads as zero. It is read at a* = the column of largest |mean|, the action
whose regret decides the strategy. At a coarse group the samples pool many
hands whose regrets point different ways, so |μ| can sit near zero and the
group reads as noisy, which it is as an estimate of the group's mean.

Everything comes from the seat's advantage memory. Only the walk's OWN rows
count — weight 1, or α where the boost turned them down — because a boosted
row stands for many samples at once and would read as far less scatter than
the walk sees. E[r] and
E[r²] are means over g's resident walk rows, n_g of them. p is the count of
walk visits to g per walk:

    p = (n_g / size) · offered / (K · t_last),

K the walks per iteration and t_last the latest iteration in the memory.
`size` and `offered` both count every row the memory was given, boosted rows
included, and Algorithm R keeps a uniform sample of the offers, so
n_g / size · offered estimates the walk rows ever offered at g whatever share
the boosted rows hold; K · t_last is the walks that offered them. A group with
fewer than two walk rows, or a mean of exactly zero, gets the cap, so a rare
infoset the walk has hardly seen ranks as noisy rather than silent. For
`infoset`, where a group is one row, that is every row the memory holds
fewer than two samples of: where the memory is thin, the infoset arm ranks
by leak per row alone.

**The pool and the draws.** `infoset` takes the B best rows outright. `line`
and `line_class` take groups best first until their reached rows number at
least `pool × B` (20 × 500 = 10,000 by default; the group that crosses the
line is in), so a refresh spreads the budget over the best groups without
collapsing onto the top few infosets; `random` pools the whole seat. Each
iteration then draws B rows of the pool WITHOUT replacement, with probability
∝ each row's weight — the walk's arrival rate, `BoostTargets.arrivals`. A
repeated row would get two boosted rows and double its expected weight, which
is the one bias the boost exists to avoid. `pcs` pools the `pool × B` best
spots whole — every row of each, reached or not, since one spot call computes
them all and the walk arrives at a row whatever hero's own σ there — and each
iteration draws B SPOTS of the pool without replacement ∝ the summed arrival
of each spot's rows, then boosts every row of the drawn spots. The draw uses exponential keys
(Efraimidis and Spirakis, 2006): each row gets E / w with E ~ Exp(1), and the B
smallest win, which is the same law as drawing one row at a time ∝ w and
removing it. Its stream is a function of (seed, t, seat, stream) alone, with
a fifth word no walk, reservoir or boost stream carries, so draws never
borrow randomness from the walk and a resumed run draws the same rows.

**What this module never sees: the grader.** Leak and frequency arrive as
arrays and the draw weight as a callable. The script
`scripts/deepcfr/targeting_refresh.py` is where the exact meter is run and its
output handed in; a test walks every import block under `deepcfr/` to keep
it so, because a trainer that shared code with its grader could be certified
by its own bug.
"""

from __future__ import annotations

import math
import os
from dataclasses import asdict, dataclass, fields
from functools import cache
from pathlib import Path
from collections.abc import Callable
from typing import TYPE_CHECKING, Literal, Protocol, get_args

import numpy as np

from drawmaha_solver.deepcfr.reservoir import TARGET_WIDTH, Reservoir

if TYPE_CHECKING:
    from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable
from drawmaha_solver.minidrawmaha.rules.enumeration import private_keys, public_decision_points
from drawmaha_solver.minidrawmaha.rules.hands import inner_score, outer_score
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.boost_target import spot_of_row

# The fifth word of every draw's stream: "TARG" in ASCII. A walk's stream has
# four words, a reservoir's ends in "RESV", a sampled boost row's in "BOOST".
_STREAM_TAG = int.from_bytes(b"TARG", "big")

Granularity = Literal["random", "infoset", "line", "line_class", "pcs"]
GRANULARITIES: tuple[str, ...] = get_args(Granularity)
# Whose leak an arm follows: the frozen exact average (what the run is graded
# on, and what the verdict reads) or the table's current iterate (what the
# walks are sampling now). The refresher that runs the meter reads this; this
# module only carries it, so a resume can refuse a changed aim by name.
LeakSource = Literal["average", "current"]
LEAK_SOURCES: tuple[str, ...] = get_args(LeakSource)
SEATS = (0, 1)

# ---------------------------------------------------------------------------
# The spec
# ---------------------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class TargetSpec:
    """How one arm aims: the granularity, the budget, the refresh, whose leak, and the draw's stream.

    `budget` (B) and `refresh` (R) default to the values settled on
    2026-11-09: 500 rows per seat per iteration and 25 iterations between
    refreshes. B counts rows (spots for `pcs`, which boosts every row of
    each), not cost, and a boosted row's cost depends on
    its stage: a few milliseconds in round 2, ten times that in round 1 and
    the draw, where the play-out below the row crosses the second board card
    and the replacements; 500 rows a seat drawn by the plan's rule measured
    about 35 s an iteration on the whole game (22.7 s for seat 0 and 12.3 s
    for seat 1, `train.py`'s timings), about one and a half table
    iterations. (The plan proposed 2,000, about 140 s.)
    `round_two_only` (off by default, so every row is eligible as the plan
    has it) leaves the one-board-card rows out of every arm. `leak` names
    whose leak the refresher measures: `"average"`, the frozen exact average
    the run is graded on, or `"current"`, the table's iterate; it is carried
    here so a resume that changes it is refused by name. `alpha` is the
    weight the boost leaves on the walk's own rows at a targeted infoset
    (0, settled the same day); this module reads it only to tell the walk's
    rows from boosted ones in the noise score.
    """

    granularity: Granularity
    alpha: float
    budget: int = 500
    refresh: int = 25
    noise_cap: float = 20.0
    pool: int = 20
    stream: int = 0x7A52
    round_two_only: bool = False
    leak: LeakSource = "average"

    def __post_init__(self) -> None:
        if self.granularity not in GRANULARITIES:
            raise ValueError(
                f"granularity must be one of {GRANULARITIES}, got {self.granularity!r} "
                "(a run without targeting has no TargetSpec)"
            )
        for name in ("budget", "refresh", "pool"):
            value = getattr(self, name)
            if not _is_int(value) or value < 1:
                raise ValueError(f"{name} must be a positive int, got {value!r}")
        if not _is_int(self.stream) or self.stream < 0:
            raise ValueError(f"stream must be a non-negative int, got {self.stream!r}")
        if not (_is_number(self.alpha) and 0.0 <= self.alpha < 1.0):
            raise ValueError(f"alpha must be a number in [0, 1) — at 1 the boost would add weightless rows — got {self.alpha!r}")
        if not (_is_number(self.noise_cap) and 0.0 < self.noise_cap < math.inf):
            raise ValueError(f"noise_cap must be positive and finite, got {self.noise_cap!r}")
        if not isinstance(self.round_two_only, (bool, np.bool_)):
            raise ValueError(f"round_two_only must be a bool, got {self.round_two_only!r}")
        if self.leak not in LEAK_SOURCES:
            raise ValueError(f"leak must be one of {LEAK_SOURCES}, got {self.leak!r}")

def _is_number(value: object) -> bool:
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_))

def _is_int(value: object) -> bool:
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))

# ---------------------------------------------------------------------------
# The groups
# ---------------------------------------------------------------------------

@cache
def _layout() -> tuple[np.ndarray, np.ndarray]:
    """Where each public point's rows start (142 entries, the end last), and each point's acting seat.

    The whole-game table lays its rows out point by point in walk order, each
    point's keys in its shape's sorted `private_keys` order — the packed
    table's own arithmetic, restated from the enumerator.
    """
    points = public_decision_points(POT_LIMIT_26)
    sizes = [len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in points]
    offset = np.concatenate([[0], np.cumsum(sizes)]).astype(np.int64)
    player = np.array([p.player for p in points], dtype=np.int64)
    return offset, player

def n_rows() -> int:
    """How many rows the whole-game table has: 6,220,050."""
    return int(_layout()[0][-1])

def row_offsets() -> np.ndarray:
    """Where each public point's rows start in the whole-game table: 142 entries, the end last."""
    return _layout()[0].copy()

@cache
def _classes(board_cards: int, discards: int) -> tuple[np.ndarray, np.ndarray]:
    """Inner and outer category of every key of one shape, in key order; outer 0 with one board card out."""
    keys = private_keys(board_cards=board_cards, discards=discards)
    inner = np.array([int(inner_score(hole).category) for hole, _, _ in keys], dtype=np.int64)
    if board_cards < 2:
        return inner, np.zeros_like(inner)
    outer = np.array([int(outer_score(hole, board).category) for hole, _, board in keys], dtype=np.int64)
    return inner, outer

@cache
def _round_two() -> np.ndarray:
    """True at every row with both board cards out (round 2), read-only."""
    offset, _ = _layout()
    out = np.zeros(n_rows(), dtype=bool)
    for p, point in enumerate(public_decision_points(POT_LIMIT_26)):
        if point.board_cards == 2:
            out[offset[p] : offset[p + 1]] = True
    out.setflags(write=False)
    return out

# Three bits each: InnerCategory runs 1–6 and OuterCategory 1–7, with 0 for "no outer hand".
_CLASS_BITS = 3

def line_class_id(point: int, inner: int, outer: int) -> int:
    """The group id of (point, inner, outer): point × 64 + inner × 8 + outer."""
    return (point << (2 * _CLASS_BITS)) | (inner << _CLASS_BITS) | outer

def decode_line_class(group: int) -> tuple[int, int, int]:
    """(point, inner, outer) of a `line_class` group id."""
    mask = (1 << _CLASS_BITS) - 1
    return group >> (2 * _CLASS_BITS), (group >> _CLASS_BITS) & mask, group & mask

@cache
def groups(granularity: Granularity, seat: int) -> np.ndarray:
    """The group id of every table row of `seat` at `granularity`, −1 on the other seat's rows.

    Read-only, int64, one entry per row of the whole game. `infoset` ids are
    the rows themselves, `line` ids the public point, `line_class` ids
    `line_class_id(point, inner, outer)`, `pcs` ids the spot's index among
    `boost_target.spots()`, `random` 0.
    """
    if granularity not in GRANULARITIES:
        raise ValueError(f"granularity must be one of {GRANULARITIES}, got {granularity!r}")
    if seat not in SEATS:
        raise ValueError(f"seat must be one of {SEATS}, got {seat!r}")
    offset, player = _layout()
    points = public_decision_points(POT_LIMIT_26)
    out = np.full(n_rows(), -1, dtype=np.int64)
    for p in np.flatnonzero(player == seat).tolist():
        span = slice(offset[p], offset[p + 1])
        if granularity == "infoset":
            out[span] = np.arange(offset[p], offset[p + 1])
        elif granularity == "line":
            out[span] = p
        elif granularity == "random":
            out[span] = 0
        elif granularity == "pcs":
            out[span] = spot_of_row()[span]
        else:
            inner, outer = _classes(points[p].board_cards, points[p].discards)
            out[span] = line_class_id(p, 0, 0) | (inner << _CLASS_BITS) | outer
    out.setflags(write=False)
    return out

# ---------------------------------------------------------------------------
# The noise score
# ---------------------------------------------------------------------------

def noise(
    memory: Reservoir, group_of_row: np.ndarray, *, walks: int, alpha: float, cap: float
) -> np.ndarray:
    """min(√(E[r²] / p − μ²) / |μ|, cap) per group id, μ = E[r], from one seat's advantage memory; the cap where unread.

    Indexed by group id, one entry per id up to the largest in
    `group_of_row` (a `groups(...)` array). Only the walk's own rows are read,
    weight 1 or `alpha`. E[r] and E[r²] are at the column of largest |E[r]|;
    p = (n_g / size) · offered / (walks · t_last) is visits per walk, with
    `walks` the walks per iteration (K) and t_last the memory's latest t;
    `size` and `offered` both count boosted rows, which cancel in the ratio. A
    group with fewer than two of the walk's rows, or a mean of exactly zero,
    reads as `cap`, as does every group of an empty memory.
    """
    if not _is_int(walks) or walks < 1:
        raise ValueError(f"walks must be a positive int (walks per iteration), got {walks!r}")
    n_groups = int(group_of_row.max()) + 1
    out = np.full(n_groups, float(cap))
    rows, t, targets, weight = memory.contents()
    if rows.size == 0:
        return out
    group = group_of_row[rows]
    if (group < 0).any():
        raise ValueError(
            f"the memory holds row {int(rows[np.argmax(group < 0)])}, which is not this seat's: "
            "a seat's noise reads that seat's advantage memory"
        )
    # Indices, not a boolean copy of the targets: a 50M-row memory's targets
    # are 800 MB, and every column is gathered one at a time below.
    natural = np.flatnonzero((weight == np.float32(1.0)) | (weight == np.float32(alpha)))
    group = group[natural]
    count = np.bincount(group, minlength=n_groups).astype(np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.stack(
            [
                np.bincount(group, weights=targets[natural, a], minlength=n_groups)
                for a in range(TARGET_WIDTH)
            ],
            axis=1,
        ) / count[:, None]
        best = np.argmax(np.abs(np.nan_to_num(mean)), axis=1)
        at_best = targets[natural, best[group]].astype(np.float64)
        square = np.bincount(group, weights=at_best * at_best, minlength=n_groups)
        mu = mean[np.arange(n_groups), best]
        visits = count / memory.size * memory.offered / (walks * int(t.max()))
        ratio = np.sqrt(np.maximum(square / count / visits - mu * mu, 0.0)) / np.abs(mu)
    readable = (count >= 2) & (mu != 0.0)
    out[readable] = np.minimum(ratio[readable], cap)
    return out

# ---------------------------------------------------------------------------
# Scores and selection
# ---------------------------------------------------------------------------

def choose(
    spec: TargetSpec,
    *,
    seat: int,
    leak: np.ndarray | None,
    frequency: np.ndarray | None,
    noise_of_group: np.ndarray | None,
) -> tuple[np.ndarray, np.ndarray]:
    """One seat's pool of rows and the groups it came from, best first.

    `leak` and `frequency` are per table row (the seat's one-step gains and
    play frequencies, from whatever meter the refresher runs) and
    `noise_of_group` is `noise(...)` at the same granularity. A group is
    eligible when one of its rows is reached (frequency > 0), and ranked by
    leak · noise / reached, ties to the lower id. `infoset` returns the B best
    rows as the pool; `line` and `line_class` take groups until their reached
    rows number `pool × B`, the crossing group included, and pool those
    reached rows; `pcs` takes the `pool × B` best spots and pools every row
    of each (B counts spots there); `random` pools every row of the seat and
    reads nothing.
    With `spec.round_two_only` a row with one board card out is never
    eligible, so a group made only of them (a round-1 or draw line) is never
    chosen.
    """
    group = groups(spec.granularity, seat)
    mine = np.flatnonzero(group >= 0)
    allowed = _round_two()[mine] if spec.round_two_only else np.ones(mine.size, dtype=bool)
    if spec.granularity == "random":
        return mine[allowed], np.zeros(1, dtype=np.int64)
    leak = _per_row("leak", leak)
    frequency = _per_row("frequency", frequency)
    owned = group[mine]
    n_groups = int(owned.max()) + 1
    if noise_of_group is None or np.shape(noise_of_group) != (n_groups,):
        raise ValueError(
            f"noise_of_group must hold one value per {spec.granularity} group id of seat {seat} "
            f"({n_groups:,}), got shape {np.shape(noise_of_group)}"
        )
    if not (np.isfinite(noise_of_group).all() and (noise_of_group >= 0).all()):
        raise ValueError("noise_of_group must be finite and non-negative")
    reached_row = (frequency[mine] > 0.0) & allowed
    reached = np.bincount(owned, weights=reached_row, minlength=n_groups)
    total = np.bincount(owned, weights=np.where(allowed, leak[mine], 0.0), minlength=n_groups)
    eligible = np.flatnonzero(reached > 0)
    score = total[eligible] * noise_of_group[eligible] / reached[eligible]
    order = eligible[np.lexsort((eligible, -score))]
    if spec.granularity == "infoset":
        chosen = order[: spec.budget]
        return np.sort(chosen), chosen
    if spec.granularity == "pcs":
        chosen = order[: spec.pool * spec.budget]
        picked = np.zeros(n_groups, dtype=bool)
        picked[chosen] = True
        return mine[picked[owned] & allowed], chosen
    filled = np.cumsum(reached[order])
    chosen = order[: int(np.searchsorted(filled, spec.pool * spec.budget)) + 1]
    picked = np.zeros(n_groups, dtype=bool)
    picked[chosen] = True
    return mine[picked[owned] & reached_row], chosen

# A one-step gain is best − Σ mix · value, never negative in exact arithmetic;
# in float64 a row whose mix already plays the best action can land a few
# ulps under zero (on the LCFR-2M release, by a few times 1e-12 chips, where
# the largest gains are near 1e-4). Values within 1e-9 of zero below are read
# as zero; anything lower is a sign error, not rounding, and is refused.
_ROUNDOFF = 1e-9

def _per_row(name: str, values: np.ndarray | None) -> np.ndarray:
    """A whole-game per-row array, finite and non-negative up to rounding, as float64; refused by name otherwise."""
    if values is None:
        raise ValueError(f"{name} is required to aim: one value per table row")
    values = np.asarray(values, dtype=np.float64)
    if values.shape != (n_rows(),):
        raise ValueError(f"{name} must hold one value per table row ({n_rows():,}), got shape {values.shape}")
    if not (np.isfinite(values).all() and (values >= -_ROUNDOFF).all()):
        raise ValueError(f"{name} must be finite and non-negative at every row")
    return np.maximum(values, 0.0)

# ---------------------------------------------------------------------------
# The frozen set and its draws
# ---------------------------------------------------------------------------

def target_stream(*, seed: int, t: int, seat: int, stream: int) -> np.random.Generator:
    """The random stream of seat `seat`'s draw at iteration t: five words, the last "TARG"."""
    return np.random.default_rng([int(seed), int(t), int(seat), int(stream), _STREAM_TAG])

# What a saved set holds; `built_at` beside `rows0` marks a file as a target set.
# Every spec field, read off the dataclass, so a field added later is saved
# and a file without it is refused rather than loaded at today's default.
_SPEC_KEYS = tuple(field.name for field in fields(TargetSpec))
_FILE_KEYS = ("built_at", *_SPEC_KEYS, "rows0", "rows1", "weight0", "weight1", "groups0", "groups1")

# eq=False: the fields are arrays.
@dataclass(frozen=True, eq=False)
class TargetSet:
    """One refresh's choice, frozen for the `spec.refresh` iterations from `built_at` on.

    Per seat: `rows`, the pool (sorted table rows of that seat; for `infoset`,
    the B rows themselves; for `pcs`, every row of the pooled spots); `weight`,
    each pool row's draw weight — the walk's arrival rate, so a row the walk
    cannot reach is never drawn, and a `pcs` spot is drawn by the sum over its
    rows; `groups`, the group ids the pool came from, best first, kept for the
    record. Every array is copied and made read-only.

        rows = targets.rows_for(t, seat, seed)    # ≤ B distinct rows, sorted; for pcs every row of the B drawn spots
        spots = targets.spots_for(t, seat, seed)  # pcs only: the ≤ B drawn spot indices, sorted

    `save` and `load` round-trip it through one `.npz`, so a resumed run
    draws from the set the run drew from.
    """

    spec: TargetSpec
    built_at: int
    rows: tuple[np.ndarray, np.ndarray]
    weight: tuple[np.ndarray, np.ndarray]
    groups: tuple[np.ndarray, np.ndarray]

    def __post_init__(self) -> None:
        if not isinstance(self.spec, TargetSpec):
            raise ValueError(f"spec must be a TargetSpec, got {type(self.spec).__name__}")
        if not _is_int(self.built_at) or self.built_at < 1:
            raise ValueError(f"built_at must be the first iteration served, a positive int, got {self.built_at!r}")
        offset, player = _layout()
        rows, weight, chosen = [], [], []
        for seat in SEATS:
            for name, given in (("rows", self.rows[seat]), ("groups", self.groups[seat])):
                given = np.asarray(given)
                if given.size and given.dtype.kind not in "iu":
                    raise ValueError(f"seat {seat}'s {name} must be integers, got {given.dtype}")
            r = np.array(self.rows[seat], dtype=np.int64)
            w = np.array(self.weight[seat], dtype=np.float64)
            g = np.array(self.groups[seat], dtype=np.int64)
            if r.ndim != 1 or (r.size and np.any(np.diff(r) <= 0)):
                raise ValueError(f"seat {seat}'s rows must be sorted, distinct and 1-D")
            if r.size and (r[0] < 0 or r[-1] >= offset[-1]):
                raise ValueError(f"seat {seat} has a row outside the table's {int(offset[-1]):,} rows")
            if r.size and np.any(player[np.searchsorted(offset, r, side="right") - 1] != seat):
                raise ValueError(f"seat {seat}'s pool holds a row of the other seat")
            if w.shape != r.shape or not (np.isfinite(w).all() and (w >= 0.0).all()):
                raise ValueError(f"seat {seat}'s weight must be finite, non-negative, one per row")
            if self.spec.granularity == "infoset" and r.size > self.spec.budget:
                raise ValueError(
                    f"an infoset set holds at most the budget, {self.spec.budget}, rows a seat; got {r.size}"
                )
            if self.spec.granularity == "infoset" and np.any(w != 1.0):
                # Its rows are served, never drawn: a weight there would read as one that mattered.
                raise ValueError(f"an infoset set's weights are all 1 (its rows are not drawn); seat {seat}'s are not")
            for array in (r, w, g):
                array.setflags(write=False)
            rows.append(r)
            weight.append(w)
            chosen.append(g)
        object.__setattr__(self, "built_at", int(self.built_at))
        object.__setattr__(self, "rows", tuple(rows))
        object.__setattr__(self, "weight", tuple(weight))
        object.__setattr__(self, "groups", tuple(chosen))

    def rows_for(self, t: int, seat: int, seed: int) -> np.ndarray:
        """The rows seat `seat` boosts at iteration t: B of the pool without replacement ∝ weight, sorted.

        Fewer when the pool has fewer than B rows of positive weight (then
        all of them). `infoset` serves its fixed rows; `pcs` serves every
        pool row of the spots `spots_for` draws — the whole spot, since
        `choose` pools spots whole — zero-weight rows included, since the
        spot call computes them all and the phase's own arrival decides what
        is treated. Deterministic in (seed, t, seat, `spec.stream`). Refuses
        an iteration outside [built_at, built_at + refresh): a stale set is a
        missed refresh.
        """
        self._check_draw(t, seat, seed)
        rows, weight = self.rows[seat], self.weight[seat]
        if self.spec.granularity == "infoset":
            return rows.copy()
        if self.spec.granularity == "pcs":
            return rows[np.isin(spot_of_row()[rows], self.spots_for(t, seat, seed))]
        positive = weight > 0.0
        if np.count_nonzero(positive) <= self.spec.budget:
            return rows[positive]
        # Exponential keys: E / w with E ~ Exp(1), the B smallest. A weight of 0
        # gives an infinite key, never among them. One key per pool row, so a
        # row's key does not depend on which other rows have weight.
        stream = target_stream(seed=seed, t=t, seat=seat, stream=self.spec.stream)
        with np.errstate(divide="ignore"):
            keys = stream.standard_exponential(rows.size) / weight
        return np.sort(rows[np.argpartition(keys, self.spec.budget - 1)[: self.spec.budget]])

    def spots_for(self, t: int, seat: int, seed: int) -> np.ndarray:
        """The spots seat `seat` boosts at iteration t under `pcs`: B of the pool's spots without replacement ∝ summed weight, sorted.

        The same exponential-key draw as `rows_for`, one key per pool spot
        over the sum of its rows' weights, so a spot the walk cannot reach
        (sum 0) is never drawn and fewer than B spots are served when the
        pool has fewer with positive weight. Refused for any other
        granularity: only `pcs` draws spots.
        """
        if self.spec.granularity != "pcs":
            raise ValueError(f"spots_for draws spots for the pcs arm; this set is {self.spec.granularity!r}")
        self._check_draw(t, seat, seed)
        rows, weight = self.rows[seat], self.weight[seat]
        ids, inverse = np.unique(spot_of_row()[rows], return_inverse=True)
        total = np.bincount(inverse, weights=weight, minlength=ids.size)
        positive = total > 0.0
        if np.count_nonzero(positive) <= self.spec.budget:
            return ids[positive].astype(np.int64)
        stream = target_stream(seed=seed, t=t, seat=seat, stream=self.spec.stream)
        with np.errstate(divide="ignore"):
            keys = stream.standard_exponential(ids.size) / total
        return np.sort(ids[np.argpartition(keys, self.spec.budget - 1)[: self.spec.budget]]).astype(np.int64)

    def _check_draw(self, t: int, seat: int, seed: int) -> None:
        if not _is_int(seat) or seat not in SEATS:
            raise ValueError(f"seat must be one of {SEATS}, got {seat!r}")
        for name, value in (("t", t), ("seed", seed)):
            if not _is_int(value):
                raise ValueError(f"{name} must be an int, got {value!r}")
        if not (self.built_at <= t < self.built_at + self.spec.refresh):
            raise ValueError(
                f"this set serves iterations {self.built_at} to {self.built_at + self.spec.refresh - 1}, "
                f"not iteration {t}: refresh it"
            )

    # -- the file ------------------------------------------------------------

    def save(self, path: Path) -> None:
        """Write the set to one `.npz`, atomically: a temp file renamed into place."""
        path = Path(path)
        temporary = path.with_name(path.name + ".tmp")
        arrays = {key: np.asarray(value) for key, value in asdict(self.spec).items()}
        for seat in SEATS:
            arrays[f"rows{seat}"] = self.rows[seat]
            arrays[f"weight{seat}"] = self.weight[seat]
            arrays[f"groups{seat}"] = self.groups[seat]
        # Through an open file, so NumPy does not append `.npz` to the name.
        with temporary.open("wb") as file:
            np.savez(file, built_at=np.asarray(self.built_at), **arrays)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)

    @classmethod
    def load(cls, path: Path) -> TargetSet:
        """Read a saved set; a file without every key is refused by name."""
        path = Path(path)
        with np.load(path, allow_pickle=False) as saved:
            missing = [key for key in _FILE_KEYS if key not in saved.files]
            if missing:
                raise ValueError(f"{path} is not a target set (no {missing[0]!r})")
            data = {key: saved[key] for key in _FILE_KEYS}
        # `.item()` turns each 0-d array back into the Python scalar it was
        # saved from (str, int, float or bool), which the spec then checks.
        spec = TargetSpec(**{key: data[key].item() for key in _SPEC_KEYS})
        return cls(
            spec=spec,
            built_at=int(data["built_at"]),
            rows=(data["rows0"], data["rows1"]),
            weight=(data["weight0"], data["weight1"]),
            groups=(data["groups0"], data["groups1"]),
        )

# ---------------------------------------------------------------------------
# The refresh
# ---------------------------------------------------------------------------

# (seat, pool rows) → each row's draw weight: the walk's arrival rate there.
Arrival = Callable[[int, np.ndarray], np.ndarray]

def target_set(
    spec: TargetSpec,
    *,
    t: int,
    leak: np.ndarray | None,
    frequency: np.ndarray | None,
    memories: tuple[Reservoir, Reservoir],
    walks: int,
    arrival: Arrival,
) -> TargetSet:
    """Both seats' choice for the R iterations from t on: noise from `memories`, groups by `choose`, weights from `arrival`.

    `leak` and `frequency` are whole-game per-row arrays (each row carries its
    own seat's gain and frequency); `random` reads neither and may be given
    None. `memories` are the two seats' advantage memories and `walks` the
    walks per iteration, K. `arrival(seat, rows)` is asked once per seat for
    the pool's rows only, and never for `infoset`, whose rows are not drawn;
    a `pcs` pool is whole spots, which `BoostTargets.spot_arrivals` prices
    at a fraction of the per-row cost, the refresher's business.
    """
    rows, weight, chosen = [], [], []
    for seat in SEATS:
        noisy = (
            None
            if spec.granularity == "random"
            else noise(
                memories[seat], groups(spec.granularity, seat), walks=walks, alpha=spec.alpha, cap=spec.noise_cap
            )
        )
        pool, picked = choose(spec, seat=seat, leak=leak, frequency=frequency, noise_of_group=noisy)
        if spec.granularity == "infoset":
            drawn = np.ones(pool.size)
        else:
            drawn = np.asarray(arrival(seat, pool), dtype=np.float64)
            if drawn.shape != pool.shape or not (np.isfinite(drawn).all() and (drawn >= 0.0).all()):
                raise ValueError(
                    f"arrival must give one finite, non-negative weight per pool row ({pool.size:,}) "
                    f"for seat {seat}, got shape {drawn.shape}"
                )
        rows.append(pool)
        weight.append(drawn)
        chosen.append(picked)
    return TargetSet(spec=spec, built_at=t, rows=tuple(rows), weight=tuple(weight), groups=tuple(chosen))

class Refresher(Protocol):
    """What the boost stage calls every R iterations for the set it draws from.

    Called before iteration t's walks with the table as the walks will read
    it and the two seats' advantage memories; the set it returns is built at
    t. Whatever else a refresher needs — the exact average whose leak it
    measures, the meter itself — it is given when it is built, so the loop
    hands over only what the loop has. The grader-backed one is
    `scripts/deepcfr/targeting_refresh.py`'s `GraderRefresher`; the trainer
    is handed one and never builds it, so the package stays clear of the
    meter.
    """

    def __call__(self, *, t: int, table: PackedTable, memories: tuple[Reservoir, Reservoir]) -> TargetSet: ...
