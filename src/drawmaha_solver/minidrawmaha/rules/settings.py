"""Which mini-drawmaha is being played: the ante, the stack and every bet size, as one value.

The cards, the draw and the split pot are the same in every game this rung
can play. What varies is the money, and until this module existed the money
was two constants and one sizing rule in `game.py`, so the rules, the public
tree, the table's layout, the grader's payoffs and every cache built from
them could describe exactly one game. `GameSettings` is those numbers as a
value that is handed in, and three things carry it so that nothing has to
guess:

* **a state** (`MiniState.settings`), because `legal_actions()`, `apply()`
  and `returns()` replay the betting against the stack and the sizes. A tree
  walk only ever talks to the state it was dealt, so the walk needs no
  argument of its own and stays the same code Leduc runs through.
* **a key** (`InfoSet.settings`), because two games can share a betting line.
  "Bet, call" exists at every stack and every size, so without the settings
  in the key a strategy solved for one game would look up cleanly in
  another's table and be graded against the wrong payoffs without an error.
* **every function built from the public tree**, as a required argument,
  which is also what keys its cache: `public_tree(settings)`,
  `layout(settings)`, the grader's tree. Nothing inside `rules/`, the solver
  or the grader falls back to a default game; only an entry point names one.

**The sizes (Alec, 2026-12-30).** Each seat has its own bet size and its own
raise size, and each may differ between the round before the draw and the
round after it: eight numbers, `sizes[seat][round]`, each a whole percent of
the pot from 10 to 100. A bet is that share of the pot. A raise is that
share of the pot as it would stand after calling, put in on top of the call,
and never less than the bet or raise it answers (the usual minimum raise)
unless it is all-in. Re-raises go on until somebody is all-in; there is no
cap. `game._bet_size` is the rule itself.

**Chips are whole numbers, and the ante sets how fine they are.** Every
amount is rounded to the nearest chip, half up, and a bet is at least one
chip. A chip is whatever the ante makes it: at an ante of 1 a chip is an
ante, which is too coarse for a 10% bet (0.2 of the 2-chip pot). So a sized
game counts in fifths of an ante (`fifths`: ante 5), where that bet is
exactly one chip. Results come out in the game's own chips; `antes(chips)`
converts.

**Every leaf is an int on purpose.** A key's hash includes its settings, and
Python salts the hash of a `str` per process, so a string anywhere here
would make the same key hash differently from one run to the next and
between a parent and its workers. No lookup crosses a process by hash today
(the whole-game index reads a key's fields and never hashes it), but a set
of keys iterates in hash order and the grader's tests derive a strategy
from `hash(key)`; ints keep both the same in every run. `test_settings.py`
holds it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

# The smallest and largest share of the pot a bet or raise may be, in percent.
# 100 is the pot, the most pot-limit allows; 10 is the floor Alec set.
MIN_PERCENT, MAX_PERCENT = 10, 100

# Chips to the ante in a sized game: bets land on 0.2 of an ante, so that 10%
# of the two-ante opening pot is one whole chip (Alec, 2026-12-30).
CHIPS_PER_ANTE = 5

@dataclass(frozen=True, slots=True)
class Sizes:
    """One seat's two sizes in one betting round: what it bets, and what it raises.

    Both are whole percents of the pot, 10 to 100. `bet_percent` is used when
    nothing is owed; `raise_percent` when facing a bet, and it is measured
    against the pot after the call (so 100 is the standard pot-limit raise).

    `small_bet_percent` is an optional second, smaller bet: 0 means there is
    none, and otherwise the seat may open for either share (`Action.POT` puts
    in `bet_percent`, `Action.SMALL_BET` this one). It must be under
    `bet_percent`, so each action always means the same one of the two.
    There is never a second raise size. 0 rather than None keeps every leaf
    of the settings an int (see the module docstring).

    `mid_bet_percent` is an optional third bet between those two
    (`Action.MID_BET`): 0 means there is none, and otherwise it is strictly
    over `small_bet_percent` and strictly under `bet_percent`. It needs a
    small bet, so a seat with two sizes is spelled one way only and is the
    same value, and the same keys, it was before the third existed. Three
    is the most: there is no fourth field and no list of sizes.
    """

    bet_percent: int
    raise_percent: int
    small_bet_percent: int = 0
    mid_bet_percent: int = 0

    def __post_init__(self) -> None:
        for name in ("bet_percent", "raise_percent"):
            value = getattr(self, name)
            # A float percent would round differently from one platform's
            # arithmetic to another's; a bool is an int to Python.
            if type(value) is not int:
                raise TypeError(f"{name} must be an int, got {value!r}")
            if not MIN_PERCENT <= value <= MAX_PERCENT:
                raise ValueError(
                    f"{name} must be {MIN_PERCENT} to {MAX_PERCENT} percent of the pot, got {value}"
                )
        small = self.small_bet_percent
        if type(small) is not int:
            raise TypeError(f"small_bet_percent must be an int, got {small!r}")
        if small != 0 and not MIN_PERCENT <= small < self.bet_percent:
            raise ValueError(
                f"small_bet_percent must be 0 (none) or {MIN_PERCENT} up to under the "
                f"{self.bet_percent} percent bet, got {small}"
            )
        mid = self.mid_bet_percent
        if type(mid) is not int:
            raise TypeError(f"mid_bet_percent must be an int, got {mid!r}")
        if mid != 0 and not 0 < small < mid < self.bet_percent:
            raise ValueError(
                f"mid_bet_percent must be 0 (none) or between a small bet and the "
                f"{self.bet_percent} percent bet, got {mid} with a small bet of {small}"
            )

    def __str__(self) -> str:
        smaller = "".join(f"{percent} or " for percent in (self.small_bet_percent, self.mid_bet_percent) if percent)
        return f"{smaller}{self.bet_percent}/{self.raise_percent}"

# The pot for a bet and the pot for a raise: the one size of the 26-chip game.
POT = Sizes(bet_percent=MAX_PERCENT, raise_percent=MAX_PERCENT)

# `sizes[seat][round]`: two seats, each with the round before the draw and the round after it.
SeatSizes = tuple[Sizes, Sizes]

@dataclass(frozen=True, slots=True)
class GameSettings:
    """The money of one mini-drawmaha game: the ante, the stack, and each seat's sizes in each round.

    `ante` and `stack` are whole chips, the stack counted before the ante
    comes out of it, so `stack - ante` is what a seat has behind when the
    first board card is dealt. `sizes[seat][round]` is that seat's `Sizes`
    in round 0 (before the draw) or round 1 (after it). The stack is what
    ends a raise war (there is no raise cap), so the stack and the sizes
    both change the betting tree and not just the pots: at 26 chips and the
    pot a bet, a raise and a shove fit (141 decision points); at half the pot
    for every bet and raise the same stack holds 317.

    Frozen and hashable: it is a field of every state and key and the cache
    key of every function built from the public tree. Refuses a stack that
    leaves nothing behind the ante, which would be a game with no decision in
    it and a table with no rows, and sizes that are not two seats of two
    rounds. No field has a default: a game is spelled out, or built by
    `pot_limit` or `fifths`.
    """

    ante: int
    stack: int
    sizes: tuple[SeatSizes, SeatSizes]

    def __post_init__(self) -> None:
        for name in ("ante", "stack"):
            value = getattr(self, name)
            # `True` is an int to Python and would hash like 1; a float stack
            # would make every pot a float and break the integer chip replay.
            if type(value) is not int:
                raise TypeError(f"{name} must be an int, got {value!r}")
        if self.ante < 1:
            raise ValueError(f"the ante must be at least 1 chip, got {self.ante}")
        if self.stack <= self.ante:
            raise ValueError(
                f"a stack of {self.stack} leaves nothing behind an ante of {self.ante}"
            )
        # Tuples, not lists, so the settings stay hashable; and exactly two
        # seats of two rounds, since `sizes[seat][round]` is indexed blind in
        # the replay and a short tuple would fail there, far from the mistake.
        shaped = (
            type(self.sizes) is tuple
            and len(self.sizes) == 2
            and all(type(seat) is tuple and len(seat) == 2 for seat in self.sizes)
        )
        if not shaped or not all(type(size) is Sizes for seat in self.sizes for size in seat):
            raise TypeError(
                f"sizes must be two seats, each a pair of Sizes (before the draw, after it), got {self.sizes!r}"
            )

    @classmethod
    def pot_limit(cls, *, ante: int, stack: int) -> GameSettings:
        """The game where every bet and raise is the pot, at this ante and stack.

        The 26-chip game is `pot_limit(ante=1, stack=26)`; the tests' other
        stacks are built the same way, so that a game which differs from it
        only in its money says so in one line.
        """
        return cls(ante=ante, stack=stack, sizes=((POT, POT), (POT, POT)))

    @classmethod
    def fifths(cls, *, stack_antes: int, sizes: tuple[SeatSizes, SeatSizes]) -> GameSettings:
        """A sized game counted in fifths of an ante: `stack_antes` antes deep, with these sizes.

        The ante is `CHIPS_PER_ANTE` chips and the stack that many times
        `stack_antes`, so every amount lands on 0.2 of an ante. This is the
        grid sized games are played on; `pot_limit` at an ante of 1 is too
        coarse for a small bet, which would round up to half the pot.
        """
        return cls(ante=CHIPS_PER_ANTE, stack=CHIPS_PER_ANTE * stack_antes, sizes=sizes)

    def antes(self, chips: float) -> float:
        """An amount in this game's chips, in antes: what a result is reported in across games.

        A value or an exploitability comes out of the rules in chips, and a
        chip is a fifth of an ante in one game and a whole ante in another;
        dividing by the ante puts two games on one scale.
        """
        return chips / self.ante

    def __str__(self) -> str:
        # How an error names a game: "ante 1, stack 26" when every size is the
        # pot, and the eight sizes after it when any is not.
        money = f"ante {self.ante}, stack {self.stack}"
        if all(size == POT for seat in self.sizes for size in seat):
            return money
        seats = ", ".join(
            f"seat {seat}: {before} then {after}" for seat, (before, after) in enumerate(self.sizes)
        )
        return f"{money}, bet/raise % {seats}"

    def record(self) -> tuple[int, ...]:
        """The settings as the plain ints a checkpoint stores: ten, fourteen with a second bet size, eighteen with a third.

        `(ante, stack)` in chips, then each seat's bet and raise percent
        before the draw and after it, seat 0 first. A flat `.npz` holds
        arrays and no objects, so a run writes this tuple as its `settings`
        entry and `recorded` reads it back. The four small bets follow, in
        the same seat and round order, only when some seat has one, so a game
        without a menu writes the ten ints it always did. The four mid bets
        follow those, in the same order again, only when some seat has one,
        so a game with two sizes writes the fourteen it always did.
        """
        small = tuple(size.small_bet_percent for seat in self.sizes for size in seat)
        mid = tuple(size.mid_bet_percent for seat in self.sizes for size in seat)
        return (
            self.ante,
            self.stack,
            *(percent for seat in self.sizes for size in seat for percent in (size.bet_percent, size.raise_percent)),
            *(small if any(small) else ()),
            *(mid if any(mid) else ()),
        )

# The game rungs 3 and 4 were built on and every committed result was solved
# at: ante 1, 26-chip stacks, pot-sized bets. From the 2-chip ante pot a raise
# war commits 2 -> 8 -> 26, and 25 behind truncates the third to an all-in
# (see `game.py`). An entry point names this constant; nothing under `rules/`,
# the solver or the grader may, and `test_settings.py` checks that they do not.
POT_LIMIT_26 = GameSettings.pot_limit(ante=1, stack=26)

def recorded(record: Iterable[int] | None) -> GameSettings:
    """The game a saved file was written for, from its `settings` entry or the lack of one.

    `record` is the ten, fourteen or eighteen ints a file stores (`GameSettings.record`), or None
    for a file with no such entry. Every file written before settings existed
    was the 26-chip game, because there was no other, so None reads as
    `POT_LIMIT_26`: the one rule that keeps every existing checkpoint
    loadable, kept here beside the constant so that no loader has to name a
    game itself. A loader compares the answer with the game it was asked to
    continue and refuses a mismatch, which would otherwise pour one game's
    regrets into another's table wherever the two happen to have the same
    shape. Any other length is not a record this code wrote, and is refused.
    """
    if record is None:
        return POT_LIMIT_26
    values = [int(value) for value in record]
    if len(values) not in (10, 14, 18):
        raise ValueError(
            "a settings record is ten ints (ante, stack, eight sizes), fourteen with "
            f"four small bets, or eighteen with four mid bets after those, got {len(values)}"
        )
    ante, stack, percents = values[0], values[1], values[2:10]
    small, mid = values[10:14] or [0] * 4, values[14:] or [0] * 4
    pairs = [
        Sizes(bet_percent=bet, raise_percent=lift, small_bet_percent=less, mid_bet_percent=between)
        for bet, lift, less, between in zip(percents[::2], percents[1::2], small, mid, strict=True)
    ]
    return GameSettings(ante=ante, stack=stack, sizes=((pairs[0], pairs[1]), (pairs[2], pairs[3])))
