"""Which mini-drawmaha is being played: the ante and the stack, as one value.

The cards, the draw and the split pot are the same in every game this rung
can play. What varies is the money, and until this module existed the money
was two constants in `game.py`, so the rules, the public tree, the table's
layout, the grader's payoffs and every cache built from them could describe
exactly one game. `GameSettings` is those numbers as a value that is handed
in, and three things carry it so that nothing has to guess:

* **a state** (`MiniState.settings`), because `legal_actions()`, `apply()`
  and `returns()` replay the betting against the stack. A tree walk only ever
  talks to the state it was dealt, so the walk needs no argument of its own
  and stays the same code Leduc runs through.
* **a key** (`InfoSet.settings`), because two games can share a betting line.
  "Bet, call" exists at every stack, so without the settings in the key a
  strategy solved for one game would look up cleanly in another's table and
  be graded against the wrong payoffs without an error.
* **every function built from the public tree**, as a required argument,
  which is also what keys its cache: `public_tree(settings)`,
  `layout(settings)`, the grader's tree. Nothing inside `rules/`, the solver
  or the grader falls back to a default game; only an entry point names one.

**Chips are whole numbers.** Results are in chips: at the 26-chip game's
ante of 1 a chip is an ante, and a game with another ante reports in its own
chips, not in antes.

**Fields are ints on purpose.** A key's hash includes its settings, and
Python salts the hash of a `str` per process, so a string field here would
make the same key hash differently from one run to the next and between a
parent and its workers. No lookup crosses a process by hash today (the
whole-game index reads a key's fields and never hashes it), but a set of
keys iterates in hash order and the grader's tests derive a strategy from
`hash(key)`; ints keep both the same in every run. `test_settings.py` holds
it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class GameSettings:
    """The money of one mini-drawmaha game: chips anted, chips each seat starts with.

    `ante` and `stack` are whole chips, the stack counted before the ante
    comes out of it, so `stack - ante` is what a seat has behind when the
    first board card is dealt. The stack is what ends a raise war (there is no
    raise cap), so moving it changes the betting tree and not just the pots:
    at 26 a pot-sized bet, raise and shove fit; at 8 only a bet and a shove.

    Frozen and hashable: it is a field of every state and key and the cache
    key of every function built from the public tree. Refuses a stack that
    leaves nothing behind the ante, which would be a game with no decision in
    it and a table with no rows.
    """

    ante: int
    stack: int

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

    def __str__(self) -> str:
        # How an error names a game: "ante 1, stack 26".
        return f"ante {self.ante}, stack {self.stack}"

    def record(self) -> tuple[int, int]:
        """The settings as the plain ints a checkpoint stores: `(ante, stack)`, in chips.

        A flat `.npz` holds arrays and no objects, so a run writes this tuple
        as its `settings` entry and `recorded` reads it back.
        """
        return (self.ante, self.stack)

# The game rungs 3 and 4 were built on and every committed result was solved
# at: ante 1, 26-chip stacks, pot-sized bets. From the 2-chip ante pot a raise
# war commits 2 -> 8 -> 26, and 25 behind truncates the third to an all-in
# (see `game.py`). An entry point names this constant; nothing under `rules/`,
# the solver or the grader may, and `test_settings.py` checks that they do not.
POT_LIMIT_26 = GameSettings(ante=1, stack=26)

def recorded(record: Iterable[int] | None) -> GameSettings:
    """The game a saved file was written for, from its `settings` entry or the lack of one.

    `record` is the `(ante, stack)` a file stores, or None for a file with no
    such entry. Every file written before settings existed was the 26-chip
    game, because there was no other, so None reads as `POT_LIMIT_26`: the
    one rule that keeps every existing checkpoint loadable, kept here beside
    the constant so that no loader has to name a game itself. A loader
    compares the answer with the game it was asked to continue and refuses
    a mismatch, which would otherwise pour one game's regrets into another's
    table wherever the two happen to have the same shape.
    """
    if record is None:
        return POT_LIMIT_26
    ante, stack = (int(value) for value in record)
    return GameSettings(ante=ante, stack=stack)
