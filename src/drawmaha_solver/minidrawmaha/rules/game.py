"""Mini-drawmaha rules: a bomb pot, one draw, and a pot that pays twice.

Rung 3's game, and the first one on this ladder with **no referee anywhere** —
no engine implements Drawmaha, so every rule here is a decision, and the ones
that are not simply inherited from real Drawmaha are argued in §3–§4 of the
rung-3 plan. The hand, start to finish:

1. Both players ante from equal stacks: **1** from **26** chips in the game
   every committed result was solved at, and whatever `GameSettings` says in
   any other (`settings.py`). No blinds, no position asymmetry, and **no
   preflop betting** — it is a bomb pot, so the money is in before anybody
   has seen a board card.
2. Three private cards each, then **board card 1**, face up.
3. **Betting round 1.**
4. **The draw**, sequential: P0 throws **at most one** of their three cards,
   then P1 does, knowing *whether* P0 drew but never which card. The
   replacement is dealt **face down** — the full game's face-up draw-one house
   rule is not played at this rung.
5. **Board card 2**, then **betting round 2**, then the showdown.
6. **The pot splits in half.** The **inner** half goes to the best 3-card hand
   made of the three private cards alone; the **outer** half to the best 4-card
   hand made of exactly two private cards plus both board cards. Each half is
   won outright or chopped; winning both is a scoop.

Three things here are genuinely new against rung 2, and each has a trap:

* **The chance node depends on the action.** Leduc's board came out the same way
  whatever anyone did. Here the draw decides whether a chance node happens at
  all: stand pat and the deck never acts, throw a card and it deals one. A
  throw is therefore two nodes — the decision, then the replacement — and in
  between, the actor's hole is *short*, which is exactly how `kind` knows the
  deck owes them a card. The machinery deals `k` at a chance node rather than
  one, because the cap is a constant and the rest of the file does not know
  what it is.
* **Thrown cards leave the deck for good, and only their owner knows which.**
  `remaining_deck()` is derived from the state, never counted down from 15, so a
  discard can never be redealt to anybody.
* **A draw action names a card by position, and the positions are canonical.**
  `THROW_LOW` throws the lowest of the actor's three cards *ordered by the
  canonical suit labels* of their whole visible picture, not by the physical
  suit numbers. Under physical numbers, two positions that differ only by a suit
  swap sort their equal-ranked cards in opposite orders, so one ledger's "throw
  the lowest" would mean the board-suited card in one and the offsuit card in
  the other — the same infoset pointing at two different decisions. See
  `draw_order`.

Betting is pot-limit with the action set `{fold, check/call, pot}`, one
pot-sized bet, and the stack is what caps the escalation: from the 2-chip ante
pot an *uncapped* raise war would commit each actor 2 → 8 → 26 of their own
chips, so a 26-chip stack buys a bet, a raise and an all-in shove, and nothing
deeper. Those are the uncapped numbers, and only the first two are what a stack
of 26 actually pays: 25 is all there is behind the ante, so the third level
truncates to an all-in and `chip_state().in_round` tops out at 25, never 26.
That is the whole reason for the number. Round 1 has 13 complete lines; round 2
opens in whichever of four (pot, stacks) states round 1 left behind, so the
infoset key needs no explicit chip counts — the lines determine them, given
the game.

**The ante, the stack and the bet sizes are not constants of this file.**
They arrive as a `GameSettings`, carried by every `MiniState` and every
`InfoSet` and handed to the free functions that replay a betting line
(`chip_state`, `betting_legal_actions`). Nothing here defaults to a game: a
state built without settings is a `TypeError`, so no caller can end up
replaying the 26-chip game's money under another game's cards. The numbers in
the paragraph above are that 26-chip game, `settings.POT_LIMIT_26`, where
every bet and raise is the pot; a shorter stack ends the war a level sooner
and a deeper one a level later, and the tree changes with it.

In any other game the one bet action, still called `POT`, puts in the
actor's own size: each seat has a bet size and a raise size for each of the
two rounds, a whole percent of the pot from 10 to 100, and a raise is at
least the bet it answers unless it is all-in (`_bet_size`). A smaller size
makes a longer raise war, so the sizes change the tree as the stack does.
A seat may also have a second, smaller bet, `SMALL_BET`, and a third between
the two, `MID_BET`, offered beside `POT` where nothing is owed; there is
never a second raise. Two sizes that would put in the same chips are offered
once, under the larger one's name (`_smaller_bets`).

A node is one of three kinds — `DECISION`, `CHANCE`, `TERMINAL` — and that
trichotomy is what a tree walker branches on. States are frozen: `apply` and
`apply_chance` return new ones, so a walker never has to undo a move.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from itertools import combinations
from typing import TYPE_CHECKING

from drawmaha_solver.minidrawmaha.rules.cards import (
    DECK,
    Card,
    canonical,
    canonical_relabelling,
    hand_symbol,
)
from drawmaha_solver.minidrawmaha.rules.hands import (
    BOARD_CARDS,
    HOLE_CARDS,
    inner_score,
    outer_score,
)
from drawmaha_solver.minidrawmaha.rules.settings import GameSettings, Sizes

if TYPE_CHECKING:  # pragma: no cover - typing only
    import numpy as np

# The deck as a membership test. Every state construction asks "is this a real
# card?" of up to twelve cards, and `DECK` is an ordered tuple because dealing
# and rendering want the order — so the set is kept beside it rather than
# rebuilt per check.
_DECK_SET = frozenset(DECK)

# ---------------------------------------------------------------------------
# The shape of a hand
# ---------------------------------------------------------------------------

# The ante, the stack and the bet sizes are `GameSettings`, not constants here: see the module
# docstring. Everything below is the same in every game this rung can play.

N_ROUNDS = 2

# Board card 1 comes before the betting, board card 2 after the draw.
BOARD_STREETS = (1, 1)

# At most ONE of your three cards, realised by the four masks in `DISCARD_MASK`
# — this constant states the cap the masks obey rather than generating them.
#
# The cap is the biggest single lever on this rung's cost, bigger than the deck:
# at two, the draw node is 7 actions wide and the post-draw key count is 61,590;
# at one it is 4 wide and 11,140, which is fewer keys than the whole 12-card deck
# would cost at a cap of two. Both ranking tables are untouched either way —
# they depend on the deck, not on the cap. What one buys instead of two is the
# loss of the two-card draw: a player can improve a card, never a pair of them,
# so no line ever reshapes a hand wholesale. Restoring it is this constant plus
# the three two-card masks; nothing else in the file counts to two.
THROW_CAP = 1

class Action(IntEnum):
    """Every decision in the game, betting and drawing, in one enum.

    The values are NOT ledger indices. A ledger is as wide as
    `legal_actions()` at its infoset, and entry k belongs to
    `legal_actions()[k]` — which at a betting node is 2 or 3 of the first three
    members (and up to 4 of the betting members where a seat opens for more
    than one size) and at a draw node is all four throws.

    The throws are a 3-bit mask over the actor's three cards with popcount at
    most `THROW_CAP`, and the names read low/mid/top in `draw_order` — the
    canonical order, not the order the cards happened to be dealt in.
    """

    FOLD = 0
    CHECK_CALL = 1  # check when nothing is owed, call when something is
    POT = 2  # bet or raise the actor's size for the round, capped at the stack: the pot in the 26-chip game, whence the name

    THROW_NONE = 3  # 0b000 — stand pat, and the deck does not act at all
    THROW_LOW = 4  # 0b001
    THROW_MID = 5  # 0b010
    THROW_TOP = 6  # 0b100

    # Last, not beside POT: the values above are the net's head columns and
    # what every committed export and checkpoint was written with.
    SMALL_BET = 7  # open for the smallest of the seat's bets, in a game that has more than one
    MID_BET = 8  # open for the bet between SMALL_BET and POT, in a game that has three

# Every way to put chips in unasked, the full bet first; only POT is also a raise.
BET_ACTIONS = (Action.POT, Action.SMALL_BET, Action.MID_BET)
BETTING_ACTIONS = (Action.FOLD, Action.CHECK_CALL, *BET_ACTIONS)

DISCARD_MASK = {
    Action.THROW_NONE: 0b000,
    Action.THROW_LOW: 0b001,
    Action.THROW_MID: 0b010,
    Action.THROW_TOP: 0b100,
}

# Ascending by value, which is the order a draw ledger's columns are in.
DRAW_ACTIONS = tuple(DISCARD_MASK)

def throw_count(action: Action) -> int:
    """How many cards `action` throws away — the public half of a draw."""
    return DISCARD_MASK[action].bit_count()

# The betting shorthand, and only the betting: a draw never appears inside a
# betting line, so a throw has no symbol here. It reads as a word through
# `action_label` and as a count through `InfoSet.__str__`, which is the whole
# of what the table learns about it anyway.
#
# CHECK_CALL is absent for a different reason: it renders as `x` or `c`
# depending on whether anything is owed, which is context a dict does not have.
# See `line_symbol`.
ACTION_SYMBOL = {Action.FOLD: "f", Action.POT: "p", Action.SMALL_BET: "b", Action.MID_BET: "m"}

def _facing_bet(line: tuple[Action, ...]) -> bool:
    """True when the player to act has chips to match.

    A pattern, not an amount: only a bet or raise leaves anything outstanding, and a
    CHECK_CALL either checked or matched. The amount owed needs the pot and the
    stacks, and `betting_legal_actions` reads it off `chip_state` instead.
    """
    return bool(line) and line[-1] in BET_ACTIONS

def action_label(action: Action, line: tuple[Action, ...] = ()) -> str:
    """The poker word for `action`, for display only.

    CHECK_CALL is a check with nothing owed and a call facing a bet; POT is a
    bet into an unraised pot and a raise otherwise — so the label needs the
    round's line, exactly as in rung 2. A throw names the cards it discards by
    their canonical position, because that is what the action means.
    """
    if action not in BETTING_ACTIONS:
        thrown = [
            name
            for bit, name in enumerate(("low", "mid", "top"))
            if DISCARD_MASK[action] >> bit & 1
        ]
        return "stand pat" if not thrown else "throw " + "+".join(thrown)
    if action is Action.FOLD:
        return "fold"
    if action is Action.CHECK_CALL:
        return "call" if _facing_bet(line) else "check"
    if action is Action.SMALL_BET:
        return "small bet"
    if action is Action.MID_BET:
        return "mid bet"
    return "raise" if _facing_bet(line) else "bet"

def line_symbol(line: tuple[Action, ...]) -> str:
    """One betting round as `xppc`-style shorthand: check, bet, bet, call.

    `x` and `c` are the same `CHECK_CALL` action doing two different jobs, and
    which job depends on whether anything was owed — so the shorthand replays
    the round rather than mapping actions one to one. The plan's line tables are
    written in this notation, and `test_game.py` compares against them.
    """
    text = ""
    for turn, action in enumerate(line):
        if action is Action.CHECK_CALL:
            text += "c" if _facing_bet(line[:turn]) else "x"
        else:
            text += ACTION_SYMBOL[action]
    return text

# ---------------------------------------------------------------------------
# The shape of one betting round
# ---------------------------------------------------------------------------
#
# Three predicates are the whole betting rule set, and both rounds obey them:
# what may be done, what ends the hand, what closes the round. No list of legal
# lines exists in this file — the 13 of round 1 are grown from these in
# `test_game.py` and compared against the plan's table there, which is the only
# place a hand-written list can actually catch anything.

def _is_fold(line: tuple[Action, ...]) -> bool:
    """True once someone has given up the hand, in either round."""
    return bool(line) and line[-1] is Action.FOLD

def _is_closed(line: tuple[Action, ...], behind: tuple[int, int]) -> bool:
    """True once the stakes are level and nobody is left to act.

    The opening CHECK_CALL is a check, not a close — `(check,)` is still the
    other player's turn — so a closing call needs something in front of it.
    The second clause is the all-in case: after `pppc` both stacks are empty, so
    round 2 opens with no decision in it at all and closes at length zero.
    """
    if behind == (0, 0):
        return True
    return len(line) >= 2 and line[-1] is Action.CHECK_CALL

def _legal_betting(owed: int, behind: int, *, smaller: tuple[Action, ...] = ()) -> tuple[Action, ...]:
    """The rule itself: what is owed, what is behind, and which smaller bets are on offer.

    Fold is not offered when checking is free — mirroring rung 2, where an
    opening player gets `{call, raise}` only — and POT needs chips beyond the
    call, so the stack ends an escalation with no raise cap anywhere. The
    one-wide answer is unreachable while both seats start with the same stack,
    whatever its size (a player with nothing behind and nothing owed has
    already closed the round); it is here for the game where they do not.
    The settings never reach this function: they decide `owed` and `behind`,
    in `_replay`, and `smaller`, in `_smaller_bets`, and the rule reads
    only those. `smaller` matters only where nothing is owed, and is listed
    after POT, so the answer stays ascending by value.
    """
    if owed == 0:
        if behind > 0:
            if smaller:
                return (Action.CHECK_CALL, Action.POT, *smaller)
            return (Action.CHECK_CALL, Action.POT)
        return (Action.CHECK_CALL,)
    if behind > owed:
        return (Action.FOLD, Action.CHECK_CALL, Action.POT)
    return (Action.FOLD, Action.CHECK_CALL)

# ---------------------------------------------------------------------------
# The money
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class ChipState:
    """Where the chips are: the pot, what each player has put in, what is left.

    `committed` counts the whole hand including the ante, `in_round` only the
    round now in progress — the difference is what a call has to match. Derived
    from the betting lines alone, which is why no infoset carries chip counts.
    """

    pot: int
    committed: tuple[int, int]
    behind: tuple[int, int]
    in_round: tuple[int, int]

    def owed_by(self, player: int) -> int:
        """What `player` must put in to match the other, this round."""
        return self.in_round[1 - player] - self.in_round[player]

def _bet_size(*, pot: int, owed: int, behind: int, percent: int) -> int:
    """Chips a bet or raise of `percent` of the pot puts in, all-in capped.

    `pot` is every chip in the middle, `owed` what the actor must match,
    `behind` what the actor has left, all in whole chips; `percent` is the
    actor's own size for this round, 10 to 100 (`settings.Sizes`): its bet
    size facing nothing, its raise size facing a bet.

    Facing nothing, the bet is that share of the pot, rounded to the nearest
    chip (half up) and never less than one. Facing `owed`, the raise is that
    share of the pot *after* the call, put in on top of the call, and at
    least `owed` again: heads-up, what is owed is exactly the bet or raise
    being answered, so this is the usual minimum raise ("at least double").
    Either is cut to what the actor has behind, and an all-in may therefore
    raise by less than the minimum.

    At 100 percent both lines are the standard pot-limit rule,
    `owed + min(pot + owed, behind - owed)`, which is the 26-chip game's
    2 -> 8 -> 26 ladder; the minimum never binds there. The cap is the
    stack, so there is no explicit raise count anywhere in this file.
    """
    # Written with comparisons and a branch for the pot, not `min`, `max`
    # and one formula: this runs for every bet of every replay, several
    # replays a node, and the 26-chip game should not pay for sizes it does
    # not use. `(100 * x + 50) // 100` is `x`, so the branch changes nothing.
    if owed == 0:
        bet = pot if percent == 100 else (percent * pot + 50) // 100 or 1
        return bet if bet < behind else behind
    lift = pot + owed if percent == 100 else (percent * (pot + owed) + 50) // 100
    if lift < owed:
        lift = owed
    room = behind - owed
    return owed + (lift if lift < room else room)

_NO_BETS: tuple[Action, ...] = ()
_SMALL = (Action.SMALL_BET,)
_MID = (Action.MID_BET,)
_SMALL_AND_MID = (Action.SMALL_BET, Action.MID_BET)

def _smaller_bets(*, pot: int, behind: int, size: Sizes) -> tuple[Action, ...]:
    """The bets under the full one that a seat opening with `behind` chips into `pot` really has.

    In: whole chips and the seat's `Sizes` for the round. Out: none, one or
    both of `SMALL_BET` and `MID_BET`, ascending, to list after `POT`.

    Empty when the game gives the seat no smaller size. A size is also left
    out when the stack or the rounding makes it the same chips as a larger
    one, which keeps its name: the all-in is `POT`, and a quarter of the pot
    that rounds up to half is `MID_BET`. Two actions that lead to one
    position would be the same decision counted twice, and would split its
    frequency between two names.
    """
    if not size.small_bet_percent:
        return _NO_BETS
    full = _bet_size(pot=pot, owed=0, behind=behind, percent=size.bet_percent)
    small = _bet_size(pot=pot, owed=0, behind=behind, percent=size.small_bet_percent)
    if size.mid_bet_percent:
        mid = _bet_size(pot=pot, owed=0, behind=behind, percent=size.mid_bet_percent)
        if mid < full:
            return _SMALL_AND_MID if small < mid else _MID
    return _SMALL if small < full else _NO_BETS

def chip_state(betting: tuple[tuple[Action, ...], ...], settings: GameSettings) -> ChipState:
    """Replay the betting of `settings`'s game and report where the chips ended up.

    `betting` is one line of actions per round begun; the answer is in whole
    chips. One pass per round. A folder stops paying where they stood, so
    their contribution is whatever they had already matched — which is what a
    fold hands to the winner. The same line is a different spot at another
    stack (`pp` leaves the raiser 17 behind at 26 chips and all-in at 8), so
    the settings are required and nothing supplies them by default.
    """
    return _replay(betting, settings, validate=False)

def _replay(
    betting: tuple[tuple[Action, ...], ...], settings: GameSettings, *, validate: bool
) -> ChipState:
    """Walk the betting once, optionally checking each action as it goes.

    The only place the settings are read: the pot opens at two antes and
    each seat at `stack - ante` behind, a bet or raise is the actor's own
    size for the round (`sizes[seat][round]`, through `_bet_size`), and
    every later number follows from the actions.

    The chips and the rules are the same walk: what a player may do depends on
    what is owed and what is behind, and both of those are only known by having
    replayed the money up to that point. So validation rides along on the
    replay — one pass — rather than re-deriving the chip state per action, which
    is what `MiniState.__post_init__` used to cost on every construction. Rung 2
    could check a line against a precomputed set of reachable lines instead,
    because its bet sizes were constants; here legality depends on the stacks.
    """
    ante = settings.ante
    sizes = settings.sizes
    pot = 2 * ante
    committed = [ante, ante]
    behind = [settings.stack - ante, settings.stack - ante]
    in_round = [0, 0]
    for index, line in enumerate(betting):
        in_round = [0, 0]
        for turn, action in enumerate(line):
            player = turn % 2
            owed = in_round[1 - player] - in_round[player]
            if validate:
                done = line[:turn]
                if _is_fold(done) or _is_closed(done, (behind[0], behind[1])):
                    raise ValueError(f"{line} goes on after the round ended")
                smaller = _NO_BETS if owed else _smaller_bets(
                    pot=pot, behind=behind[player], size=sizes[player][index]
                )
                if action not in _legal_betting(owed, behind[player], smaller=smaller):
                    history = (*betting[:index], done)
                    raise ValueError(f"{action!r} is not legal after {history}")
            if action is Action.FOLD:
                break
            if action is Action.CHECK_CALL:
                put = min(owed, behind[player])
            else:
                # The actor's own size for this round: its raise size when
                # something is owed, and otherwise the bet the action names.
                # POT is tested first because it is nearly every bet; the
                # last branch is POT again, so an unchecked replay reads
                # any other action as the full bet, as it always has.
                size = sizes[player][index]
                if owed:
                    percent = size.raise_percent
                elif action is Action.POT:
                    percent = size.bet_percent
                elif action is Action.SMALL_BET:
                    percent = size.small_bet_percent
                elif action is Action.MID_BET:
                    percent = size.mid_bet_percent
                else:
                    percent = size.bet_percent
                put = _bet_size(pot=pot, owed=owed, behind=behind[player], percent=percent)
            in_round[player] += put
            committed[player] += put
            behind[player] -= put
            pot += put
    return ChipState(
        pot=pot,
        committed=(committed[0], committed[1]),
        behind=(behind[0], behind[1]),
        in_round=(in_round[0], in_round[1]),
    )

def betting_legal_actions(
    betting: tuple[tuple[Action, ...], ...], settings: GameSettings
) -> tuple[Action, ...]:
    """What the player to act may do at a betting node of `settings`'s game, ascending by value.

    `betting` is the lines so far, the last one the round in progress. The
    answer is a ledger's width and column order at that spot, and it moves
    with the stack: whether a raise is still on offer is whether the actor
    has chips beyond the call.
    """
    state = chip_state(betting, settings)
    player = len(betting[-1]) % 2
    owed, behind = state.owed_by(player), state.behind[player]
    smaller = _NO_BETS if owed else _smaller_bets(
        pot=state.pot, behind=behind, size=settings.sizes[player][len(betting) - 1]
    )
    return _legal_betting(owed, behind, smaller=smaller)

# ---------------------------------------------------------------------------
# The draw
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class DrawSignal:
    """What the table learns when a player draws: the count, and nothing else.

    *Which* card was thrown is private and *what* replaced it is dealt face
    down, so this one number — 0 or 1 at this cap — is the entire public record
    of a draw. The full game's face-up draw-one rule would add a card here; at
    this rung it does not exist.
    """

    count: int

    def __post_init__(self) -> None:
        if not 0 <= self.count <= THROW_CAP:
            raise ValueError(f"a draw throws 0 to {THROW_CAP} cards, got {self.count}")

def _picture(
    hole: tuple[Card, ...], discarded: tuple[Card, ...], board: tuple[Card, ...]
) -> tuple[tuple[Card, ...], ...]:
    """The groups `canonical` relabels: the hole, the discards, then ONE group per board card."""
    return (hole, discarded, *((card,) for card in board))

def canonical_picture(
    hole: tuple[Card, ...], discarded: tuple[Card, ...], board: tuple[Card, ...]
) -> tuple[tuple[Card, ...], tuple[Card, ...], tuple[Card, ...]]:
    """What the acting player sees, suits relabelled, the board in the order it came.

    `canonical` sorts every group it is handed, so passing the board as one
    group would forget which card came first. That is a fact the player
    remembers: round 1 was played against the first card alone, and "6h then
    3d" and "3d then 6h" reach round 2 behind betting that said different
    things about the opponent's hand. Merging them costs perfect recall, and on
    the first 1M-iteration solve an adversary who remembered the order took
    0.012 chips a hand more than one who did not. So each board card is its own
    one-card group — sorting a group of one is a no-op — and the relabelling
    still runs over the whole picture in one call.

    The one merge that survives is the real one: when a relabelling swaps the
    two board cards and fixes the hole, "3d then 3h" behind a club hole IS
    "3h then 3d", and both come back as one key. That is why ordering the
    board takes the two-card keys from 5,160 to 10,170 and not to 10,320.

    Every key in the rung is built here — `MiniState.infoset`, the enumerator,
    the readout and the grader's key map — so none of them can keep the order
    while another forgets it.
    """
    hole, discarded, *streets = canonical(*_picture(hole, discarded, board))
    return hole, discarded, tuple(card for street in streets for card in street)

def draw_order(
    *, hole: tuple[Card, ...], discarded: tuple[Card, ...], board: tuple[Card, ...]
) -> tuple[Card, ...]:
    """The actor's three cards as `THROW_LOW`, `THROW_MID`, `THROW_TOP` index them.

    Sorted by rank, and ties within a rank broken by the **canonical** suit
    label of the actor's whole visible picture rather than by the physical suit
    number. That is not decoration, it is what keeps the draw actions meaningful
    across an infoset.

    Take a hole of two low cards and a high one, with a board card sharing a
    suit with exactly one of the low pair. Two such positions can differ by a
    suit swap alone — the same position twice, one ledger. Ordered by physical
    suit, "the lowest card" is the board-suited card in one and the offsuit card
    in the other, so a single strategy would be throwing two different cards.
    Ordered by canonical label, position k is the same card in both, and the
    ledger's four columns mean one thing each.
    """
    relabelling = canonical_relabelling(*_picture(hole, discarded, board))
    return tuple(sorted(hole, key=lambda card: (card.rank, relabelling[card.suit])))

# ---------------------------------------------------------------------------
# The showdown
# ---------------------------------------------------------------------------

def pot_shares(
    holes: tuple[tuple[Card, ...], tuple[Card, ...]], board: tuple[Card, ...]
) -> tuple[float, float]:
    """Each player's share of the pot at a showdown, as fractions summing to 1.

    Two independent comparisons, half the pot on each. A scoop is `(1, 0)`, one
    half each is `(0.5, 0.5)`, and winning one half while chopping the other is
    `(0.75, 0.25)`. Quarters are real outcomes here, which is why shares are
    fractions and `returns()` is in floats: a split-pot game does not always pay
    in whole chips.
    """
    shares = [0.0, 0.0]
    for scores in (
        (inner_score(holes[0]), inner_score(holes[1])),
        (outer_score(holes[0], board), outer_score(holes[1], board)),
    ):
        if scores[0] > scores[1]:
            shares[0] += 0.5
        elif scores[1] > scores[0]:
            shares[1] += 0.5
        else:
            shares[0] += 0.25
            shares[1] += 0.25
    return (shares[0], shares[1])

def _chips(winner: int, stake: float) -> tuple[float, float]:
    """The zero-sum payoff pair: `winner` collects `stake`, the other pays it.

    One place the sign is decided. Written inline at each call site it is two
    mirrored ternaries that read the same and mean opposite things.
    """
    amount = float(stake)
    return (amount, -amount) if winner == 0 else (-amount, amount)

# ---------------------------------------------------------------------------
# Information sets
# ---------------------------------------------------------------------------

class NodeKind(StrEnum):
    """Which of the three things a node can be — the trichotomy a walk turns on.

    Every accessor on `MiniState` belongs to exactly one kind and refuses at the
    other two, so `returns()` can never report a pot nobody has won.
    """

    DECISION = "decision"
    CHANCE = "chance"
    TERMINAL = "terminal"

_WHO_ACTS = {
    NodeKind.DECISION: "a player is to act",
    NodeKind.CHANCE: "the deck is to act",
    NodeKind.TERMINAL: "the hand is over",
}

@dataclass(frozen=True, slots=True)
class InfoSet:
    """What the player to act knows, with the suits relabelled to canonical form.

    Four private-to-public facts and two public ones. `hole` is always three
    cards — the draw replaces what it throws, so a player never acts holding
    fewer. `discarded` is what **this** player threw away, and it is mandatory:
    the discard is the player's own action, so perfect recall forbids dropping
    it, and both CFR's guarantees and the exact best-response recursion assume
    perfect recall. Without it, a player who threw a low card and drew a high
    one would share a ledger with one who was simply dealt that high card —
    two histories they can plainly tell apart, with different cards missing
    from the deck.

    What is deliberately **not** stored is which of the three cards were kept
    and which were drawn. Merging those is lossless rather than an abstraction:
    both histories hold the same cards, have removed the same cards from the
    deck, and pay out identically, so their continuation games are the same
    game.

    `hole`, `discarded` and `board` are canonicalised **jointly, in one suit
    relabelling** — separately would forget whether the hole shares the board's
    suit, which is what a flush is. `board` keeps the order it was dealt in:
    round 1 was played against the first card alone, so which card came first
    is something the player remembers (see `canonical_picture`). `draws`
    carries counts only and has no suits to relabel. The opponent's cards
    appear nowhere; that indistinguishability is the game.

    `settings` is which game the key belongs to, and it is part of the key's
    identity: equal cards and an equal betting line under two stacks are two
    keys. The player knows what game they sat down in, and the line alone
    does not say (`pp` is a raise with chips behind at one stack and a shove
    at another), so a key without it would let one game's strategy be read,
    and graded, as another's. Keyword-only and required.
    """

    player: int
    hole: tuple[Card, ...]
    discarded: tuple[Card, ...]
    board: tuple[Card, ...]
    draws: tuple[DrawSignal, ...]
    betting: tuple[tuple[Action, ...], ...]
    settings: GameSettings = field(kw_only=True)

    def __post_init__(self) -> None:
        # An infoset is a ledger key, so a malformed one does not crash — it
        # quietly allocates a second ledger for a position that already has
        # one, or shares one between positions that must not share. Every
        # check here exists because its failure mode is silent.
        if self.player not in (0, 1):
            raise ValueError(f"player is 0 or 1, got {self.player!r}")
        # A player never acts holding fewer than three: the draw's replacements
        # arrive before anybody's next decision.
        if len(self.hole) != HOLE_CARDS:
            raise ValueError(f"a player acts on {HOLE_CARDS} cards, got {self.hole}")
        if len(self.discarded) > THROW_CAP:
            raise ValueError(f"a draw throws at most {THROW_CAP}, got {self.discarded}")
        # Board card 1 is dealt before the first decision and card 2 before the
        # last, so nobody ever acts on an empty or a three-card board.
        if not 1 <= len(self.board) <= sum(BOARD_STREETS):
            raise ValueError(f"the board is 1 or 2 cards while anyone acts: {self.board}")
        if len(self.draws) > 2:
            raise ValueError(f"two players draw once each, got {self.draws}")
        # Canonical form is what makes two suit-equivalent positions ONE key.
        # `MiniState.infoset()` has already applied it, and this is not the same
        # check twice: `InfoSet` is public, a solver's table builds keys
        # directly, and a hand-built key in physical suits would hash as a
        # perfectly ordinary ledger nobody ever reaches. The relabelling search
        # is memoised, so asking again costs a dict lookup.
        if canonical_picture(self.hole, self.discarded, self.board) != (
            self.hole,
            self.discarded,
            self.board,
        ):
            raise ValueError(
                f"{self} is not in canonical form; build infosets with MiniState.infoset()"
            )
        if self.player != self._actor():
            raise ValueError(f"{self} says P{self.player} acts, but P{self._actor()} does")
        # A player's own draw count is public, so the signal and the discards
        # are two views of one fact and must agree.
        if len(self.draws) > self.player:
            if self.draws[self.player].count != len(self.discarded):
                raise ValueError(f"{self} threw {self.discarded}, signalled {self.draws}")
        elif self.discarded:
            raise ValueError(f"{self} holds discards from a draw it has not made yet")

    def _actor(self) -> int:
        """Who the position says is to act: the drawer, or the next to bet."""
        if self.is_draw_decision():
            return len(self.draws)
        return len(self.betting[-1]) % 2

    def is_draw_decision(self) -> bool:
        """True when this ledger chooses a discard rather than a bet.

        The draw sits between the rounds, so it is the spot where round 1 has
        closed and the second board card has not come: one betting line, both
        draws not yet in.
        """
        return (
            len(self.betting) == 1
            and len(self.board) == 1
            and _is_closed(self.betting[0], chip_state(self.betting, self.settings).behind)
            and len(self.draws) < 2
        )

    @property
    def round_index(self) -> int:
        """0 before the second board card, 1 after it."""
        return len(self.betting) - 1

    def legal_actions(self) -> tuple[Action, ...]:
        """This ledger's width and its column order, in one tuple."""
        if self.is_draw_decision():
            return DRAW_ACTIONS
        return betting_legal_actions(self.betting, self.settings)

    def __str__(self) -> str:
        # "2c 3c 6d|4c:xp" is a hole and a board card with a bet to call;
        # "/2c|t2" adds the discards and the public draw counts.
        parts = [hand_symbol(self.hole)]
        if self.discarded:
            parts.append("/" + hand_symbol(self.discarded))
        parts.append("|" + hand_symbol(self.board))
        if self.draws:
            parts.append("|" + "".join(f"t{signal.count}" for signal in self.draws))
        parts.append(":" + "|".join(line_symbol(line) for line in self.betting))
        return "".join(parts)

# ---------------------------------------------------------------------------
# Game state
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class MiniState:
    """One node of the game tree: both holes, the discards, the board, the betting.

    Constructed with the private deal already done, as in rung 2 — the deal is
    the root chance event and there are 100,100 of them, so a solver samples it
    (`random_deal`) or enumerates it outside the state machine rather than
    reading 100,100 outcomes off one node.

    Everything else the rules do is inside here. The fields are exactly the
    history: `discards[p]` is what player p threw, `draws` is the public record
    of the draws *decided* so far, and `betting` holds one line per round begun.
    A hole shorter than three cards is a draw awaiting its replacements, and
    that is what makes the deck's turn action-dependent.

    Immutable, so `apply` and `apply_chance` return new states and a recursive
    walker never has to undo a move. Constructing a state validates that it is a
    position the rules can produce, because a silently-accepted impossible one
    becomes a ledger entry or a payoff that no traceback ever points at.

    `settings` is the game the hand is played in: its ante and stack decide
    what is legal here, whether the round has closed, and what the hand pays.
    It is handed to every state that follows from this one, which is how a
    tree walk plays the right game without being told which: it only ever
    asks the state. Keyword-only and required, so a state cannot be built
    for no game in particular.
    """

    holes: tuple[tuple[Card, ...], tuple[Card, ...]]
    discards: tuple[tuple[Card, ...], tuple[Card, ...]] = ((), ())
    board: tuple[Card, ...] = ()
    draws: tuple[DrawSignal, ...] = ()
    betting: tuple[tuple[Action, ...], ...] = ()
    settings: GameSettings = field(kw_only=True)

    def __post_init__(self) -> None:
        # Cards, then betting, then the draw — each stage may lean on the one
        # before it, and the draw's rules are stated against a betting history
        # already known to be legal.
        self._validate_cards()
        self._validate_betting()
        self._validate_draw()

    # -- validation ---------------------------------------------------------

    def _validate_cards(self) -> None:
        """One deck, dealt once: every card accounted for and nothing dealt twice."""
        if len(self.holes) != 2 or len(self.discards) != 2:
            raise ValueError("a heads-up state holds two holes and two discard piles")
        dealt = [card for group in self._piles for card in group]
        # A raw `(0, 1)` tuple hashes and compares equal to `Card(0, 1)`, so it
        # would pass every check below and then fail in `hands.py`, which reads
        # `.rank` — a showdown crash far from the mistake.
        if not all(isinstance(card, Card) for card in dealt):
            raise ValueError(f"every card must be a Card member, got {dealt}")
        # The same card in two places is the bug this whole rung has to not
        # have: a discard silently redealt, or a board card also in a hand,
        # pays out a showdown that could never happen.
        if len(set(dealt)) != len(dealt):
            raise ValueError(f"the same card was dealt twice: {hand_symbol(tuple(dealt))}")
        if any(card not in _DECK_SET for card in dealt):
            raise ValueError(f"a card is not in the deck: {hand_symbol(tuple(dealt))}")
        if len(self.board) > sum(BOARD_STREETS):
            most = sum(BOARD_STREETS)
            raise ValueError(f"the board is {most} cards at most, got {self.board}")
        piles = zip(self.holes, self.discards, strict=True)
        for player, (hole, discarded) in enumerate(piles):
            if len(discarded) > THROW_CAP:
                raise ValueError(f"P{player} threw {len(discarded)}, cap is {THROW_CAP}")
            # Three cards normally, and one or two only while the deck owes
            # replacements — a hole of none is not a position, and a hole of
            # four is a deal that never happened.
            if not HOLE_CARDS - THROW_CAP <= len(hole) <= HOLE_CARDS:
                raise ValueError(f"P{player} holds {len(hole)} cards, which no rule makes")

    def _validate_draw(self) -> None:
        """The draws, the discards and the short hole are three views of one fact."""
        if len(self.draws) > 2:
            raise ValueError(f"two players draw once each, got {self.draws}")
        if self.draws and not self._round_one_closed:
            raise ValueError("the draw comes after round 1 closes")
        # P0 draws first, so `draws[p]` is P0's signal and P1 has drawn only
        # once both are in. A pile of discards without the matching signal, or
        # a signal whose count disagrees with the pile, is a history where the
        # public record and the private one have come apart.
        for player, discarded in enumerate(self.discards):
            drawn = len(self.draws) > player
            if not drawn and discarded:
                raise ValueError(f"P{player} has discards but has not drawn")
            if drawn and self.draws[player].count != len(discarded):
                signal = self.draws[player]
                raise ValueError(f"P{player} threw {len(discarded)}, signalled {signal}")
        # The draw is sequential and its replacements arrive in the very next
        # node, so at most one hole is ever mid-draw.
        short = [player for player, hole in enumerate(self.holes) if len(hole) < HOLE_CARDS]
        if len(short) > 1:
            raise ValueError("only one draw is ever awaiting replacements")
        if short and len(self.draws) != short[0] + 1:
            raise ValueError(f"P{short[0]}'s hole is short but it is not their draw")

    def _validate_betting(self) -> None:
        """Replay the betting once, checking each action against the rule that allowed it.

        No list of reachable lines to fall out of date: an action is legal iff
        `_legal_betting` offered it at that point, which is the same authority
        `legal_actions()` answers with.
        """
        if len(self.betting) > N_ROUNDS:
            raise ValueError(f"a hand has {N_ROUNDS} rounds, got {len(self.betting)}")
        if bool(self.board) != bool(self.betting):
            raise ValueError("round 1 opens exactly when the first board card is dealt")
        if (len(self.board) == sum(BOARD_STREETS)) != (len(self.betting) == N_ROUNDS):
            raise ValueError("round 2 opens exactly when the second board card is dealt")
        for line in self.betting:
            # `Action` is an IntEnum, so a raw 1 compares equal to CHECK_CALL
            # and would pass the legality check inside the replay — then fail
            # the `is Action.FOLD` identity test in `returns`, scoring a fold as
            # a showdown. Reject the ints first.
            if not all(isinstance(action, Action) for action in line):
                raise ValueError(f"betting must hold Action members, got {line}")
        _replay(self.betting, self.settings, validate=True)
        if len(self.betting) == N_ROUNDS:
            if not self._round_one_closed:
                raise ValueError("round 1 must close before round 2 opens")
            if len(self.draws) != 2 or any(len(hole) < HOLE_CARDS for hole in self.holes):
                raise ValueError("both draws finish before the second board card")

    # -- which of the three kinds of node this is ---------------------------

    @property
    def _piles(self) -> tuple[tuple[Card, ...], ...]:
        """Every card this position accounts for: both holes, both discard piles, the board.

        The five groups are what "already dealt" means, and both the duplicate
        check and `remaining_deck()` are statements about exactly this list —
        so a sixth group added later cannot be forgotten by one of them.
        """
        return (*self.holes, *self.discards, self.board)

    @property
    def _line(self) -> tuple[Action, ...]:
        """The betting inside the round now in progress."""
        return self.betting[-1]

    @property
    def _round_one_closed(self) -> bool:
        """True once round 1's stakes are level — the gate the draw sits behind."""
        if not self.betting:
            return False
        first = self.betting[0]
        return not _is_fold(first) and _is_closed(
            first, chip_state((first,), self.settings).behind
        )

    @property
    def _pending_draw(self) -> int | None:
        """The player whose thrown cards have not been replaced yet, if any."""
        for player, hole in enumerate(self.holes):
            if len(hole) < HOLE_CARDS:
                return player
        return None

    @property
    def round_index(self) -> int:
        """0 before the second board card, 1 after it."""
        return max(len(self.betting) - 1, 0)

    @property
    def kind(self) -> NodeKind:
        """Decision, chance, or terminal — read off the cards and the lines.

        In order: the deck opens the hand; a fold ends it wherever it happens; a
        round still open is somebody's decision; a closed round 1 hands over to
        the draw, and the draw to the deck; a closed round 2 is the showdown.
        """
        if not self.board:
            return NodeKind.CHANCE
        if _is_fold(self._line):
            return NodeKind.TERMINAL
        if not _is_closed(self._line, chip_state(self.betting, self.settings).behind):
            return NodeKind.DECISION
        if self.round_index == N_ROUNDS - 1:
            return NodeKind.TERMINAL
        if self._pending_draw is not None:
            return NodeKind.CHANCE
        return NodeKind.DECISION if len(self.draws) < 2 else NodeKind.CHANCE

    def is_terminal(self) -> bool:
        """True once a fold or a showdown has decided the hand."""
        return self.kind is NodeKind.TERMINAL

    def is_chance_node(self) -> bool:
        """True when the deck owes a board card or a set of replacements."""
        return self.kind is NodeKind.CHANCE

    def is_draw_decision(self) -> bool:
        """True when the player to act chooses a discard rather than a bet."""
        if self.kind is not NodeKind.DECISION:
            return False
        return self._round_one_closed and len(self.draws) < 2

    def _require(self, kind: NodeKind) -> None:
        """Refuse an accessor that does not belong to this node's kind."""
        if self.kind is not kind:
            raise ValueError(
                f"this is a {self.kind} node, not a {kind} node; {_WHO_ACTS[self.kind]}"
            )

    # -- chance -------------------------------------------------------------

    def remaining_deck(self) -> tuple[Card, ...]:
        """The cards nobody can be dealt: the deck minus everything already out.

        Derived, never counted down from 15, and that is a correctness rule
        rather than a style: a thrown card is gone from the stub too, and only
        its owner knows which card it was. A hard-coded count would eventually
        redeal somebody's discard.
        """
        seen = {card for group in self._piles for card in group}
        return tuple(card for card in DECK if card not in seen)

    def chance_outcomes(self) -> tuple[tuple[tuple[Card, ...], float], ...]:
        """Every set of cards the deck could produce here, with its probability.

        One signature for both of the deck's jobs: a board card is a set of one,
        and a draw of `k` is a set of `k` dealt in a single node — the order they
        arrive in is not part of the position, so the outcomes are combinations
        and each is equally likely.
        """
        self._require(NodeKind.CHANCE)
        stub = self.remaining_deck()
        pending = self._pending_draw
        size = 1 if pending is None else HOLE_CARDS - len(self.holes[pending])
        outcomes = tuple(combinations(stub, size))
        return tuple((cards, 1.0 / len(outcomes)) for cards in outcomes)

    def apply_chance(self, cards: tuple[Card, ...]) -> MiniState:
        """The state after the deck produces `cards` — a board card or replacements.

        Which of the two is read off the position, not passed in: a short hole
        means the cards are that player's replacements, otherwise they are the
        next board card, and a board card opens the betting round behind it.
        """
        self._require(NodeKind.CHANCE)
        pending = self._pending_draw
        if pending is not None:
            holes = list(self.holes)
            holes[pending] = tuple(sorted(holes[pending] + tuple(cards)))
            return MiniState(
                holes=(holes[0], holes[1]),
                discards=self.discards,
                board=self.board,
                draws=self.draws,
                betting=self.betting,
                settings=self.settings,
            )
        return MiniState(
            holes=self.holes,
            discards=self.discards,
            board=self.board + tuple(cards),
            draws=self.draws,
            betting=(*self.betting, ()),
            settings=self.settings,
        )

    # -- decisions ----------------------------------------------------------

    @property
    def current_player(self) -> int:
        """Whose turn it is. P0 opens every betting round and draws first."""
        self._require(NodeKind.DECISION)
        if self.is_draw_decision():
            return len(self.draws)
        return len(self._line) % 2

    def legal_actions(self) -> tuple[Action, ...]:
        """What the player to act may do, in the fixed order ledgers index by."""
        self._require(NodeKind.DECISION)
        if self.is_draw_decision():
            return DRAW_ACTIONS
        return betting_legal_actions(self.betting, self.settings)

    def apply(self, action: Action) -> MiniState:
        """The state after the player to act takes `action`.

        A throw removes the masked cards from the actor's hole and records the
        public count, leaving the hole short — so the very next node is the deck
        dealing exactly that many replacements. Standing pat records a count of
        zero and produces no chance node at all, which is the action-dependent
        chance branch this rung exists to model.
        """
        self._require(NodeKind.DECISION)
        if action not in self.legal_actions():
            raise ValueError(f"{action!r} is not legal here: {self.legal_actions()}")
        player = self.current_player
        if not self.is_draw_decision():
            line = self._line + (action,)
            return MiniState(
                holes=self.holes,
                discards=self.discards,
                board=self.board,
                draws=self.draws,
                betting=self.betting[:-1] + (line,),
                settings=self.settings,
            )
        mask = DISCARD_MASK[action]
        ordered = draw_order(
            hole=self.holes[player], discarded=self.discards[player], board=self.board
        )
        thrown = tuple(card for index, card in enumerate(ordered) if mask >> index & 1)
        holes, discards = list(self.holes), list(self.discards)
        holes[player] = tuple(card for card in holes[player] if card not in thrown)
        discards[player] = tuple(sorted(discards[player] + thrown))
        return MiniState(
            holes=(holes[0], holes[1]),
            discards=(discards[0], discards[1]),
            board=self.board,
            draws=(*self.draws, DrawSignal(len(thrown))),
            betting=self.betting,
            settings=self.settings,
        )

    def infoset(self) -> InfoSet:
        """What the player to act can see, with the suits relabelled to canonical form.

        The cards this player can see go through `canonical_picture` in one
        call, so the relabelling that hides which physical suit is which cannot
        forget how they relate, and the board keeps the order it was dealt in.
        The opponent's hole and discards are not passed in at all.
        """
        self._require(NodeKind.DECISION)
        player = self.current_player
        hole, discarded, board = canonical_picture(
            self.holes[player], self.discards[player], self.board
        )
        return InfoSet(
            player=player,
            hole=hole,
            discarded=discarded,
            board=board,
            draws=self.draws,
            betting=self.betting,
            settings=self.settings,
        )

    # -- payoffs ------------------------------------------------------------

    def contributions(self) -> tuple[int, int]:
        """Chips (P0, P1) have put in across the whole hand, ante included."""
        return chip_state(self.betting, self.settings).committed

    def returns(self) -> tuple[float, float]:
        """Net chips to (P0, P1). Sums to zero. Half the pot rides on each hand.

        A fold hands the folder's own stake over and returns the rest, so it
        costs what they had matched rather than a flat ante. A showdown pays
        each half on its own comparison — the inner half on the three cards
        held, the outer on the best two of them with both board cards — so the
        four outcomes are a scoop, a half each, and either quarter-split in
        between. Returns are net of each player's own contributions, which is
        what makes them sum to zero.
        """
        self._require(NodeKind.TERMINAL)
        chips = chip_state(self.betting, self.settings)
        if _is_fold(self._line):
            loser = (len(self._line) - 1) % 2
            return _chips(winner=1 - loser, stake=chips.committed[loser])
        # Only a matched call or a shared all-in reaches a showdown, so the
        # stakes are level and the pot is twice either contribution.
        if chips.committed[0] != chips.committed[1]:
            raise AssertionError(f"showdown with unmatched stakes {chips.committed}")
        shares = pot_shares(self.holes, self.board)
        return (
            shares[0] * chips.pot - chips.committed[0],
            shares[1] * chips.pot - chips.committed[1],
        )

# ---------------------------------------------------------------------------
# What a tree walker calls
# ---------------------------------------------------------------------------

def legal_actions_for(state: MiniState) -> tuple[Action, ...]:
    """What may be done at `state` — betting actions, or all four throws.

    The free function the rest of the package calls, so a walker never has to
    know whether it is looking at a bet or a draw.
    """
    return state.legal_actions()

# ---------------------------------------------------------------------------
# The root chance event
# ---------------------------------------------------------------------------

def random_deal(rng: np.random.Generator, settings: GameSettings) -> MiniState:
    """Deal three cards to each player of `settings`'s game, uniformly over all 100,100 deals.

    The private deal is the root chance event and it is the one the state
    machine does not model as a node: there are too many outcomes to read off a
    single `chance_outcomes()`, and rung 2 set the precedent of handing the deal
    in. Sampling it is exactly what external-sampling MCCFR wants. The cards
    drawn do not depend on the settings (one permutation of the deck, whatever
    the stack), so two games dealt from one stream are dealt the same hands.
    """
    order = rng.permutation(len(DECK))
    dealt = [DECK[index] for index in order[: 2 * HOLE_CARDS]]
    return MiniState(
        holes=(tuple(sorted(dealt[:HOLE_CARDS])), tuple(sorted(dealt[HOLE_CARDS:]))),
        settings=settings,
    )

@dataclass(frozen=True, slots=True)
class Dealer:
    """`random_deal` for one game: the one-argument root sampler a solve is handed.

    `Dealer(settings)(rng)` is a fresh hand of `settings`'s game. A walk takes
    its root from `deal(rng)` and never learns which game it is in, so this
    is where the game enters a run, and `settings` is kept readable so that
    the run can allocate that game's table and refuse a table of another.
    A frozen value of a module-level class, so it reaches a spawned worker by
    pickle with its settings, and two dealers of one game are equal.
    """

    settings: GameSettings

    def __call__(self, rng: np.random.Generator) -> MiniState:
        return random_deal(rng, self.settings)
