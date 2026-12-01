"""The table learner: LCFR's running bank over the memory, for the race's table tier.

The targeted-sampling race (`docs/notes/targeting-preregistration.md`)
screens its arms on a cheap tier first: the loop as it is, walks, memories
and boost included, with no network, so that only the sampling differs
between arms. `train.OracleLearner` is that learner in the tests — its model
IS the memory and its `write` re-sums every row ever offered, which is what
makes it the bit-for-bit pin against rung 3's LCFR. It is the wrong tool for
a 200-iteration run: the re-sum costs 0.68 µs a row, 23 s at the 34M rows a
seat has offered by t = 200 (measured 2026-12-01), about 2.3 h of writes
over such a run, and its model saved every iteration is the memory again,
1 GB a copy. This learner keeps LCFR's own running total instead,

    R[I, a] += t · weight · target[a]        for each row offered this fit

so an iteration costs what it offered, and its model is the regret array,
200 MB, saved at the marks and the resume only (`run_deep(keep_nets=False)`).

**Why it equals the oracle only while nothing is evicted.** The reservoir
appends offers in order until it is full, so the rows a fit sees beyond the
count it banked last time are exactly this phase's offers, and banking them
once gives LCFR's total in another summation order (equal to the oracle to
float rounding, which a test pins). Once the memory is full, Algorithm R
overwrites resident rows at random positions: the appended-rows view is
then wrong twice over, rows it banked have gone and rows it has not banked
sit at old positions. So `fit` refuses, by name, a memory whose size has
reached the capacity it was built with. The race never gets there (seat 0
offers about 172,000 rows an iteration, 34.4M to t = 200, against 50M), and
the refusal is what says so in a run that did.

**Why `fit` reads its previous model from the last `write`.** `Learner.fit`
takes the memory and a seed `(seed, t, seat)` and nothing else; the loop
calls `write(table, models)` before every fit of every phase, a resumed run
included (the first write carries the loaded models). So the models `write`
last saw are the two seats' current totals, and `fit` continues the one at
`seed[2]`'s seat. A fit before any write is refused: a bank with no total to
continue is a bug in the caller, not an empty start. A model also keeps the
(row, t) of the last row it banked, and a fit whose memory holds anything
else at that position is refused: the O(1) check that a total continues
the memory it was banked from, since `save_run` and `load_run` keep a
mark's models and memories together and only a hand-mixed directory, or a
direct caller, could pair them otherwise.

The learner knows nothing of the targeted-sampling boost: a boosted row
arrives like any other, with its weight in the column, and banks
t · weight · target as `OracleLearner` and the refit do.
"""

from __future__ import annotations

import numbers
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from drawmaha_solver.deepcfr.reservoir import TARGET_WIDTH
from drawmaha_solver.deepcfr.train import Fitted
from drawmaha_solver.minidrawmaha.solver.lockstep import _columns
from drawmaha_solver.minidrawmaha.solver.packed_table import PackedTable

# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class TableModel:
    """One seat's running LCFR total, and how far into its memory it has banked.

    `regret` is float64 over every regret slot of the whole-game table (the
    other seat's slots stay zero, so the two seats' models add); `seen` is
    the count of the seat's memory rows banked so far, the offset the next
    fit continues from; `last` is the (row, t) at position `seen − 1`, None
    while nothing has been banked, which the next fit checks against the
    memory it is handed.
    """

    regret: np.ndarray  # float64 (table.cumulative_regret.size,)
    seen: int
    last: tuple[int, int] | None = None

# ---------------------------------------------------------------------------
# The learner
# ---------------------------------------------------------------------------

class TableLearner:
    """A `train.Learner` whose refit is LCFR's bank of the rows appended since its last fit.

    `capacity` is the memories' (the run's `DeepConfig.capacity`): a fit on a
    memory that has reached it is refused, since the reservoir may then have
    evicted. `write` assigns the given models' totals into
    `table.cumulative_regret` (zeros for a seat with no model yet) and
    remembers the models for the next `fit`.
    """

    def __init__(self, *, capacity: int) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, numbers.Integral) or capacity < 1:
            raise ValueError(f"capacity must be a positive int (the memories' capacity), got {capacity!r}")
        self.capacity = int(capacity)
        self._last: tuple[TableModel | None, ...] | None = None
        self._layout: tuple[np.ndarray, np.ndarray, int] | None = None  # row starts, widths, slot count

    def fit(
        self,
        rows: np.ndarray,
        t: np.ndarray,
        targets: np.ndarray,
        weight: np.ndarray,
        *,
        seed: tuple[int, int, int],
    ) -> Fitted:
        """Seat `seed[2]`'s total continued over `rows[seen:]`; refused on a full, a shrunk or a replaced memory."""
        if self._last is None or self._layout is None:
            raise ValueError("fit before any write: the table learner continues the model write last saw, and none has")
        seat = int(seed[2])
        previous = self._last[seat]
        rows = np.asarray(rows)
        if rows.shape[0] >= self.capacity:
            raise ValueError(
                f"seat {seat}'s memory holds {rows.shape[0]:,} rows, its capacity: the reservoir may be evicting, "
                "and a bank of the appended rows is no longer LCFR's total"
            )
        starts, widths, size = self._layout
        if previous is None:
            regret, seen = np.zeros(size), 0
        else:
            regret, seen = previous.regret.copy(), previous.seen
        if rows.shape[0] < seen:
            raise ValueError(
                f"seat {seat}'s memory holds {rows.shape[0]:,} rows, fewer than the {seen:,} already banked (seen): "
                "a memory never shrinks, so this is not the memory the model was built from"
            )
        if previous is not None and previous.last is not None:
            found = (int(rows[seen - 1]), int(t[seen - 1]))
            if found != tuple(previous.last):
                raise ValueError(
                    f"seat {seat}'s memory holds (row {found[0]}, t {found[1]}) at position {seen - 1:,}, where the model "
                    f"banked (row {previous.last[0]}, t {previous.last[1]}): this is not the memory the model was built from"
                )
        new = slice(seen, rows.shape[0])
        rows_new = rows[new].astype(np.int64)
        if rows_new.size:
            width = widths[rows_new]
            columns = _columns(starts[rows_new], width)
            legal = np.arange(TARGET_WIDTH)[None, :] < width[:, None]
            scale = np.asarray(t[new], dtype=np.float64) * np.asarray(weight[new], dtype=np.float64)
            values = np.asarray(targets[new], dtype=np.float64)[legal] * np.repeat(scale, width)
            np.add.at(regret, columns, values)  # `_columns` lists the legal slots end to end, as `legal` reads the targets
        last = (int(rows[-1]), int(t[-1])) if rows.shape[0] else None
        return Fitted(TableModel(regret=regret, seen=int(rows.shape[0]), last=last), None)

    def write(self, table: PackedTable, models) -> None:
        """Assign the models' totals into the table's regret slots, never rebinding them, and remember the models.

        The row starts and widths are read off the table the first time and
        again whenever a table of another slot count arrives (the tests pass
        restricted deals); the slot count is the key because one game has
        one layout per count.
        """
        if self._layout is None or self._layout[2] != table.cumulative_regret.size:
            widths = table.widths()
            self._layout = (np.cumsum(widths) - widths, widths, int(table.cumulative_regret.size))
        summed = np.zeros(table.cumulative_regret.size)
        for model in models:
            if model is not None:
                summed += model.regret
        table.cumulative_regret[...] = summed
        self._last = tuple(models)

    def save(self, model: TableModel, path: Path) -> None:
        # Through an open file, so NumPy does not append `.npz` to the name.
        last = np.asarray(model.last if model.last is not None else (-1, -1), dtype=np.int64)
        with Path(path).open("wb") as file:
            np.savez(file, regret=model.regret, seen=np.int64(model.seen), last=last)

    def load(self, path: Path) -> TableModel:
        with np.load(Path(path), allow_pickle=False) as saved:
            row, t = (int(v) for v in saved["last"])
            return TableModel(
                regret=np.asarray(saved["regret"], dtype=np.float64),
                seen=int(saved["seen"]),
                last=None if row < 0 else (row, t),
            )
