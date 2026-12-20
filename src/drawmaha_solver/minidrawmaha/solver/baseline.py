"""The baseline store: what a VR-MCCFR walk reads at its two sampled returns, and how it learns.

`mccfr.traverse` samples at two places — a chance node picks one card, the
opponent's node picks one action — and returns the branch it followed. With
a baseline b over the node's outcomes (Schmid, Burch, Lanctot, Lisý,
Morrill & Bowling, AAAI 2019, arXiv 1809.03057) the return becomes

    Σₒ qₒ · bₒ  +  (û_picked − b_picked),

q the picking probabilities (the deck's, or σ), û the sampled value of the
branch followed. Its expectation over the pick is Σₒ qₒ · E[ûₒ] whatever b
is, so any baseline fixed before the draw leaves every regret unbiased;
what b buys is a smaller surprise û − b, and so less noise. This module is
the store of b and nothing about the walk: a flat float64 array, a scheme
that maps a node to the positions of its outcomes in that array, and the
update that moves a position toward a sampled value.

**Two schemes, and their union.**

- `row` keeps a baseline at the OPPONENT's decisions only, one value per
  legal action, at the packed table's own slot for the opponent's infoset
  key — the regret layout, `table.cumulative_regret.size` positions, so a
  worker that already lays the regret array over a shared block can lay
  this one the same way. It averages over the traverser's hands and over
  everything below; it sees the opponent's hand and public history exactly.
  A chance node gets nothing (`locate` is None, the walk returns the plain
  sample there).
- `class` keeps a baseline at every chance node and opponent decision,
  keyed by the public node (walked once from one representative deal, every
  signature of kind, board count, draws, betting and hole lengths), by each
  seat's hand class (`InnerCategory` of a three-card hole, or 0 mid-draw,
  and `OuterCategory` against a two-card board, or 0 before it), and by the
  outcome: the dealt card's deck index at a chance node, so "the 4♣ on the
  board given these two classes" is one position whatever the live stub
  was, and the action's column at a decision. 56 classes a seat, a fan of
  15 (the deck), about 110 MB.
- `both` is `row` at decisions and `class` at chance nodes, the class part
  laid after the row part.

**The update** is Schmid's decaying average, b ← (1 − α)·b + α·û with
α = 0.5, applied to each record in the order the walks made them, so a
position sampled twice in one phase folds both. It runs after a lockstep
phase from the walks' records, never during one: within a phase every walk
reads the same b, which is what keeps the sample a function of (seed, t,
seat, k) and the correction unbiased.
"""

from __future__ import annotations

import numbers
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Literal, Protocol

import numpy as np

from drawmaha_solver.minidrawmaha.rules.cards import DECK
from drawmaha_solver.minidrawmaha.rules.game import MiniState, NodeKind
from drawmaha_solver.minidrawmaha.rules.hands import HOLE_CARDS, inner_score, outer_score
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

Scheme = Literal["row", "class", "both"]
SCHEMES: tuple[Scheme, ...] = ("row", "class", "both")

# Schmid et al.'s decay: half the old value, half the new sample.
DEFAULT_ALPHA = 0.5

# The class scheme's shape: inner category 0–6 (0 mid-draw) × outer category
# 0–7 (0 before the second board card) a seat, and a fan the size of the deck.
_INNER_CLASSES = 7
_OUTER_CLASSES = 8
_CLASSES = _INNER_CLASSES * _OUTER_CLASSES
_FAN = len(DECK)

# ---------------------------------------------------------------------------
# Indexes: node → positions
# ---------------------------------------------------------------------------

class Index(Protocol):
    """A scheme: how many positions it keeps, and which of them a node's outcomes read."""

    @property
    def size(self) -> int: ...

    def locate(self, state: MiniState) -> np.ndarray | None:
        """The positions of `state`'s outcomes (chance cards or legal actions), in `chance_outcomes` or `legal_actions` order; None where the scheme keeps nothing here."""
        ...

class RowIndex:
    """The `row` scheme: an opponent decision's legal actions at the key's packed slot; nothing at a chance node.

    `table` supplies the whole game's slot arithmetic (its arrays are never
    touched). `size` is the regret layout's, so the store can share a block
    the way the regret array does.
    """

    def __init__(self, table: PackedTable) -> None:
        self._table = table
        self._size = int(table.cumulative_regret.size)

    @property
    def size(self) -> int:
        return self._size

    def locate(self, state: MiniState) -> np.ndarray | None:
        if state.is_chance_node():
            return None
        _, start, width = self._table.slot_of(state.infoset())
        return start + np.arange(width)

class ClassIndex:
    """The `class` scheme: (public node, hero class, opponent class, outcome) laid densely, chance nodes and decisions alike.

    `offset` shifts every position (the `both` scheme lays this part after
    the row part). A chance outcome's position is its dealt card's deck
    index; a decision's is the action's column, so a draw's four throws
    and a bet's two or three actions both fit under the deck-sized fan.
    """

    def __init__(self, offset: int = 0) -> None:
        self._offset = int(offset)
        self._nodes = _public_nodes()

    @property
    def size(self) -> int:
        return len(self._nodes) * _CLASSES * _CLASSES * _FAN

    def locate(self, state: MiniState) -> np.ndarray | None:
        node = self._nodes[_signature(state)]
        base = self._offset + ((node * _CLASSES + _hand_class(state, 0)) * _CLASSES + _hand_class(state, 1)) * _FAN
        if state.is_chance_node():
            # Every outcome is one card: a board card, or the one replacement a throw brings.
            return base + np.fromiter((DECK.index(cards[0]) for cards, _ in state.chance_outcomes()), dtype=np.int64)
        return base + np.arange(len(state.legal_actions()))

class BothIndex:
    """The `both` scheme: `row` at decisions, `class` at chance nodes, on disjoint ranges."""

    def __init__(self, table: PackedTable) -> None:
        self._row = RowIndex(table)
        self._class = ClassIndex(offset=self._row.size)

    @property
    def size(self) -> int:
        return self._row.size + self._class.size

    def locate(self, state: MiniState) -> np.ndarray | None:
        return self._class.locate(state) if state.is_chance_node() else self._row.locate(state)

def _signature(state: MiniState) -> tuple:
    """What a public node is, with the cards taken out: kind, board count, draws, betting, and how many cards each seat holds (short mid-draw)."""
    return (state.kind, len(state.board), state.draws, state.betting, tuple(len(hole) for hole in state.holes))

def _hand_class(state: MiniState, seat: int) -> int:
    """Seat `seat`'s hand class at `state`, 0–55: inner category (0 while a replacement is owed) × 8 + outer category (0 before the second board card)."""
    hole = state.holes[seat]
    inner = int(inner_score(hole).category) if len(hole) == HOLE_CARDS else 0
    outer = int(outer_score(hole, state.board).category) if len(hole) == HOLE_CARDS and len(state.board) == 2 else 0
    return inner * _OUTER_CLASSES + outer

@cache
def _public_nodes() -> dict[tuple, int]:
    """Every public signature a hand can pass through, numbered in discovery order, from one representative deal.

    Chance nodes follow their first outcome and decisions every action;
    signatures hold no cards, so one deal reaches them all. About three
    hundred of them (terminals included, harmlessly).
    """
    root = MiniState(holes=(DECK[0:HOLE_CARDS], DECK[HOLE_CARDS : 2 * HOLE_CARDS]))
    numbered: dict[tuple, int] = {}
    pending = [root]
    while pending:
        state = pending.pop()
        key = _signature(state)
        if key in numbered:
            continue
        numbered[key] = len(numbered)
        if state.kind is NodeKind.CHANCE:
            pending.append(state.apply_chance(state.chance_outcomes()[0][0]))
        elif state.kind is NodeKind.DECISION:
            pending.extend(state.apply(action) for action in state.legal_actions())
    return numbered

def _index(scheme: str, table: PackedTable) -> Index:
    if scheme == "row":
        return RowIndex(table)
    if scheme == "class":
        return ClassIndex()
    if scheme == "both":
        return BothIndex(table)
    raise ValueError(f"scheme must be one of {SCHEMES}, got {scheme!r}")

# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------

class Baseline:
    """The baseline values of one run under one scheme, and the decaying-average update that moves them.

    `values` is float64 `(index.size,)` in chips, the traverser's expected
    chips below each outcome as last estimated, zero where never sampled
    (zero is plain MCCFR: Σ q·0 + û − 0 = û). `locate(state)` hands the
    walk the positions to read; `update(records)` takes (position, sampled
    value) pairs in walk order after a phase. `new_baseline` builds one;
    `save`/`load` carry it as resume state.
    """

    def __init__(self, scheme: Scheme, index: Index, *, alpha: float = DEFAULT_ALPHA, values: np.ndarray | None = None) -> None:
        if isinstance(alpha, bool) or not isinstance(alpha, numbers.Real) or not 0.0 < alpha <= 1.0:
            raise ValueError(f"alpha must be in (0, 1], got {alpha!r}")
        if values is None:
            values = np.zeros(index.size)
        elif values.shape != (index.size,):
            raise ValueError(f"values are {values.shape}, and the {scheme!r} scheme keeps {index.size:,} positions")
        self.scheme: Scheme = scheme
        self.alpha = float(alpha)
        self.values = values
        self._index = index

    def locate(self, state: MiniState) -> np.ndarray | None:
        """The positions of `state`'s outcomes under the scheme, or None where it keeps no baseline (the walk then returns the plain sample)."""
        return self._index.locate(state)

    def update(self, records: Sequence[tuple[int, float]]) -> None:
        """Fold each (position, sampled value) into `values` in order: b ← (1 − α)·b + α·û; a position outside the array raises before anything moves."""
        size = self.values.size
        if any(not 0 <= position < size for position, _ in records):
            raise IndexError(f"a baseline record names a position outside the array's {size:,}")
        alpha, keep = self.alpha, 1.0 - self.alpha
        values = self.values
        for position, sampled in records:
            values[position] = keep * values[position] + alpha * sampled

    def save(self, path: Path) -> None:
        """Write the scheme, α and the values to one `.npz` (through an open file, so NumPy keeps the name as given)."""
        with Path(path).open("wb") as file:
            np.savez(file, scheme=np.str_(self.scheme), alpha=np.float64(self.alpha), values=self.values)

    @classmethod
    def load(cls, path: Path, table: PackedTable) -> Baseline:
        """A saved store over `table`'s layout; refuses a file whose values do not fit its scheme."""
        with np.load(Path(path), allow_pickle=False) as saved:
            scheme = str(saved["scheme"])
            return cls(scheme, _index(scheme, table), alpha=float(saved["alpha"]), values=np.asarray(saved["values"], dtype=np.float64))

def new_baseline(scheme: str, table: PackedTable, *, alpha: float = DEFAULT_ALPHA) -> Baseline:
    """A zero store under `scheme` over `table`'s whole-game layout: plain MCCFR until its first update."""
    return Baseline(scheme, _index(scheme, table), alpha=alpha)
