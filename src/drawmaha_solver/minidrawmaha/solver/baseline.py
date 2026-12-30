"""The baseline store: what a VR-MCCFR walk reads at its two sampled returns, and how it learns.

`mccfr.traverse` samples at two places — a chance node picks one card, the
opponent's node picks one action — and returns the branch it followed. With
a baseline b over the node's outcomes (Schmid, Burch, Lanctot, Moravčík,
Kadlec & Bowling, AAAI 2019, arXiv 1809.03057) the return becomes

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
  15 (the deck), 369 public nodes: about 139 MB (`test_baseline.py`
  recomputes the count and both sizes). The key names no seat, so a
  chance position is written by BOTH seats' walks. It therefore holds
  chips to SEAT 0 (`pooled`): seat 1's walk negates what it reads and what
  it records, and the two seats' samples agree in sign and share the
  warm-up. Before the fold (the store the Stage 1 race of 2026-12-20 was
  graded with) a chance position held the pooled mean of opposite-sign
  samples, pulled toward zero. Two single measurements, neither repeated
  over seeds: under one random σ (2,000 deals walked by each seat), over
  the 1,371 chance positions both seats sampled five or more times, the
  per-seat means correlated at −0.57 and the pooled mean was about half
  either seat's; and in one trained store at t = 50 the chance positions
  read 2.5 chips against 4.9 at the decisions. The correction was unbiased either way,
  since any b fixed before the draw is; the fold only changes how much
  it removes. A decision position is the acting seat's alone, fixed by
  the betting signature, so the fold is a constant sign there.
- `both` is `row` at decisions and `class` at chance nodes, the class part
  laid after the row part.
- `hero` keys every sampled node by the TRAVERSER's exact hand state (the
  455 holes × 16 thrown-card slots of `boost_target.state_index`, the
  pre-throw hole while its replacement is owed), the public node and the
  outcome (the dealt card, or the action), so it sees exactly what a board
  card or a drawn card does to the traverser's own hand and averages only
  over the opponent's; 369 × 7,280 × 15 positions, about 322 MB.

**The update** is Schmid's decaying average, b ← (1 − α)·b + α·û with
α = 0.5, applied to each record in the order the walks made them, so a
position sampled twice in one phase folds both; or, with `alpha=None`, the
running mean of every sample a position has seen (a count rides beside the
values). The decay suits a store keyed by the full history in a small game,
where b converges to the true value in a few visits; a bucket that pools
many hands needs the long memory, because a half-and-half blend of
unrelated samples is itself a noisy number and the correction then adds
its noise instead of taking any away (measured 2026-12-20: 1.7–1.9× the
plain spread under `class` at α = 0.5). It runs after a lockstep phase
from the walks' records, never during one: within a phase every walk reads
the same b, which is what keeps the sample a function of (seed, t, seat, k)
and the correction unbiased.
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
from drawmaha_solver.minidrawmaha.rules.settings import GameSettings, recorded
from drawmaha_solver.minidrawmaha.solver.boost_target import N_STATES, state_index
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

Scheme = Literal["row", "class", "both", "hero"]
SCHEMES: tuple[Scheme, ...] = ("row", "class", "both", "hero")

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
    """A scheme: how many positions it keeps, which of them a node's outcomes read, and whether both seats share them."""

    # True when the key leaves the traverser out, so seat 0's and seat 1's walks
    # land on the same positions: a value there is chips to SEAT 0, and the walk
    # negates seat 1's reads and records (`mccfr._corrected`). Without the fold
    # the two seats' opposite-sign samples pull a shared position toward zero
    # (measured 2026-12-20 on the class store at t = 50: chance positions
    # read 2.5 chips against 4.9 at the decisions only one seat visits).
    pooled: bool

    @property
    def size(self) -> int: ...

    def locate(self, state: MiniState, traverser: int) -> np.ndarray | None:
        """The positions of `state`'s outcomes (chance cards or legal actions), in `chance_outcomes` or `legal_actions` order, for a walk whose traverser is `traverser`; None where the scheme keeps nothing here."""
        ...

class RowIndex:
    """The `row` scheme: an opponent decision's legal actions at the key's packed slot; nothing at a chance node.

    `table` supplies the whole game's slot arithmetic (its arrays are never
    touched). `size` is the regret layout's, so the store can share a block
    the way the regret array does.
    """

    pooled = True

    def __init__(self, table: PackedTable) -> None:
        self._table = table
        self._size = int(table.cumulative_regret.size)
        self.settings = table.settings

    @property
    def size(self) -> int:
        return self._size

    def locate(self, state: MiniState, traverser: int) -> np.ndarray | None:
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
    The public nodes are `settings`'s game's, so the store's size moves
    with the stack.
    """

    pooled = True

    def __init__(self, settings: GameSettings, offset: int = 0) -> None:
        self._offset = int(offset)
        self._nodes = _public_nodes(settings)
        self.settings = settings

    @property
    def size(self) -> int:
        return len(self._nodes) * _CLASSES * _CLASSES * _FAN

    def locate(self, state: MiniState, traverser: int) -> np.ndarray | None:
        node = self._nodes[_signature(state)]
        base = self._offset + ((node * _CLASSES + _hand_class(state, 0)) * _CLASSES + _hand_class(state, 1)) * _FAN
        return base + _outcomes(state)

class BothIndex:
    """The `both` scheme: `row` at decisions, `class` at chance nodes, on disjoint ranges."""

    pooled = True

    def __init__(self, table: PackedTable) -> None:
        self._row = RowIndex(table)
        self._class = ClassIndex(table.settings, offset=self._row.size)
        self.settings = table.settings

    @property
    def size(self) -> int:
        return self._row.size + self._class.size

    def locate(self, state: MiniState, traverser: int) -> np.ndarray | None:
        return self._class.locate(state, traverser) if state.is_chance_node() else self._row.locate(state, traverser)

class HeroIndex:
    """The `hero` scheme: (public node, the traverser's exact hand state, outcome), every sampled node, laid densely.

    The hand state is `boost_target.state_index` of the traverser's hole and
    thrown card; while the traverser's own replacement is owed (its hole is
    short at that chance node) the pre-throw hole stands in, so the key
    names the hand the throw came from.
    """

    # The traverser's hand is in the key, so the two seats never share a position.
    pooled = False

    def __init__(self, settings: GameSettings) -> None:
        self._nodes = _public_nodes(settings)
        self.settings = settings

    @property
    def size(self) -> int:
        return len(self._nodes) * N_STATES * _FAN

    def locate(self, state: MiniState, traverser: int) -> np.ndarray | None:
        node = self._nodes[_signature(state)]
        base = (node * N_STATES + _hero_state(state, traverser)) * _FAN
        return base + _outcomes(state)

def _outcomes(state: MiniState) -> np.ndarray:
    """A node's outcomes as offsets under a deck-sized fan: the dealt card's deck index at a chance node (every outcome is one card), the action's column at a decision."""
    if state.is_chance_node():
        return np.fromiter((DECK.index(cards[0]) for cards, _ in state.chance_outcomes()), dtype=np.int64)
    return np.arange(len(state.legal_actions()))

def _hero_state(state: MiniState, seat: int) -> int:
    """Seat `seat`'s exact hand state at `state`, 0–7,279: (hole, thrown card), or the pre-throw hole while its replacement is owed."""
    hole, thrown = state.holes[seat], state.discards[seat]
    if len(hole) < HOLE_CARDS:
        return state_index(tuple(hole) + tuple(thrown), ())
    return state_index(hole, thrown)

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
def _public_nodes(settings: GameSettings) -> dict[tuple, int]:
    """Every public signature a hand of `settings`'s game can pass through, numbered in discovery order, from one representative deal.

    Chance nodes follow their first outcome and decisions every action;
    signatures hold no cards, so one deal reaches them all. At 26 chips, 369
    of them: 141 decisions, 50 chance nodes and 178 terminals (the terminals
    are numbered harmlessly, nothing reads them). Cached per game.
    """
    root = MiniState(
        holes=(DECK[0:HOLE_CARDS], DECK[HOLE_CARDS : 2 * HOLE_CARDS]), settings=settings
    )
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

def index_for(scheme: str, table: PackedTable) -> Index:
    """The scheme's index over `table`'s whole-game layout, by name; a worker rebuilds one over its own table to lay a shared array under it."""
    if scheme == "row":
        return RowIndex(table)
    if scheme == "class":
        return ClassIndex(_game_of(table))
    if scheme == "both":
        _game_of(table)
        return BothIndex(table)
    if scheme == "hero":
        return HeroIndex(_game_of(table))
    raise ValueError(f"scheme must be one of {SCHEMES}, got {scheme!r}")

def _game_of(table: PackedTable) -> GameSettings:
    """The game `table` was allocated for, which the class and hero schemes lay their public nodes out from; refuses a table that names none."""
    if table.settings is None:
        raise ValueError("this scheme is laid out from the table's game, and the table holds no keys to name one")
    return table.settings

# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------

class Baseline:
    """The baseline values of one run under one scheme, and the decaying-average update that moves them.

    `values` is float64 `(index.size,)` in chips: at each outcome, the
    mean of the sampled values below it as last estimated — chips to seat 0
    under a pooled scheme (`pooled`, every scheme but `hero`), chips to the
    walk's traverser under `hero` — zero where never sampled
    (zero is plain MCCFR: Σ q·0 + û − 0 = û). `locate(state)` hands the
    walk the positions to read; `update(records)` takes (position, sampled
    value) pairs in walk order after a phase. `new_baseline` builds one;
    `save`/`load` carry it as resume state.
    """

    def __init__(
        self,
        scheme: Scheme,
        index: Index,
        *,
        alpha: float | None = DEFAULT_ALPHA,
        values: np.ndarray | None = None,
        counts: np.ndarray | None = None,
    ) -> None:
        if alpha is not None and (isinstance(alpha, bool) or not isinstance(alpha, numbers.Real) or not 0.0 < alpha <= 1.0):
            raise ValueError(f"alpha must be in (0, 1] or None for the running mean, got {alpha!r}")
        if values is None:
            values = np.zeros(index.size)
        elif values.shape != (index.size,):
            raise ValueError(f"values are {values.shape}, and the {scheme!r} scheme keeps {index.size:,} positions")
        if counts is None:
            counts = np.zeros(index.size, dtype=np.int64)
        elif counts.shape != (index.size,):
            raise ValueError(f"counts are {counts.shape}, and the {scheme!r} scheme keeps {index.size:,} positions")
        self.scheme: Scheme = scheme
        self.alpha: float | None = None if alpha is None else float(alpha)
        # Whether a position is shared by both seats (then it holds chips to
        # seat 0 and the walk folds the sign). Every `Index` declares it; one
        # without the flag is refused here rather than guessed at.
        self.pooled: bool = bool(index.pooled)
        self.values = values
        # How many samples each position has folded in; the running mean's
        # denominator. Under a decay the update never reads it: it is kept,
        # saved and shared all the same, as a record of the store's fill.
        self.counts = counts
        self._index = index
        # The game the positions were laid out for, which `save` records;
        # None under an index of another game altogether (Leduc's).
        self.settings: GameSettings | None = getattr(index, "settings", None)

    def locate(self, state: MiniState, traverser: int = 0) -> np.ndarray | None:
        """The positions of `state`'s outcomes under the scheme for a walk traversed by `traverser`, or None where it keeps no baseline (the walk then returns the plain sample)."""
        return self._index.locate(state, traverser)

    def update(self, records: Sequence[tuple[int, float]]) -> None:
        """Fold each (position, sampled value) into `values` in order — b ← (1 − α)·b + α·û, or the running mean when α is None — counting each; a position outside the array raises before anything moves."""
        size = self.values.size
        if any(not 0 <= position < size for position, _ in records):
            raise IndexError(f"a baseline record names a position outside the array's {size:,}")
        values, counts = self.values, self.counts
        if self.alpha is None:
            for position, sampled in records:
                counts[position] += 1
                values[position] += (sampled - values[position]) / counts[position]
            return
        alpha, keep = self.alpha, 1.0 - self.alpha
        for position, sampled in records:
            counts[position] += 1
            values[position] = keep * values[position] + alpha * sampled

    def save(self, path: Path) -> None:
        """Write the scheme, α, the values and the game to one `.npz` (through an open file, so NumPy keeps the name as given)."""
        game = {} if self.settings is None else {"settings": np.asarray(self.settings.record(), dtype=np.int64)}
        with Path(path).open("wb") as file:
            np.savez(
                file,
                scheme=np.str_(self.scheme),
                # NaN stands for None: the running mean has no decay.
                alpha=np.float64(np.nan if self.alpha is None else self.alpha),
                values=self.values,
                counts=self.counts,
                **game,
            )

    @classmethod
    def load(cls, path: Path, table: PackedTable) -> Baseline:
        """A saved store over `table`'s layout; refuses a file whose values do not fit its scheme, or whose game is not the table's.

        A store saved before settings existed was the 26-chip game's
        (`settings.recorded`). The game is checked first because two games
        with one tree shape have stores of one size, and the values of one
        are chips of the other's pots.
        """
        with np.load(Path(path), allow_pickle=False) as saved:
            was = recorded(saved["settings"] if "settings" in saved.files else None)
            if table.settings is not None and was != table.settings:
                raise ValueError(
                    f"the store is of the game ({was}), and this table is of the game ({table.settings})"
                )
            scheme = str(saved["scheme"])
            alpha = float(saved["alpha"])
            return cls(
                scheme,
                index_for(scheme, table),
                alpha=None if np.isnan(alpha) else alpha,
                values=np.asarray(saved["values"], dtype=np.float64),
                counts=np.asarray(saved["counts"], dtype=np.int64),
            )

def new_baseline(scheme: str, table: PackedTable, *, alpha: float | None = DEFAULT_ALPHA) -> Baseline:
    """A zero store under `scheme` over `table`'s whole-game layout: plain MCCFR until its first update; `alpha=None` keeps running means."""
    return Baseline(scheme, index_for(scheme, table), alpha=alpha)
