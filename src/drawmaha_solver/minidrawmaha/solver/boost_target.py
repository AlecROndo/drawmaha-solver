"""The boost target: extra samples of a high-noise row's regret, unbiased, with the exact sum as their limit.

Rung 4 learns every infoset from the regret samples the walks bank there,
`r = u − ⟨σ, u⟩` with one opponent hand and one line of opponent play drawn
per visit (`mccfr.traverse`, `lockstep.walk`). At a rare round-2 row a visit
comes once in thousands of iterations and its sample swings by chips, almost
all of it the opponent's hidden hand. This module draws more samples of that
same quantity at a chosen row: it starts at the row, faces the opponent's
whole range (or k hands of it), and plays
the hand out with each source of randomness below — the board card, both
seats' replacements, the opponent's actions — sampled k of n or enumerated,
as a `Sampling` names. With every source enumerated (`EXACT`) the target is
the exact conditional mean the walk's samples estimate, and that is what the
tests pin the sampled forms to. A later stage (the "boost") banks the target
at the weight the walk's samples would have carried there, so a targeted
infoset is learned from a few good samples instead of a handful of noisy
ones. Against the whole range the opponent's hidden hand — nearly all of a
walk sample's spread — is gone, but a low-k form is not lower-noise than a
walk sample by construction: a k-of-n fan here is public, so it can keep a
branch that is dead for the hand at hand (the board card among a throw's 12
replacements, a held card among the 14 second-board cards) and scales the
live ones up to pay for it, where the walk deals only live cards. Unbiased
either way; how much noise a form leaves is measured, not assumed.

**What is sampled, and why each stays unbiased.** Every sampled source
replaces a sum over n branches by k of them, so that the expectation over
the draw is the sum:

- a chance fan (the second board card, 14 branches; a throw's replacement,
  12 per hand, for either seat) keeps k of its n branches without
  replacement, each scaled n/k: each branch is kept with probability k/n;
- the opponent's actions send each opponent state's weight down k actions
  drawn from its σ at 1/k each, instead of splitting it by σ: the expected
  share of an action is σ(a);
- the opponent range draws k states per physical entry in proportion to
  their weight, among those sharing no card with the entry's own state, each
  carrying 1/k of the entry's total;
- `playouts` independent play-outs are averaged.

The traverser's own actions are never sampled, as the walk never samples
them: the regret is defined against each of them. The arrival — the ratio's
denominator below — is always exact. It is the cheap half (the opponent's
reach, back-solved upward, never sampled), and an exact denominator under an
unbiased numerator keeps the ratio unbiased; a sampled one would not, since
the mean of a ratio is not the ratio of the means. Each row draws from
`default_rng([seed, t, seat, row, _STREAM_TAG])`, its own stream, independent
of the walk's, so a row's target depends on (seed, t, seat, row) and never on
which rows share the call.

**What is computed.** For a row standing for the key I of seat `seat`:

    regret(I, a) = Σ_{b,h,o} w(b,h,o) · (v(a | b,h,o) − v(I | b,h,o))  /  Σ_{b,h,o} w(b,h,o)
    arrival(I)   = Σ_{b,h,o} w(b,h,o)
    w(b,h,o)     = deal(h) · r_b[o] · compat_{b,h}[o]

where (b, h) runs over every PHYSICAL entry of the key — a board row in the
order it came, and the seat's physical (hole, thrown card) — and o over the
opponent's physical states. `r_b[o]` is the reach of the deck and the
opponent at the row's public point on board b: the opponent's deal weight,
the chance probability of every card dealt along the path, and the
opponent's σ at each of its decisions, pushed through its draw. `compat`
is one where the two seats' cards are disjoint. `deal(h)` is the
traverser's own deal probability — seat 0 carries 1/100,100 per allowed
pair and seat 1 carries 1 (the grader's convention in `_weights`, restated
here) — and at a post-draw state it is the sum over the three pre-draw holes
that could have become it, because the key forgets which card was drawn and
the walk arrives through any of them. `v(a | b,h,o)` is the traverser's
expected chips below action a with both seats at σ and the deck averaged.

**Why the ratio, and why the traverser's own σ never enters the weight.**
The walk enumerates the traverser's own actions, so how often it arrives at
I is the deck's and the opponent's doing alone: `arrival` is exactly the
expected number of visits per walk, and `regret` is the conditional mean of
the banked sample given a visit — `E[r | reach]`. Normalising by Σ w is what
makes the exact row commensurable with the sampled ones: a sampled row's
target is one draw of r, so its expectation is this ratio, and the boost's
row weight, `K · arrival · t`, restores the total weight the K walks would
have put there. Dropping the denominator, or weighting every target 1,
would be a "teleport" that over-weights the rare rows it lands on, which is
the bias the targeted-sampling plan (kept, like the rung-3 plan, outside
the repo on Alec's machine under `~/Desktop/Claude/poker/`) exists to
avoid. The traverser's own σ enters only inside `v(I) = ⟨σ, v(·)⟩`, the
regret's baseline, as it does in the walk. One caveat on "visits": a walk
can bank a row twice (about one traversal in a thousand, through the suit
relabelling), so `arrival` is the expected number of visits per walk, a
probability but for those, and `regret` is the mean banked sample per
visit.

**The spot form: every row of a public spot from one play-out.** A public
spot is a point and the suit pattern of its board (`spots`, 5,185 in the
whole game); its three or six physical boards are one board's images under
the relabellings, and they carry every physical entry of every key with
that pattern. `BoostTargets.spot_targets` carries every live hero state on
those boards through the same recursion at once — the opponent's reach, σ
gathers and pushes once per board, hero's side vectorised — and folds each
(board, state) onto its row through the key map, so it is `targets` for the
whole spot, row for row under `EXACT` and in expectation otherwise, at a
fiftieth of the cost (39–73× measured 2026-12-18; the tests print it). This
is Johanson's public chance sampling in the boost's frame, against the
per-row form's self-public chance sampling: the public randomness — the
second board card, the opponent's replacements and actions — is drawn once
for the spot and shared by every hero hand there, so the spot's rows are
correlated and each still unbiased — to within the sorted showdown's floor
at a post-throw spot: a compatible weight under 1e-12 of a board's total
snaps to 0, so a row that rare reads as unreached and is skipped rather than
boosted (`_SORTED_FLOOR`). A spot draws from `default_rng([seed,
t, seat, spot, _SPOT_TAG])`, its own stream; a range count is refused,
since a draw of opponent hands per hero entry is what the sharing removes.

**Why every physical entry is summed.** A key is a suit orbit of one
picture — up to six physical (board, state) pairs, fewer when the picture
has a suit symmetry. In the full game a global suit relabelling maps the
whole game onto itself and σ is read in key space, so the six entries
carry identical numbers and one representative times the orbit size would
do. The module sums them anyway: a restricted deal set (`build(holes=)`,
which PR 4's oracle test and this module's own tests use) is not closed
under relabelling, and there the entries face different opponent ranges
and the sum is load-bearing. The orbit shortcut is an optimisation left for
the day the full game's cost matters, with the sum as its oracle.

**Card removal, applied once and in the same place.** The numerator's
weights and the denominator's are the same `compat` vector, computed by
`_compat` from the two seats' card sets. Below the row nothing further is
masked by hand: a replacement the deck could not deal — the board card, a
card the other seat holds — leads to a terminal where the two seats share a
card and pays zero through the same compat, and the chance node's public
1/|stub| is then exactly the probability of each live replacement, because
the stub's size is public (the walk relies on the same fact). The board-2
deal masks the opponent's states the same way the grader's levels do.

**The frame.** Every vector is indexed by a seat's physical state, 455
holes in deck order × 16 slots (slot 0 for nothing thrown, 1 + c for card
c), 7,280 entries, with the board as a batch axis: 15 rows after the first
card, 210 ORDERED pairs after the second. Canonical keys enter at one place,
a map from (board row, state) to a position in `private_keys(shape)`, used
to gather σ rows; the same map inverted lists each key's physical entries.
That is the grader's frame, re-derived here from `rules/` alone.

**Rules-only, on purpose.** This module imports `rules/` and the packed
table and nothing from `exploitability.py`, which grades what the boost
feeds; a tree, a key map or a showdown table shared between the two would
let one bug certify itself. The tests hold the two descriptions to each
other instead: the back-solved reach equals the grader's carried vector on
every board of every point to 1e-10, and the regret and arrival equal a
world-by-world walk through `MiniState` and the mean of thousands of real
walks.

**Cost, measured on this Mac (2026-11-06, a table with every action
positive, so nothing below a row prunes).** The description is built once
per process, 5–7 s — the key maps, the draw maps, the public tree with
parent links, the showdown ranks — and holds no showdown matrix: shares and
compatibility are computed per terminal from the holes' ranks and card sets,
folded over the opponent's 455 holes for a few hundred hero states, or, from
1,000 (700 without shares), read off ladders of opponent states sorted by
(card subset, rank), built on first use (~3 s, ~140 MB, in the parent
process only, since the boost never runs in a walk worker), which a public
spot's post-throw call of 2,860 states runs about 1.9× faster; one-card and
stood-pat spots stay dense, so a pcs run's boost reads 1.55× faster (37 s
against 57 s an iteration, 2026-12-20). The thresholds were measured on
this Mac and pick the numerical path as well as the speed, so a call's route
is a function of its hero count alone. `sigma` over the whole table takes
0.12 s. Exactly, a round-2 row costs about 2 ms, a draw row 160–230 ms and a
round-1 row 0.5–0.75 s, because the value below the last two expands over
the traverser's own replacements (36 states per throw) and the second board
card (14 boards). Under the walk's own sampling against the whole range
(`Sampling()`) a draw row
costs about 25–32 ms and a round-1 row about 100–130 ms: the board card and
the hero's replacements are what sampling cuts. A round-2 row costs more
sampled than exact, about 3–4 ms: against a whole range the opponent's
actions are split by σ in one array operation, and drawing them per state
only adds a draw and noise — action sampling earns its keep when
`opponent_range` is a few hands, where most lines carry no weight and are
skipped. `tests/minidrawmaha/test_boost_target.py` prints the three costs on
every run. The opponent's reach is memoised per call at every node with one
board card out that lies on the path to a decision (66: the 29 level-1
decision points and 37 chance nodes, 15 boards each) and at every round-2
opening decision (20: one per round-1 line and pair of draw counts, 210
boards each), 58 KB a (node, board) pair, so the memo is at most
66 × 15 + 20 × 210 = 5,190 vectors, 302 MB — a count the test file
re-derives from the tree; a call over 2,240 round-2 rows peaked at about
260 MB.
"""

from __future__ import annotations

import numbers
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations, permutations
from typing import Any

import numpy as np

from drawmaha_solver.minidrawmaha.rules.cards import DECK, Card
from drawmaha_solver.minidrawmaha.rules.enumeration import (
    PublicPoint,
    private_keys,
    public_decision_points,
)
from drawmaha_solver.minidrawmaha.rules.game import (
    DRAW_ACTIONS,
    Action,
    MiniState,
    NodeKind,
    canonical_picture,
    chip_state,
    draw_order,
    throw_count,
)
from drawmaha_solver.minidrawmaha.rules.hands import HOLE_CARDS, inner_score, outer_score
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

Hole = tuple[Card, ...]
SEATS = (0, 1)

# The widest ledger: the draw's four throws. Regret rows are padded to it.
# No betting ledger is wider: facing a bet it is fold, call and the one
# raise, and where nothing is owed it is a check and at most three bets.
TARGET_WIDTH = len(DRAW_ACTIONS)

# The tail of a boost stream's seed, ASCII "BOOST": 39 bits, which
# SeedSequence takes as two 32-bit words. For seed, t, seat and row below
# 2³² a row's stream is six words, so it cannot equal a walk's four-word
# stream or the reservoir's five-word "RESV" one, and its last two words
# tell it from either at any size.
_STREAM_TAG = int.from_bytes(b"BOOST", "big")
# The tail of a spot stream's seed, ASCII "PCS": a spot index and a row index
# overlap numerically, so the tag is what keeps `[seed, t, seat, spot, PCS]`
# apart from `[seed, t, seat, row, BOOST]`.
_SPOT_TAG = int.from_bytes(b"PCS", "big")

# ---------------------------------------------------------------------------
# What the play-out below a boosted row samples
# ---------------------------------------------------------------------------

_SOURCES = ("opponent_range", "board_cards", "opponent_draws", "hero_draws", "opponent_actions")

# The fans a chance count is read against: the second board card can be any
# of the 14 cards the first left, and a throw's replacement any of the 12
# cards not in the thrower's hole (dead ones pay zero below).
_BOARD_FAN = len(DECK) - 1
_REPLACEMENT_FAN = len(DECK) - HOLE_CARDS

@dataclass(frozen=True, slots=True)
class Sampling:
    """How many of each random thing below a boosted row one play-out takes; `None` takes all of them.

    - `playouts` — independent play-outs from the row, averaged.
    - `opponent_range` — `None` plays against the whole range; k draws k
      opponent hands per physical entry, with replacement, in proportion to
      their weight, each carrying 1/k of the entry's total.
    - `board_cards` — k of the 14 cards the second board card can be,
      without replacement, each scaled 14/k.
    - `opponent_draws`, `hero_draws` — k of the 12 replacements a throw can
      bring, per hand, without replacement, each scaled 12/k.
    - `opponent_actions` — `None` splits every opponent hand's weight over its
      actions by σ; k sends it down k actions drawn from σ, 1/k each.

    A chance count at or above its fan is that source enumerated. The
    defaults are the walk's own sampling below the row against the whole
    opponent range; `EXACT` enumerates everything and is the oracle. The
    traverser's own actions are never sampled — the walk enumerates them, and
    the regret is defined against them — only the cards its throws bring.
    """

    playouts: int = 1
    opponent_range: int | None = None
    board_cards: int | None = 1
    opponent_draws: int | None = 1
    hero_draws: int | None = 1
    opponent_actions: int | None = 1

    def __post_init__(self) -> None:
        for name in ("playouts", *_SOURCES):
            value = getattr(self, name)
            if value is None and name != "playouts":
                continue
            if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 1:
                allowed = "a positive int" if name == "playouts" else "a positive int, or None for all"
                raise ValueError(f"Sampling.{name} must be {allowed}, got {value!r}")
        if self.is_exact and self.playouts != 1:
            raise ValueError(
                f"Sampling draws nothing (every count None, or a chance count at or above its fan), so every play-out is the same; playouts must be 1, got {self.playouts}"
            )

    @property
    def is_exact(self) -> bool:
        """Whether nothing is drawn: every count `None`, or a chance count at or above its fan."""
        return (
            self.opponent_range is None
            and self.opponent_actions is None
            and all(
                k is None or k >= fan
                for k, fan in (
                    (self.board_cards, _BOARD_FAN),
                    (self.opponent_draws, _REPLACEMENT_FAN),
                    (self.hero_draws, _REPLACEMENT_FAN),
                )
            )
        )

EXACT = Sampling(
    playouts=1, opponent_range=None, board_cards=None, opponent_draws=None, hero_draws=None, opponent_actions=None
)

@dataclass(frozen=True, slots=True, eq=False)
class _Draws:
    """The play-out's one source of randomness: under `EXACT` every method hands back everything and the RNG is never touched."""

    sampling: Sampling
    rng: np.random.Generator | None

    def subset(self, k: int | None, n: int, shape: tuple[int, ...]) -> np.ndarray | None:
        """k of n positions for every index of `shape`, without replacement; `None` for all n."""
        if k is None or k >= n:
            return None
        return np.argsort(self.rng.random((*shape, n)), axis=-1)[..., :k]

    def actions(self, probs: np.ndarray) -> np.ndarray:
        """Per opponent state, the share of its weight each action carries: σ itself, or k draws from σ at 1/k each."""
        k = self.sampling.opponent_actions
        if k is None:
            return probs
        cdf = np.cumsum(probs, axis=-1)
        cdf[..., -1] = 1.0  # a row summing to 1 − ulp must still pick an action
        columns = np.arange(probs.shape[-1])
        counts = np.zeros_like(probs)
        for _ in range(k):
            pick = (self.rng.random(probs.shape[:-1])[..., None] < cdf).argmax(axis=-1)
            counts += pick[..., None] == columns
        return counts / k

    def opponents(self, u: np.ndarray, clash: np.ndarray) -> np.ndarray:
        """Per entry, the opponent's weighted vector, or k hands drawn from its live weight at 1/k of the total each."""
        k = self.sampling.opponent_range
        if k is None:
            return u
        live = np.where(clash, 0.0, u)
        totals = live.sum(axis=1)
        out = np.zeros_like(u)
        for e, total in enumerate(totals):
            if total > 0.0:
                picks = self.rng.choice(u.shape[1], size=k, p=live[e] / total)
                out[e] = np.bincount(picks, minlength=u.shape[1]) * (total / k)
        return out

_EXACT_DRAWS = _Draws(EXACT, None)

# ---------------------------------------------------------------------------
# The frame: physical states and board rows
# ---------------------------------------------------------------------------

HOLES: tuple[Hole, ...] = tuple(combinations(DECK, HOLE_CARDS))
SLOTS = 1 + len(DECK)
N_STATES = len(HOLES) * SLOTS

_HOLE_INDEX = {hole: index for index, hole in enumerate(HOLES)}
_BOARD_SETS = tuple(combinations(DECK, 2))
_SET_INDEX = {pair: index for index, pair in enumerate(_BOARD_SETS)}
_LEVEL_ROWS = (1, len(DECK), len(DECK) * (len(DECK) - 1))

def state_index(hole: Hole, thrown: Hole) -> int:
    """The row of `(hole, thrown)` in a seat's vector; `thrown` is empty or one card."""
    slot = 0 if not thrown else 1 + DECK.index(thrown[0])
    return _HOLE_INDEX[tuple(sorted(hole))] * SLOTS + slot

def board_row(board: tuple[Card, ...]) -> int:
    """A board's batch row: deck order for one card, `(first, second)` ordered for two.

    Ordered pairs, 210 rows rather than 105 sets, because round 1 was played
    against the first card alone and the two orders carry different reach
    into round 2; only the showdown, which cannot tell them apart, is per set.
    """
    if len(board) == 1:
        return DECK.index(board[0])
    first, second = DECK.index(board[0]), DECK.index(board[1])
    return first * (len(DECK) - 1) + (second if second < first else second - 1)

def _state_cards() -> tuple[np.ndarray, np.ndarray]:
    """Per state: which deck cards it accounts for (hole and thrown), and whether it is a real state."""
    holds = np.zeros((N_STATES, len(DECK)), dtype=bool)
    valid = np.zeros(N_STATES, dtype=bool)
    for h, hole in enumerate(HOLES):
        for slot in range(SLOTS):
            s = h * SLOTS + slot
            for card in hole:
                holds[s, DECK.index(card)] = True
            if slot == 0:
                valid[s] = True
            elif not holds[s, slot - 1]:
                holds[s, slot - 1] = True
                valid[s] = True
    return holds, valid

# ---------------------------------------------------------------------------
# The description: levels, key maps, draw maps, the public tree, the showdown ranks
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True, eq=False)
class _Level:
    """The boards at one board count: `ok[b, s]` is 1 when state s avoids board b; `parent[b]` is the board above b and `children_of[p]` the boards of this level under p."""

    ok: np.ndarray
    parent: np.ndarray
    children_of: np.ndarray

@dataclass(frozen=True, slots=True, eq=False)
class _KeyMap:
    """(board row, state) → position in one shape's `private_keys`, −1 outside its support; and the inverse."""

    index: np.ndarray  # int32 (n_boards, N_STATES)
    n_keys: int
    entry_start: np.ndarray  # int64 (n_keys + 1,): entries of key k are entry_*[start[k]:start[k+1]]
    entry_board: np.ndarray  # int32
    entry_state: np.ndarray  # int32

@dataclass(frozen=True, slots=True, eq=False)
class _DrawMap:
    """One throw as a map from pre-draw holes to post-draw states: `targets[b, k, j]` on board b, hole k, replacement j."""

    source: np.ndarray  # int32 (455,): the pre-draw state of each hole
    targets: np.ndarray  # int32 (15, 455, 12)

@dataclass(frozen=True, slots=True, eq=False)
class _Edge:
    """The actions of a decision that lead to one child, with the draw map of each throw (None for a bet or standing pat)."""

    child: _Node
    actions: tuple[int, ...]
    draws: tuple[_DrawMap | None, ...]

@dataclass(frozen=True, slots=True, eq=False)
class _Node:
    """One public node. `point` is a decision's index among the 141 table points; `deals_board` tells a board deal from a replacement."""

    index: int
    kind: NodeKind
    level: int
    discards: tuple[int, int]
    player: int | None
    actions: tuple[Any, ...]
    point: int | None
    edges: tuple[_Edge, ...]
    child: _Node | None
    prob: float
    deals_board: bool
    fold_winner: int | None
    stake: float
    pot: float
    committed: tuple[float, float]

@dataclass(frozen=True, slots=True, eq=False)
class _Description:
    """Everything that does not depend on the deal set, built once per process."""

    points: tuple[PublicPoint, ...]
    row_offset: np.ndarray
    column_offset: np.ndarray
    width: np.ndarray
    holds: np.ndarray  # bool (N_STATES, 15)
    valid: np.ndarray  # bool (N_STATES,)
    hole_of: np.ndarray  # int32 (N_STATES,)
    hole_holds: np.ndarray  # float64 (455, 15): which cards each hole holds
    levels: tuple[_Level, _Level, _Level]
    set_of_row: np.ndarray  # int32 (210,): level-2 row → board set, for the showdown alone
    keys: dict[tuple[int, int], _KeyMap]
    root: _Node
    parent: dict[int, tuple[_Node, _Edge | None]]
    decision_of_point: tuple[_Node, ...]
    inner: np.ndarray  # int32 (455,): dense rank of each hole's inner hand
    outer: np.ndarray  # int32 (105, 455): dense rank of each hole's outer hand with each board set, 0 where they clash

def _levels(holds: np.ndarray, valid: np.ndarray) -> tuple[_Level, _Level, _Level]:
    n = len(DECK)
    # `parent` and `children_of` both live on the CHILD level: `parent[b]` is
    # the board above b, `children_of[p]` every board of this level under p.
    zero = _Level(
        ok=valid[None, :].astype(np.float64),
        parent=np.zeros(1, np.int32),
        children_of=np.zeros((0, 0), np.int32),
    )
    one = _Level(
        ok=(valid[None, :] & ~holds.T).astype(np.float64),
        parent=np.zeros(n, np.int32),
        children_of=np.arange(n, dtype=np.int32)[None, :],
    )
    ok = np.zeros((n * (n - 1), N_STATES))
    parent = np.zeros(n * (n - 1), np.int32)
    for first in range(n):
        for second in range(n):
            if first != second:
                row = board_row((DECK[first], DECK[second]))
                ok[row] = valid & ~holds[:, first] & ~holds[:, second]
                parent[row] = first
    two = _Level(
        ok=ok,
        parent=parent,
        children_of=np.stack([np.flatnonzero(parent == first) for first in range(n)]).astype(np.int32),
    )
    return zero, one, two

def _key_map(level: int, discards: int) -> _KeyMap:
    """(board row, state) → position in `private_keys(level, discards)`, built per ORDERED board row, and its inverse."""
    keys = private_keys(board_cards=level, discards=discards)
    position = {key: k for k, key in enumerate(keys)}
    boards = [(card,) for card in DECK] if level == 1 else list(permutations(DECK, 2))
    index = np.full((_LEVEL_ROWS[level], N_STATES), -1, np.int32)
    for board in boards:
        b = board_row(board)
        for h, hole in enumerate(HOLES):
            if set(hole) & set(board):
                continue
            if discards == 0:
                index[b, h * SLOTS] = position[canonical_picture(hole, (), board)]
                continue
            for card in DECK:
                if card in hole or card in board:
                    continue
                index[b, h * SLOTS + 1 + DECK.index(card)] = position[
                    canonical_picture(hole, (card,), board)
                ]
    flat = index.ravel()
    order = np.argsort(flat, kind="stable")
    order = order[flat[order] >= 0]
    sorted_keys = flat[order]
    start = np.searchsorted(sorted_keys, np.arange(len(keys) + 1)).astype(np.int64)
    return _KeyMap(
        index=index,
        n_keys=len(keys),
        entry_start=start,
        entry_board=(order // N_STATES).astype(np.int32),
        entry_state=(order % N_STATES).astype(np.int32),
    )

def _draw_maps() -> tuple[_DrawMap, _DrawMap, _DrawMap]:
    """The three one-card throws as maps, one board card out, every replacement listed.

    Which physical card `THROW_LOW` names depends on the board through the
    canonical relabelling, so the thrown card is read off `draw_order`.
    """
    n = len(DECK)
    replacements = n - HOLE_CARDS
    targets = np.zeros((n, len(HOLES), HOLE_CARDS, replacements), np.int32)
    for b, board_card in enumerate(DECK):
        for h, hole in enumerate(HOLES):
            ordered = draw_order(hole=hole, discarded=(), board=(board_card,))
            for k, thrown in enumerate(ordered):
                kept = tuple(card for card in hole if card != thrown)
                spare = [card for card in DECK if card not in hole]
                for j, drawn in enumerate(spare):
                    targets[b, h, k, j] = state_index(kept + (drawn,), (thrown,))
    source = (np.arange(len(HOLES)) * SLOTS).astype(np.int32)
    return tuple(_DrawMap(source=source, targets=targets[:, :, k, :]) for k in range(HOLE_CARDS))

def _public_tree(
    draws: tuple[_DrawMap, ...], points: tuple[PublicPoint, ...]
) -> tuple[_Node, dict[int, tuple[_Node, _Edge | None]], tuple[_Node, ...]]:
    """The public tree with edges and parent links, walked from one representative deal.

    Replacement deals are told apart from board deals (the census merges
    them), and a decision is tied to its table point by public signature.
    """
    by_signature = {
        (point.board_cards, point.draws, point.betting): index for index, point in enumerate(points)
    }
    root_state = MiniState(holes=(DECK[0:HOLE_CARDS], DECK[HOLE_CARDS : 2 * HOLE_CARDS]), settings=POT_LIMIT_26)
    nodes: dict[tuple, _Node] = {}
    order: list[_Node | None] = []
    parent: dict[int, tuple[_Node, _Edge | None]] = {}
    decision_of_point: dict[int, _Node] = {}

    def visit(state: MiniState) -> _Node:
        signature = (
            state.kind,
            len(state.board),
            state.draws,
            state.betting,
            tuple(len(hole) for hole in state.holes),
        )
        if signature in nodes:
            return nodes[signature]
        index = len(order)
        order.append(None)
        fields: dict[str, Any] = dict(
            index=index,
            kind=state.kind,
            level=len(state.board),
            discards=tuple(len(pile) for pile in state.discards),
            player=None,
            actions=(),
            point=None,
            edges=(),
            child=None,
            prob=0.0,
            deals_board=False,
            fold_winner=None,
            stake=0.0,
            pot=0.0,
            committed=(0.0, 0.0),
        )
        if state.kind is NodeKind.TERMINAL:
            chips = chip_state(state.betting, POT_LIMIT_26)
            line = state.betting[-1]
            if line and line[-1] is Action.FOLD:
                loser = (len(line) - 1) % 2
                fields.update(fold_winner=1 - loser, stake=float(chips.committed[loser]))
            else:
                fields.update(
                    pot=float(chips.pot),
                    committed=(float(chips.committed[0]), float(chips.committed[1])),
                )
            node = _Node(**fields)
        elif state.kind is NodeKind.CHANCE:
            outcomes = state.chance_outcomes()
            child = visit(state.apply_chance(outcomes[0][0]))
            fields.update(
                child=child,
                prob=outcomes[0][1],
                # A short hole means the deck owes a replacement; otherwise a board card.
                deals_board=all(len(hole) == HOLE_CARDS for hole in state.holes),
            )
            node = _Node(**fields)
            parent[child.index] = (node, None)
        else:
            actions = state.legal_actions()
            grouped: dict[int, tuple[list[int], list[_DrawMap | None]]] = {}
            children: dict[int, _Node] = {}
            for k, action in enumerate(actions):
                child = visit(state.apply(action))
                children[child.index] = child
                columns, maps = grouped.setdefault(child.index, ([], []))
                columns.append(k)
                maps.append(
                    draws[DRAW_ACTIONS.index(action) - 1]
                    if state.is_draw_decision() and throw_count(action) > 0
                    else None
                )
            edges = tuple(
                _Edge(child=children[child_index], actions=tuple(columns), draws=tuple(maps))
                for child_index, (columns, maps) in grouped.items()
            )
            fields.update(
                player=state.current_player,
                actions=actions,
                point=by_signature[(len(state.board), state.draws, state.betting)],
                edges=edges,
            )
            node = _Node(**fields)
            for edge in edges:
                parent[edge.child.index] = (node, edge)
            decision_of_point[node.point] = node
        nodes[signature] = node
        order[index] = node
        return node

    root = visit(root_state)
    if len(decision_of_point) != len(points):
        raise AssertionError("the public tree and the enumerator disagree on the decision points")
    return root, parent, tuple(decision_of_point[p] for p in range(len(points)))

def _dense_rank(scores: Sequence[Any]) -> np.ndarray:
    """Scores as integers with the same order, so a sign of a difference is a comparison."""
    ladder = {score: rank for rank, score in enumerate(sorted(set(scores)))}
    return np.array([ladder[score] for score in scores], dtype=np.int32)

def _showdown_ranks() -> tuple[np.ndarray, np.ndarray]:
    """Per hole, the dense rank of its inner hand, and of its outer hand with each board set (0 where the hole clashes)."""
    inner = _dense_rank([inner_score(hole) for hole in HOLES])
    outer = np.zeros((len(_BOARD_SETS), len(HOLES)), np.int32)
    for s, board in enumerate(_BOARD_SETS):
        live = [h for h, hole in enumerate(HOLES) if not set(hole) & set(board)]
        outer[s, live] = _dense_rank([outer_score(HOLES[h], board) for h in live])
    return inner, outer

@cache
def _description() -> _Description:
    points = public_decision_points(POT_LIMIT_26)
    sizes = [len(private_keys(board_cards=p.board_cards, discards=p.discards)) for p in points]
    widths = [p.width for p in points]
    holds, valid = _state_cards()
    hole_of = (np.arange(N_STATES) // SLOTS).astype(np.int32)
    set_of_row = np.zeros(_LEVEL_ROWS[2], np.int32)
    for first in DECK:
        for second in DECK:
            if first != second:
                set_of_row[board_row((first, second))] = _SET_INDEX[tuple(sorted((first, second)))]
    root, parent, decision_of_point = _public_tree(_draw_maps(), points)
    inner, outer = _showdown_ranks()
    return _Description(
        points=points,
        row_offset=np.concatenate([[0], np.cumsum(sizes)]).astype(np.int64),
        column_offset=np.concatenate(
            [[0], np.cumsum([s * w for s, w in zip(sizes, widths, strict=True)])]
        ).astype(np.int64),
        width=np.asarray(widths, dtype=np.int64),
        holds=holds,
        valid=valid,
        hole_of=hole_of,
        hole_holds=holds[::SLOTS].astype(np.float64),
        levels=_levels(holds, valid),
        set_of_row=set_of_row,
        keys={shape: _key_map(*shape) for shape in ((1, 0), (2, 0), (2, 1))},
        root=root,
        parent=parent,
        decision_of_point=decision_of_point,
        inner=inner,
        outer=outer,
    )

# ---------------------------------------------------------------------------
# The sorted showdown's ladders: opponent states lined up by (card subset, rank)
# ---------------------------------------------------------------------------

# Hero counts from which one showdown call is scored by the sorted form;
# below them the dense form wins. The sorted form pays a fixed gather and
# prefix sum over ~102,000 entries a board whatever the hero count; the dense
# one compares 455 opponent holes per hero state with BLAS-fast arrays, so
# in a 15-card game the crossover sits late. Measured on this Mac
# (2026-12-20, 1–24 boards): equal at about 1,000 states with shares and
# about 700 for compatibility alone; at 2,860 states the sorted form is
# 1.5–1.7× faster with shares and 3.1–3.5× without.
SORTED_FROM = 1_000
SORTED_FROM_COMPAT = 700

# The sorted form's floor, as a fraction of a board's total opponent weight.
# Inclusion–exclusion subtracts group sums as large as that total, so a hero
# state with no compatible opponent comes back as a residue near 1e-14 of it,
# not 0; a row with no arrival would then look reached and its regret, a sum
# divided by that residue, would read in the hundreds. Below the floor a
# value is set to 0. A row that truly arrives that rarely is boosted at a
# weight of K × arrival ≈ 1e-8 of a common row's, so the snap moves no
# learning signal; above it the two forms agree to about 1e-11 absolute.
_SORTED_FLOOR = 1e-12

_RANK_SPAN = 1024  # > every dense rank (at most 455 holes), so (subset, rank) packs into one sortable int

@dataclass(frozen=True, slots=True, eq=False)
class _Ladder:
    """Every opponent state once per subset S of its cards, sorted by (S, rank), and where each hero state's lookups land.

    In → out: built from one ranking of the 455 holes; holds `state (E,)`,
    the opponent state behind each of the E ≈ 102,000 sorted entries, and for
    every state j of either seat and each of the 16 subsets S of j's cards:
    `ltle[j, k]`, the first entry of group S with rank ≥ j's (lt) and with
    rank > j's (le).
    Group S is every opponent state whose cards contain S; its span
    `_Groups.lohi` is the same in every ladder, because the sort
    is by S first. A prefix sum of the opponent's weight along `state` then
    gives, for each hero state, the weight of every opponent containing S,
    below or above hero's rank, in two lookups.
    """

    state: np.ndarray  # int32 (E,)
    ltle: np.ndarray  # int32 (N_STATES, 16, 2): lt then le

@dataclass(frozen=True, slots=True, eq=False)
class _Groups:
    """The rank-free half of the ladders: each state's 16 card subsets, their inclusion–exclusion signs and their group spans.

    In → out: `mask (N_STATES, 16)` the bitmask of each subset of a state's
    3 or 4 cards (padding slots for 3-card states carry `sign` 0), `sign`
    (−1)^|S|, and `lohi` the span [lo, hi) of group S among the sorted entries.
    Purpose: [D ∩ C = ∅] = Σ_{S ⊆ C} (−1)^|S| [S ⊆ D], so a sum over
    opponents whose cards D miss hero's cards C is a signed sum of group sums.
    """

    entry_mask: np.ndarray  # int64 (E,): the subset each unsorted entry files under
    entry_state: np.ndarray  # int32 (E,)
    mask: np.ndarray  # int64 (N_STATES, 16)
    sign: np.ndarray  # float64 (N_STATES, 16)
    lohi: np.ndarray  # int32 (N_STATES, 16, 2): the span [lo, hi) of each subset's group

def _subsets(holds: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each state's 16 position-subsets of its (up to four) cards: bitmasks `(N_STATES, 16)` and signs, 0 where a subset needs a fourth card the state lacks.

    In → out: `holds` bool `(N_STATES, 15)` → (mask int64, sign float64).
    Purpose: the subsets index both the groups an opponent state files under
    and the groups a hero state's inclusion–exclusion reads.
    """
    n = holds.shape[0]
    cards = np.full((n, 4), -1, np.int64)
    count = holds.sum(axis=1)
    for j in range(n):
        held = np.flatnonzero(holds[j])
        cards[j, : held.size] = held
    mask = np.zeros((n, 16), np.int64)
    sign = np.zeros((n, 16))
    for k in range(16):
        positions = [i for i in range(4) if k >> i & 1]
        exists = np.all([count > i for i in positions], axis=0) if positions else np.ones(n, bool)
        bits = np.zeros(n, np.int64)
        for i in positions:
            bits |= np.where(cards[:, i] >= 0, np.int64(1) << np.maximum(cards[:, i], 0), 0)
        mask[:, k] = np.where(exists, bits, 0)
        sign[:, k] = np.where(exists, (-1.0) ** len(positions), 0.0)
    return mask, sign

@cache
def _groups() -> _Groups:
    """Built once per process (~1 s): every state's subsets, the entries they file, and the group spans."""
    holds, _ = _state_cards()
    mask, sign = _subsets(holds)
    keep = sign != 0.0
    entry_state = np.broadcast_to(np.arange(N_STATES, dtype=np.int32)[:, None], mask.shape)[keep]
    entry_mask = mask[keep]
    ordered = np.sort(entry_mask * _RANK_SPAN)
    lo = np.searchsorted(ordered, mask * _RANK_SPAN, side="left")
    hi = np.searchsorted(ordered, (mask + 1) * _RANK_SPAN, side="left")
    return _Groups(
        entry_mask=entry_mask, entry_state=entry_state.astype(np.int32), mask=mask, sign=sign,
        lohi=np.stack([lo, hi], axis=-1).astype(np.int32),
    )

def _ladder(rank_of_hole: np.ndarray) -> _Ladder:
    """One ladder: the entries sorted by (subset, rank of the opponent's hole) and every state's two rank lookups per subset.

    In → out: `rank_of_hole (455,)` dense ranks (higher wins) → `_Ladder`.
    Purpose: the showdown reads "opponent weight containing S ranked below
    hero" as one difference of a prefix sum along this order.
    """
    g = _groups()
    hole_of = np.arange(N_STATES) // SLOTS
    key = g.entry_mask * _RANK_SPAN + rank_of_hole[hole_of[g.entry_state]]
    order = np.argsort(key, kind="stable")
    ordered = key[order]
    mine = g.mask * _RANK_SPAN + rank_of_hole[hole_of][:, None]
    lt = np.searchsorted(ordered, mine, side="left")
    le = np.searchsorted(ordered, mine, side="right")
    return _Ladder(state=g.entry_state[order], ltle=np.stack([lt, le], axis=-1).astype(np.int32))

@cache
def _inner_ladder() -> _Ladder:
    """The ladder by inner-hand rank, the same on every board."""
    return _ladder(_description().inner.astype(np.int64))

@cache
def _outer_ladders() -> tuple[np.ndarray, np.ndarray]:
    """One ladder per board set by outer-hand rank, stacked: `state (105, E)` and `ltle (105, N_STATES, 16, 2)`, ~140 MB, built once (~3 s)."""
    ladders = [_ladder(_description().outer[s].astype(np.int64)) for s in range(len(_BOARD_SETS))]
    return np.stack([x.state for x in ladders]), np.stack([x.ltle for x in ladders])

# ---------------------------------------------------------------------------
# The deal set
# ---------------------------------------------------------------------------

def _weights(holes: tuple[Iterable[Hole], Iterable[Hole]] | None) -> tuple[np.ndarray, np.ndarray]:
    """Per-seat deal probability at pre-draw states, zero elsewhere: uniform over the allowed disjoint pairs.

    P(r, h) = weight[0][r] · weight[1][h] · [r ∩ h = ∅]; 1/100,100 in the
    full game, carried by seat 0 with seat 1 at 1 — the walk's `random_deal`
    distribution, and the grader's convention.
    """
    allowed = (
        (set(HOLES), set(HOLES))
        if holes is None
        else (set(map(tuple, map(sorted, holes[0]))), set(map(tuple, map(sorted, holes[1]))))
    )
    for seat, chosen in enumerate(allowed):
        unknown = chosen - set(HOLES)
        if unknown:
            raise ValueError(f"seat {seat} cannot be dealt {sorted(unknown)}")
    pairs = sum(1 for r in allowed[0] for h in allowed[1] if not set(r) & set(h))
    if pairs == 0:
        raise ValueError("no deal gives both seats a hole from their allowed sets")
    out = []
    for seat, chosen in enumerate(allowed):
        weight = np.zeros(N_STATES)
        weight[::SLOTS] = [1.0 if hole in chosen else 0.0 for hole in HOLES]
        if seat == 0:
            weight /= pairs
        out.append(weight)
    return out[0], out[1]

def _own_deal(weight: np.ndarray) -> dict[tuple[int, int], np.ndarray]:
    """The traverser's own deal factor per state, per shape: the pre-draw weight, or the sum over the three pre-draw holes of a post-draw state."""
    post = np.zeros(N_STATES)
    for h, hole in enumerate(HOLES):
        for slot in range(1, SLOTS):
            thrown = DECK[slot - 1]
            if thrown in hole:
                continue
            post[h * SLOTS + slot] = sum(
                weight[state_index(tuple(c for c in hole if c != drawn) + (thrown,), ())]
                for drawn in hole
            )
    return {(1, 0): weight, (2, 0): weight, (2, 1): post}

# ---------------------------------------------------------------------------
# Public spots: a point and the suit pattern of its board
# ---------------------------------------------------------------------------
#
# The spot target (`BoostTargets.spot_targets`) is Johanson's public chance
# sampling in this frame: one play-out per PUBLIC spot that yields a row for
# every hero hand there. A spot is a public point and the suit pattern of
# its board — the ranks, and for two cards whether they are suited — because
# that is what a suit relabelling preserves: the three or six physical
# boards of one pattern are the images of any one of them under the six
# relabellings, and every physical entry of every key with that pattern
# lies on them (a key's entries are its orbit). So the 5,185 spots partition
# the table's rows, and a call that carries every live hero state on a
# spot's boards covers every entry of every row of the spot exactly once.

def board_pattern(board: tuple[Card, ...]) -> tuple[int, ...]:
    """The suit pattern of a board: `(rank,)` for one card, `(rank, rank, suited)` for two in the order they came, suited 1 or 0."""
    if len(board) == 1:
        return (board[0].rank,)
    first, second = board
    return (first.rank, second.rank, int(first.suit == second.suit))

@dataclass(frozen=True, slots=True, eq=False)
class Spot:
    """One public spot: its index among `spots()`, its point, its board pattern, its physical board rows and its table rows.

    `boards` are the rows of `board_row` on the point's level — three for
    one card out, three or six for two — and `rows` the sorted table rows
    of every key of the point whose board has the pattern, 151 to 2,860 of
    them. Both are read-only.
    """

    index: int
    point: int
    pattern: tuple[int, ...]
    boards: np.ndarray  # int32
    rows: np.ndarray  # int64, sorted

def _boards_of_pattern(pattern: tuple[int, ...]) -> np.ndarray:
    """Every physical board row with `pattern`, in `board_row` order."""
    if len(pattern) == 1:
        boards = [(card,) for card in DECK if card.rank == pattern[0]]
    else:
        first, second, suited = pattern
        boards = [
            (a, b) for a in DECK for b in DECK
            if a != b and a.rank == first and b.rank == second and int(a.suit == b.suit) == suited
        ]
    return np.array(sorted(board_row(board) for board in boards), dtype=np.int32)

@cache
def spots() -> tuple[Spot, ...]:
    """Every public spot of the whole game, point by point in the table's order, patterns sorted within a point: 5,185."""
    d = _description()
    out: list[Spot] = []
    for p, point in enumerate(d.points):
        keys = private_keys(board_cards=point.board_cards, discards=point.discards)
        by_pattern: dict[tuple[int, ...], list[int]] = {}
        for position, (_, _, board) in enumerate(keys):
            by_pattern.setdefault(board_pattern(board), []).append(position)
        for pattern in sorted(by_pattern):
            rows = np.asarray(by_pattern[pattern], dtype=np.int64) + int(d.row_offset[p])
            boards = _boards_of_pattern(pattern)
            rows.setflags(write=False)
            boards.setflags(write=False)
            out.append(Spot(index=len(out), point=p, pattern=pattern, boards=boards, rows=rows))
    return tuple(out)

@cache
def spot_of_row() -> np.ndarray:
    """The spot index of every table row, int32, read-only."""
    d = _description()
    out = np.full(int(d.row_offset[-1]), -1, dtype=np.int32)
    for spot in spots():
        out[spot.rows] = spot.index
    if (out < 0).any():
        raise AssertionError("the spots do not cover the table")
    out.setflags(write=False)
    return out

# ---------------------------------------------------------------------------
# The targets
# ---------------------------------------------------------------------------

_Sigma = Sequence[np.ndarray]

# An arrival is a probability, at most 1; float64 rounding in the
# compatibility sum's subtraction leaves residues near 1e-23, far below this.
ARRIVAL_ROUNDING = 1e-12

@dataclass(frozen=True, eq=False)
class BoostTargets:
    """Sampled (or exact) regret and exact arrival for any table row, under a strategy read from the materialised table.

        boost = BoostTargets.build()                 # once per process
        sigma = boost.sigma(table)                   # the walk's σ, per point
        regret, arrival = boost.targets(sigma, seat=0, rows=rows, sampling=Sampling(), seed=seed, t=t)
        regret, arrival = boost.targets(sigma, seat=0, rows=rows, sampling=EXACT)   # the oracle

    `regret` is `(n, 4)` float64, zero past each row's width; `arrival` is
    `(n,)`, the expected number of visits one walk with traverser `seat`
    pays the row (a probability, but for the rare walk that reaches a row
    twice through two throws).
    `arrivals` is the second number alone, at a fraction of the cost.
    `build(holes=)` restricts what each seat may be dealt, uniformly over
    the pairs that remain, as `exploitability.minidrawmaha_game(holes=)` does
    and as a test's `deal` must then sample; the default is every deal.
    """

    description: _Description
    weight: tuple[np.ndarray, np.ndarray]
    own_deal: tuple[dict[tuple[int, int], np.ndarray], dict[tuple[int, int], np.ndarray]]

    @classmethod
    def build(cls, holes: tuple[Iterable[Hole], Iterable[Hole]] | None = None) -> BoostTargets:
        """The description (shared, built once) with this deal set's weights. The default is cached."""
        if holes is None:
            return _full_game()
        weights = _weights(holes)
        return cls(_description(), weights, (_own_deal(weights[0]), _own_deal(weights[1])))

    @property
    def points(self) -> tuple[PublicPoint, ...]:
        return self.description.points

    def entries_of(self, shape: tuple[int, int], position: int) -> tuple[np.ndarray, np.ndarray]:
        """The physical (board row, state) entries of key `position` in `shape`'s `private_keys`."""
        keys = self.description.keys[shape]
        span = slice(keys.entry_start[position], keys.entry_start[position + 1])
        return keys.entry_board[span], keys.entry_state[span]

    # -- σ ------------------------------------------------------------------

    def sigma(self, table: PackedTable) -> tuple[np.ndarray, ...]:
        """Regret matching over the whole-game table, one `(n_keys, width)` array per point, float64.

        The positive part of each row over its total, uniform where nothing
        is positive: `RegretMatcher.strategy`, vectorised with one `reduceat`,
        which adds a row left to right where the ledger's `sum` may pair, so
        a row can differ from the walk's by one ulp. Refuses a table that is
        not the whole game in the whole game's order.
        """
        d = self.description
        widths = table.widths()
        if (
            len(table) != d.row_offset[-1]
            or table.cumulative_regret.size != d.column_offset[-1]
            or not np.array_equal(widths, np.repeat(d.width, np.diff(d.row_offset)))
        ):
            raise ValueError(
                "the exact target reads the whole game's layout and was handed a table of "
                f"{len(table):,} rows that is not the whole game in the whole game's order"
            )
        positive = np.maximum(table.cumulative_regret, 0.0)
        starts = np.cumsum(widths) - widths
        totals = np.add.reduceat(positive, starts)
        per_column = np.repeat(totals, widths)
        uniform = np.repeat(1.0 / widths, widths)
        with np.errstate(invalid="ignore", divide="ignore"):
            flat = np.where(per_column > 0.0, positive / per_column, uniform)
        return tuple(
            flat[d.column_offset[p] : d.column_offset[p + 1]].reshape(-1, int(d.width[p]))
            for p in range(len(d.points))
        )

    # -- the targets --------------------------------------------------------

    def targets(
        self,
        sigma: _Sigma,
        *,
        seat: int,
        rows: np.ndarray,
        sampling: Sampling,
        seed: int | None = None,
        t: int | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Regret `(n, 4)` and arrival `(n,)` — expected visits per walk — for table `rows`, all of them `seat`'s, under `sigma`.

        The regret is exact under `EXACT` and an unbiased estimate of it
        otherwise; the arrival is exact under any `sampling`. A sampled call
        names `seed` and `t`, and row r draws from
        `default_rng([seed, t, seat, r, _STREAM_TAG])` alone, so its target
        does not depend on which rows share the call or in what order — and
        a row asked for twice gets the same sample twice: more samples of one
        row are `playouts`, not repeats. A row the
        walk cannot reach (zero arrival) gets zero regret, not NaN; a row of
        the other seat raises, as does one outside the table.
        """
        if not isinstance(sampling, Sampling):
            raise TypeError(f"sampling must be a Sampling (EXACT for the exact sum), got {sampling!r}")
        if not sampling.is_exact:
            for name, value in (("seed", seed), ("t", t)):
                if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 0:
                    raise ValueError(f"a sampled target needs a non-negative int {name}, got {value!r}")
            seed, t = int(seed), int(t)
        rows = self._rows(seat, rows)
        d = self.description
        regret = np.zeros((rows.size, TARGET_WIDTH))
        arrival = np.zeros(rows.size)
        memo: dict[tuple[int, int, int], np.ndarray] = {}
        for i, (node, position, boards, states, u, total) in enumerate(
            self._entries(sigma, seat, rows, memo)
        ):
            arrival[i] = total
            if total <= 0.0:
                continue
            draws = (
                _EXACT_DRAWS
                if sampling.is_exact
                else _Draws(sampling, np.random.default_rng([seed, t, seat, int(rows[i]), _STREAM_TAG]))
            )
            # Opponent states sharing a card with the entry's hero state; only
            # a range draw needs them, since the play-out's compat masks them.
            clash = (
                None
                if sampling.opponent_range is None
                else (d.holds.astype(np.uint8) @ d.holds[states].T.astype(np.uint8)).T > 0
            )
            mix = sigma[node.point][position]
            summed = np.zeros(len(mix))
            for _ in range(sampling.playouts):
                facing = u if clash is None else draws.opponents(u, clash)
                values = self._action_values(sigma, seat, node, facing, states[:, None], boards, draws)[:, 0, :]
                summed += (values - (values @ mix)[:, None]).sum(axis=0)
            regret[i, : len(mix)] = summed / (sampling.playouts * total)
        return regret, arrival

    def arrivals(self, sigma: _Sigma, *, seat: int, rows: np.ndarray) -> np.ndarray:
        """The arrival alone for table `rows`: the reach and the compatibility sum, no value below.

        Clamped at zero within `ARRIVAL_ROUNDING`: the compatibility sum's
        `total − excluded` leaves about −1e-23 where the true arrival is 0
        (104 of 3.1M rows on the race's random arm at t = 50), which the
        target set rightly refuses as a draw weight. A negative beyond that
        is not rounding and raises.
        """
        rows = self._rows(seat, rows)
        memo: dict[tuple[int, int, int], np.ndarray] = {}
        arrival = np.fromiter(
            (total for *_, total in self._entries(sigma, seat, rows, memo)), dtype=np.float64, count=rows.size
        )
        if arrival.size and arrival.min() < -ARRIVAL_ROUNDING:
            worst = int(np.argmin(arrival))
            raise ValueError(f"row {int(rows[worst])} has a negative arrival {arrival[worst]!r}, beyond rounding")
        return np.maximum(arrival, 0.0)

    def spot_targets(
        self,
        sigma: _Sigma,
        *,
        seat: int,
        spot: int,
        sampling: Sampling,
        seed: int | None = None,
        t: int | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Every row of public spot `spot` at once: its rows `(n,)`, their regret `(n, 4)` and arrival `(n,)`, from ONE play-out shared across the spot.

        The same numbers `targets` gives those rows, row for row under
        `EXACT` and in expectation otherwise, at a fraction of the cost: the
        opponent's reach, its σ gathers and its pushes are computed once per
        physical board and carried for every live hero state on it, and the
        key map folds each (board, state) back onto its row, so every
        physical entry of every row is summed as `_entries` sums it. What is
        shared is the sampling too — the second board card, both seats'
        replacements and the opponent's actions are drawn once for the spot
        (hero's replacements once per hero state) — so the rows' samples are
        correlated, each still unbiased (to within `_SORTED_FLOOR` where the
        sorted showdown runs), and a spot's sample depends on
        `[seed, t, seat, spot, "PCS"]` alone, never on the rows' own streams.
        A range count (`opponent_range`) is refused: a draw of opponent hands
        per hero entry is what sharing removes. `EXACT` is allowed here as
        the tests' oracle, as in `targets`; the boost stage (`boost.Boost.phase`)
        refuses it before calling. Rows the walk cannot reach get zero
        regret; a spot of the other seat raises.
        """
        if not isinstance(sampling, Sampling):
            raise TypeError(f"sampling must be a Sampling (EXACT for the exact sum), got {sampling!r}")
        if sampling.opponent_range is not None:
            raise ValueError(
                "a spot target shares one opponent vector across every hero hand at the spot, so its "
                f"opponent_range must be None (the whole range); got {sampling.opponent_range}"
            )
        if not sampling.is_exact:
            for name, value in (("seed", seed), ("t", t)):
                if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 0:
                    raise ValueError(f"a sampled target needs a non-negative int {name}, got {value!r}")
            seed, t = int(seed), int(t)
        frame = self._spot_frame(sigma, seat, spot)
        chosen, node, h, boards, position, local, u, own, arrival = frame
        n = chosen.rows.size
        draws = (
            _EXACT_DRAWS
            if sampling.is_exact
            else _Draws(sampling, np.random.default_rng([seed, t, seat, chosen.index, _SPOT_TAG]))
        )
        mix = sigma[node.point][position]  # (nb, nh, width)
        width = mix.shape[-1]
        summed = np.zeros((n, width))
        for _ in range(sampling.playouts):
            values = self._action_values(sigma, seat, node, u, h, boards, draws)  # (nb, nh, width)
            entry = (values - (values * mix).sum(axis=-1, keepdims=True)) * own[..., None]
            for column in range(width):
                summed[:, column] += np.bincount(local.ravel(), weights=entry[..., column].ravel(), minlength=n)
        regret = np.zeros((n, TARGET_WIDTH))
        reached = arrival > 0.0
        regret[reached, :width] = summed[reached] / (sampling.playouts * arrival[reached, None])
        return chosen.rows.copy(), regret, arrival

    def spot_arrivals(self, sigma: _Sigma, *, seat: int, spot: int) -> tuple[np.ndarray, np.ndarray]:
        """The rows of public spot `spot` and their arrivals, `arrivals` for a whole spot at the cost of one reach and one compatibility sum per board."""
        chosen, *_, arrival = self._spot_frame(sigma, seat, spot)
        if arrival.size and arrival.min() < -ARRIVAL_ROUNDING:
            worst = int(np.argmin(arrival))
            raise ValueError(f"row {int(chosen.rows[worst])} has a negative arrival {arrival[worst]!r}, beyond rounding")
        return chosen.rows.copy(), np.maximum(arrival, 0.0)

    def _spot_frame(self, sigma: _Sigma, seat: int, spot: int):
        """A spot's node, its live hero states per board `(nb, nh)`, their key positions and places among the spot's rows, the opponent's vectors `(nb, S)`, hero's own deal factor `(nb, nh)` and the arrival per row."""
        if seat not in SEATS:
            raise ValueError(f"seat must be one of {SEATS}, got {seat!r}")
        every = spots()
        if isinstance(spot, bool) or not isinstance(spot, numbers.Integral) or not 0 <= spot < len(every):
            raise IndexError(f"spot must be an index among the {len(every):,} spots, got {spot!r}")
        chosen = every[int(spot)]
        d = self.description
        node = d.decision_of_point[chosen.point]
        if node.player != seat:
            raise ValueError(f"spot {chosen.index} is at a decision of seat {node.player}, not seat {seat}")
        shape = (node.level, node.discards[seat])
        index = d.keys[shape].index[chosen.boards]  # (nb, N_STATES)
        # The live hero states per board: the same count on every board of
        # the pattern, since the boards are relabellings of one another.
        live = [np.flatnonzero(index[i] >= 0) for i in range(len(chosen.boards))]
        if len({states.size for states in live}) != 1:
            raise AssertionError("the boards of one pattern carry different numbers of hero states")
        h = np.stack(live)  # (nb, nh)
        boards = chosen.boards.astype(np.int64)
        position = np.take_along_axis(index, h, axis=1)  # (nb, nh) key positions
        offset = int(d.row_offset[chosen.point])
        local = np.searchsorted(chosen.rows, position + offset)
        if not np.array_equal(chosen.rows[local], position + offset):
            raise AssertionError("a hero state on a spot's board belongs to a key outside the spot")
        memo: dict[tuple[int, int, int], np.ndarray] = {}
        u = np.stack([self._reach(sigma, 1 - seat, node, int(b), memo) for b in boards])  # (nb, S), no own deal
        # Hero's own deal factor is applied after the play-out, since everything below is linear in u.
        own = self.own_deal[seat][shape][h]  # (nb, nh)
        compat, _ = self._showdown(node.level, boards, h, u, shares=False)
        arrival = np.bincount(local.ravel(), weights=(compat * own).ravel(), minlength=chosen.rows.size)
        return chosen, node, h, boards, position, local, u, own, arrival

    def reach(self, sigma: _Sigma, *, carried: int, point: int, board: int) -> np.ndarray:
        """Seat `carried`'s reach at `point` on one board, over its physical states: deal weight × chance × its own σ along the path.

        What the grader carries down for the responder's opponent; here the
        row's opponent is `carried = 1 − seat`. Hero's actions never enter.
        """
        if carried not in SEATS:
            raise ValueError(f"carried must be one of {SEATS}, got {carried!r}")
        # A copy: at the root the vector is the deal weight itself.
        return self._reach(sigma, carried, self.description.decision_of_point[point], board, {}).copy()

    def _rows(self, seat: int, rows: np.ndarray) -> np.ndarray:
        if seat not in SEATS:
            raise ValueError(f"seat must be one of {SEATS}, got {seat!r}")
        d = self.description
        rows = np.asarray(rows, dtype=np.int64)
        if rows.ndim != 1:
            raise ValueError(f"rows must be a 1-D array of table rows, got shape {rows.shape}")
        if rows.size and (rows.min() < 0 or rows.max() >= d.row_offset[-1]):
            raise IndexError(f"a row is outside the table's {d.row_offset[-1]:,} rows")
        return rows

    def _entries(self, sigma: _Sigma, seat: int, rows: np.ndarray, memo: dict):
        """Per row: its node and position, its physical entries, the weighted opponent vector at each, and the arrival."""
        d = self.description
        own = self.own_deal[seat]
        for row in rows.tolist():
            p = int(np.searchsorted(d.row_offset, row, side="right") - 1)
            position = row - int(d.row_offset[p])
            node = d.decision_of_point[p]
            if node.player != seat:
                raise ValueError(f"row {row} belongs to seat {node.player}, not seat {seat}")
            shape = (node.level, node.discards[seat])
            boards, states = self.entries_of(shape, position)
            reach = np.stack([self._reach(sigma, 1 - seat, node, int(b), memo) for b in boards])
            u = own[shape][states][:, None] * reach
            compat, _ = self._showdown(node.level, boards, states[:, None], u, shares=False)
            yield node, position, boards, states, u, float(compat.sum())

    # -- the back-solve ----------------------------------------------------

    def _reach(self, sigma: _Sigma, carried: int, node: _Node, b: int, memo: dict) -> np.ndarray:
        d = self.description
        key = (carried, node.index, b)
        if key in memo:
            return memo[key]
        if node is d.root:
            return self.weight[carried]
        above, edge = d.parent[node.index]
        if above.kind is NodeKind.CHANCE:
            level = d.levels[node.level]
            if above.deals_board:
                base = self._reach(sigma, carried, above, int(level.parent[b]), memo)
            else:
                base = self._reach(sigma, carried, above, b, memo)
            out = above.prob * base * level.ok[b]
        elif above.player != carried:
            out = self._reach(sigma, carried, above, b, memo)
        else:
            base = self._reach(sigma, carried, above, b, memo)
            index = d.keys[(above.level, above.discards[carried])].index[b]
            valid = index >= 0
            safe = np.where(valid, index, 0)
            table = sigma[above.point]
            out = np.zeros(N_STATES)
            for column, draw in zip(edge.actions, edge.draws, strict=True):
                played = base * np.where(valid, table[safe, column], 0.0)
                if draw is None:
                    out += played
                else:
                    out += _push(played[None, :], draw, np.array([b]))[0]
        # Memoised through the board-2 deal: the 66 level-1 nodes on the
        # paths (decisions and chance nodes) have 15 boards each and the 20
        # round-2 opening decisions 210 each; the rest of round 2 is at most
        # two opponent steps away and is recomputed, so a call's memo is at
        # most 5,190 vectors whatever rows it is handed.
        if node.level <= 1 or (above.kind is NodeKind.CHANCE and above.deals_board):
            memo[key] = out
        return out

    # -- the value below ----------------------------------------------------
    #
    # The recursion carries, per board b_i: the opponent's weighted vector
    # u_i (over its 7,280 states) and a SET of hero states h_i (the same
    # count on every board). Hero's own moves never touch u; a throw widens
    # the set twelvefold per throw, the board-2 deal widens the boards
    # fourteenfold, and values come back as one number per (board, hero
    # state). Keeping u per board rather than per hero state is what makes a
    # round-1 row affordable: the opponent's σ gathers and pushes below are
    # done once per board, not once per hero continuation.

    def _action_values(
        self, sigma: _Sigma, hero: int, node: _Node, u: np.ndarray, h: np.ndarray, b: np.ndarray, draws: _Draws
    ) -> np.ndarray:
        """Hero's weighted value below each action of `node`: `(nb, nh, width)` for boards b, hero states h (nb, nh), opponent vectors u (nb, S)."""
        d = self.description
        nb, nh = h.shape
        values = np.zeros((nb, nh, len(node.actions)))
        for edge in node.edges:
            if all(draw is None for draw in edge.draws):
                below = self._value(sigma, hero, edge.child, u, h, b, draws)
                for column in edge.actions:
                    values[..., column] = below
                continue
            # The throw edge: the three throws' replacement states, stacked,
            # walk the one subtree below in one pass and are split after.
            # Under sampling each (board, hero state) keeps k of its twelve
            # replacements per throw, scaled 12/k; hero's throws themselves
            # are all walked.
            hole = d.hole_of[h]
            fan = edge.draws[0].targets.shape[-1]
            parts = []
            for draw in edge.draws:
                replacements = draw.targets[b[:, None], hole]  # (nb, nh, 12)
                pick = draws.subset(draws.sampling.hero_draws, fan, (nb, nh))
                parts.append(replacements if pick is None else np.take_along_axis(replacements, pick, axis=-1))
            kept = parts[0].shape[-1]
            stacked = np.concatenate(parts, axis=-1)  # (nb, nh, 3 × kept)
            below = self._value(sigma, hero, edge.child, u, stacked.reshape(nb, -1), b, draws)
            below = below.reshape(nb, nh, len(edge.draws), kept).sum(axis=-1)
            if kept < fan:
                below *= fan / kept
            for j, column in enumerate(edge.actions):
                values[..., column] = below[..., j]
        return values

    def _value(
        self, sigma: _Sigma, hero: int, node: _Node, u: np.ndarray, h: np.ndarray, b: np.ndarray, draws: _Draws
    ) -> np.ndarray:
        """Hero's weighted expected chips from `node`, `(nb, nh)`, both seats at σ, the deck averaged (or sampled, by `draws`)."""
        d = self.description
        nb, nh = h.shape
        if node.kind is NodeKind.TERMINAL:
            compat, share = self._showdown(node.level, b, h, u, shares=node.fold_winner is None)
            if node.fold_winner is not None:
                sign = 1.0 if node.fold_winner == hero else -1.0
                return sign * node.stake * compat
            return node.pot * share - node.committed[hero] * compat
        if node.kind is NodeKind.CHANCE:
            if node.deals_board:
                level = d.levels[node.child.level]
                kids = level.children_of[b]  # (nb, 14)
                full = kids.shape[1]
                pick = draws.subset(draws.sampling.board_cards, full, (nb,))
                if pick is not None:
                    kids = np.take_along_axis(kids, pick, axis=1)
                fan = kids.shape[1]
                spread = node.prob * u[:, None, :] * level.ok[kids]
                if fan < full:
                    spread *= full / fan
                below = self._value(
                    sigma, hero, node.child,
                    spread.reshape(-1, N_STATES), np.repeat(h, fan, axis=0), kids.ravel(), draws,
                )
                return below.reshape(nb, fan, nh).sum(axis=1)
            return self._value(
                sigma, hero, node.child, node.prob * u * d.levels[node.level].ok[b], h, b, draws
            )
        if node.player == hero:
            index = d.keys[(node.level, node.discards[hero])].index[b[:, None], h]  # (nb, nh)
            valid = index >= 0
            mix = np.where(valid[..., None], sigma[node.point][np.where(valid, index, 0)], 0.0)
            return (self._action_values(sigma, hero, node, u, h, b, draws) * mix).sum(axis=-1)
        index = d.keys[(node.level, node.discards[node.player])].index[b]  # (nb, S)
        valid = index >= 0
        safe = np.where(valid, index, 0)
        share = draws.actions(sigma[node.point][safe])  # (nb, S, width)
        total = np.zeros((nb, nh))
        for edge in node.edges:
            pushed = np.zeros_like(u)
            for column, draw in zip(edge.actions, edge.draws, strict=True):
                played = u * np.where(valid, share[..., column], 0.0)
                if draw is None:
                    pushed += played
                    continue
                pick = draws.subset(draws.sampling.opponent_draws, draw.targets.shape[-1], (nb, len(HOLES)))
                pushed += _push(played, draw, b, pick)
            # A line no opponent state takes is worth nothing below; under
            # action sampling most are, and walking them would cost the
            # whole subtree for a zero.
            if pushed.any():
                total += self._value(sigma, hero, edge.child, pushed, h, b, draws)
        return total

    # -- the showdown and compatibility ------------------------------------

    def _showdown(
        self, level: int, b: np.ndarray, h: np.ndarray, u: np.ndarray, *, shares: bool
    ) -> tuple[np.ndarray, np.ndarray | None]:
        """Per (board i, hero state j): Σ_o u_i[o]·compat(h_ij, o) and, with `shares`, the same weighted by hero's pot share.

        In → out: `b (nb,)` board rows at `level`, `h (nb, nh)` hero states,
        `u (nb, N_STATES)` the opponent's weight on each of its states →
        `(nb, nh)` compatible weight and, at a showdown, hero's expected
        share of the pot. Purpose: every terminal of every play-out ends
        here. It routes by hero count: the per-row boost's one state and a
        spot's few hundred go to the dense form, a post-throw spot's
        thousands to the sorted form, which computes the same numbers (to
        rounding) in time that grows with nh + 102,000 entries a board
        instead of nh × 455 holes.
        """
        if h.shape[1] >= (SORTED_FROM if shares else SORTED_FROM_COMPAT):
            return self._sorted_showdown(level, b, h, u, shares=shares)
        return self._dense_showdown(level, b, h, u, shares=shares)

    def _sorted_showdown(
        self, level: int, b: np.ndarray, h: np.ndarray, u: np.ndarray, *, shares: bool
    ) -> tuple[np.ndarray, np.ndarray | None]:
        """The dense showdown's numbers from prefix sums over opponent states sorted by (card subset, rank).

        In → out: as `_showdown`. Practically: for hero cards C, the weight
        of opponents whose cards D miss C is Σ_{S⊆C} (−1)^|S| · (weight of
        opponents with S ⊆ D), an inclusion–exclusion over at most 16
        subsets; each term is one group of the ladder, read as the difference
        of two prefix sums. At a showdown the same group read below and above
        hero's rank gives Σ w·sign(rank difference), so the share
        ¼(2 + sign_inner + sign_outer) needs one ladder per half: inner
        (fixed) and outer (per board set). Ties fall between `lt` and `le`
        and count for neither side, as sign 0 does. Values within
        `_SORTED_FLOOR` of a board's total weight are rounding and return 0.
        Purpose: PCS scores every hero hand of a spot at once, where the dense
        form's 455 × nh comparison dominated the boost's clock.
        """
        d = self.description
        g, inner = _groups(), _inner_ladder()
        nb = h.shape[0]
        live = (d.valid[h] & (d.levels[level].ok[b[:, None], h] > 0.0)).astype(np.float64)
        sign, lohi = g.sign[h], g.lohi[h]  # (nb, nh, 16), (nb, nh, 16, 2)
        offset = (np.arange(nb, dtype=np.int64) * (inner.state.size + 1))[:, None, None, None]
        cum = _prefix(u[:, inner.state]).ravel()
        at = cum[offset + lohi]  # each subset group's running total at lo and at hi
        compat = np.einsum("bhk,bhk->bh", sign, at[..., 1] - at[..., 0])
        # u is a reach vector, non-negative in every use; abs is a safeguard, not a case.
        floor = _SORTED_FLOOR * np.abs(u).sum(axis=1, keepdims=True)
        live = np.where(np.abs(compat) > floor, live, 0.0)
        if not shares:
            return compat * live, None
        # Σ_group w·sign(rank_hero − rank) = (below) − (above) = cum[lt] + cum[le] − cum[lo] − cum[hi].
        span = at.sum(axis=-1)
        signed_inner = np.einsum("bhk,bhk->bh", sign, cum[offset + inner.ltle[h]].sum(axis=-1) - span)
        states, ltle = _outer_ladders()
        sets = d.set_of_row[b]
        cum = _prefix(u[np.arange(nb)[:, None], states[sets]]).ravel()
        at = cum[offset + lohi]
        signed_outer = np.einsum(
            "bhk,bhk->bh", sign, cum[offset + ltle[sets[:, None], h]].sum(axis=-1) - at.sum(axis=-1)
        )
        return compat * live, (0.5 * compat + 0.25 * signed_inner + 0.25 * signed_outer) * live

    def _dense_showdown(
        self, level: int, b: np.ndarray, h: np.ndarray, u: np.ndarray, *, shares: bool
    ) -> tuple[np.ndarray, np.ndarray | None]:
        """`_showdown` by direct comparison against the opponent's 455 holes: cheapest for a handful of hero states, and the sorted form's oracle.

        Compatibility is the two card sets being disjoint — hero's hole and
        thrown card against the opponent's hole and thrown card — and a hero
        state that holds a card of its own board is no state and scores
        zero. Folded over the opponent's HOLES: u_i summed over the 16 slots
        of each hole gives the hole's total reach, and the slots of the cards
        hero holds are subtracted back out, because an opponent who threw one
        of hero's cards cannot be there. Shares come from the dense ranks of
        both halves: ¼(2 + sign(inner) + sign(outer)).
        """
        d = self.description
        nb, nh = h.shape
        folded = u.reshape(nb, len(HOLES), SLOTS)
        total = folded.sum(axis=-1)  # (nb, 455)
        mine = d.holds[h].astype(np.float64).transpose(0, 2, 1)  # (nb, 15, nh)
        shared = d.hole_holds @ mine  # (nb, 455, nh): cards an opponent hole shares with hero
        excluded = folded[:, :, 1:] @ mine  # (nb, 455, nh): reach of that hole's states that threw a card of hero's
        terms = np.where(shared == 0.0, total[:, :, None] - excluded, 0.0)
        live = (d.valid[h] & (d.levels[level].ok[b[:, None], h] > 0.0)).astype(np.float64)
        compat = terms.sum(axis=1) * live
        if not shares:
            return compat, None
        hole = d.hole_of[h]  # (nb, nh)
        sets = d.set_of_row[b]  # (nb,)
        inner = np.sign(d.inner[hole][:, None, :] - d.inner[None, :, None])
        outer = np.sign(d.outer[sets[:, None], hole][:, None, :] - d.outer[sets][:, :, None])
        share = 0.25 * (2.0 + inner + outer)
        return compat, (terms * share).sum(axis=1) * live

def _prefix(w: np.ndarray) -> np.ndarray:
    """Running totals along the last axis with a leading zero: `(nb, E)` → `(nb, E + 1)`, so the sum of entries [i, j) is `out[:, j] − out[:, i]`."""
    out = np.zeros((w.shape[0], w.shape[1] + 1))
    np.cumsum(w, axis=1, out=out[:, 1:])
    return out

def _push(played: np.ndarray, draw: _DrawMap, b: np.ndarray, pick: np.ndarray | None = None) -> np.ndarray:
    """Each pair's vector through a throw on its level-1 board: every pre-draw hole spreads over its twelve replacements, or over the k of them `pick` keeps, scaled 12/k."""
    m = played.shape[0]
    targets = draw.targets[b]  # (m, 455, 12)
    full = targets.shape[2]
    if pick is not None:
        targets = np.take_along_axis(targets, pick, axis=2)
    offsets = (np.arange(m) * N_STATES)[:, None, None]
    weights = np.repeat(played[:, draw.source], targets.shape[2], axis=1).ravel()
    if targets.shape[2] < full:
        weights *= full / targets.shape[2]
    return np.bincount((offsets + targets).ravel(), weights=weights, minlength=m * N_STATES).reshape(
        m, N_STATES
    )

@cache
def _full_game() -> BoostTargets:
    weights = _weights(None)
    return BoostTargets(_description(), weights, (_own_deal(weights[0]), _own_deal(weights[1])))
