# Is a menu of three bet sizes worth chips against a perfect opponent? The marks, fixed before the run

Written 2027-01-02. The question, the games and the pass marks are Alec's and
were fixed in the brief before any code ran. Before the solves, and while this
note was being written, each game was run for 100,000 iterations to measure
speed and to check the scripts, and read at 20,000, 50,000 and 100,000; those
files are kept outside git and are not results. At 100,000 iterations the
exploitability is 0.6 to 1.1 antes a hand and the comparison is undecided
across a range two antes wide, so nothing about the answer was seen.

**Question (Alec).** Is adding bet sizes profitable even against an opponent
who responds perfectly, compared with a player who can only bet the pot?

**Games.** Mini-drawmaha at 10 antes. Every raise is the pot, for both seats,
in both rounds. The seat without the menu still faces the smaller bets and
answers them with a fold, a call or its pot raise; it only cannot make them.

| Game | Seat 0 opens for | Seat 1 opens for | Decision points | Rows |
|---|---|---|---|---|
| `baseline` | 100 | 100 | 141 | 6,220,050 |
| `menu-first` | 25 / 50 / 100 | 100 | 369 | 17,521,470 |
| `menu-second` | 100 | 25 / 50 / 100 | 369 | 17,521,470 |

**Chips.** All three games are counted at 20 chips to the ante (ante 20,
stack 200), not the sized games' usual 5. At 5 a quarter of the opening pot
is 2.5 chips and is played as 3, which is 30%. At 10 the opening bet is exact
but a quarter of a 30-chip pot is 7.5 and is played as 8. At 20 every pot a
bet can be opened into is a multiple of 4 chips, so no 25% or 50% bet is
rounded anywhere in the three trees. Where the stack cuts two sizes to the
same all-in, one action is offered, under the larger size's name.

**Solve.** Tabular LCFR, 10 hands a seat an iteration, seed 0, the linear
average. `scripts/minidrawmaha/bet_sizes_run.py --game <name>`, which keeps a
checkpoint at each of its marks.

**What is read.** `scripts/minidrawmaha/bet_sizes_read.py` grades one
checkpoint exactly, with no sampled hands, in antes per hand. For a seat A
with the solved strategies σ_A and σ_B:

- **guaranteed**: what A wins when σ_A is frozen and B plays the exact best
  response. It is minus B's best-response value.
- **ceiling**: what A wins when σ_B is frozen and A plays the exact best
  response.

A's value in the solved game lies between the two. The gap is twice the
exploitability, because the exploitability is the average of the two
best-response values. The reading also gives how often each size is bet where
the seat has a choice, in all and by round, each spot weighted by how often
both seats' play reaches it.

**Worth of the menu.** `scripts/minidrawmaha/bet_sizes_compare.py` averages
the menu seat's result over `menu-first` and `menu-second`. Pot against pot
averages exactly 0 over the two seats, so this average is the gain from
having the menu. It is reported as a range, from the average guaranteed to
the average ceiling. The gain of each seat alone (the menu game less
`baseline` for that seat) is reported as a range that carries both games'
error, and decides nothing.

**Pass marks (Alec).**

- average guaranteed at least 0.01 antes a hand: the sizes are worth having;
- average ceiling below 0.01: not worth it at this stack;
- anything else: undecided, so train longer.

The range is as wide as the two menu games' exploitabilities added. An
exploitability under about 0.0025 antes a hand in each would make it about
0.005 wide, narrow enough to rule on any worth not within a few thousandths
of the mark; the budget below buys less than that. The guaranteed amount and
the ceiling are exact for the strategies graded, at any iteration, and both
bound the same true worth.
So a verdict reached at an earlier kept mark is already settled: more
training narrows the range and cannot reverse it. `baseline` enters only the
gain by seat; the verdict needs the two menu games.

**Budget (Alec, 2027-01-02).** 10,000,000 iterations for each game, fixed
before the first solve started. `menu-first` and `menu-second` run side by
side first, and each kept mark is read as it lands. `baseline` runs to
100,000 beside them, so that the comparison has its third reading from the
start, and to 10,000,000 once the menu pair has finished. Until then the gain
by seat is over an ante wide (the baseline's exploitability at 100,000 is
about 0.64) and is not a result; the verdict does not use it. A verdict
reached at any mark stands. If it is still undecided at 10,000,000, that is
what is reported, with the range, and training further is a new decision.

**What the budget is expected to buy.** A forecast, not a measurement: each
game's three calibration marks (kept outside git) fitted to the committed
26-chip LCFR curve, `figures/rung3/grades.json`, scaled on both axes. Trust
it to a factor of two.

| Exploitability | `baseline` | each menu game |
|---|---|---|
| 0.01 | 8 to 9M iterations | 17 to 18M |
| 0.005 | 17 to 20M | 34 to 41M |
| 0.0025 | 34 to 45M | 67 to 92M |

At 10,000,000 iterations the fit puts each menu game near 0.016, so the range
about 0.03 wide. The range always contains the true worth, but not centred on
it. If the slack splits evenly, a worth between 0 and about 0.026 stays
undecided; in the worst case, with all the slack below the worth, one up to
about 0.04 does.

**Limits, stated before the run.**

- One stack: 10 antes. Nothing is learned about deeper or shorter play.
- Raises are always the pot, so nothing is learned about smaller raises.
- The three sizes are valued as a group. The comparison does not say which
  of 25% and 50% earns the gain, or whether one of them alone would.
- A size that is bet often is not thereby worth anything: the solver is
  indifferent between many lines, and usage is reported as a description.
- One seed. The guaranteed and the ceiling are exact for the strategies
  graded, so the range does not depend on the seed holding; its width does.
