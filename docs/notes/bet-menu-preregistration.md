# Is a half-pot bet ever used? The marks, fixed before the run

Written 2026-12-31, before the first iteration of the 26-ante solve.

**Question (Alec).** Is there a situation where a seat should bet less than the
pot, or is always betting the pot right?

**Game.** Mini-drawmaha at 26 antes, counted in fifths of an ante (ante 5,
stack 130). Both seats, both rounds: open for 50% or 100% of the pot; every
raise is the pot. 509 public decision points, 24,826,850 rows. The small bet
is not offered where the stack makes both bets the same all-in.

**Solve.** Tabular LCFR, 10 hands a seat an iteration, seed 0, the linear
average. `scripts/minidrawmaha/bet_menu_run.py`, read by
`scripts/minidrawmaha/bet_menu_read.py`.

**Use: the pass mark (Alec).** Of the bets made where both sizes are on offer,
the half-pot bet is at least 20% over both rounds, or at least 25% in the
first round. It must hold at both 1,200,000 and 2,400,000 iterations. Spots
reached in at least 1% of hands are also listed one by one.

**Worth.** Take the half-pot bet from one seat, hold the other seat's strategy
fixed, and compare the best response with and without it. At least 0.01 antes
a hand for either seat counts as needed; under that it is "used, but not
needed".

**Known limit of the worth check, stated before the run.** The fixed opponent
is a real solve with mistakes, and a best responder uses the half-pot bet to
exploit them too, so the loss is overstated by an amount that shrinks with
exploitability. 0.01 is about a tenth of the exploitability expected at the
last mark. A loss under 0.01 is therefore convincing; one over it is only
convincing if it holds steady while exploitability falls between the two
marks. The swap loss (own strategy, half-pot bets played as pot) is reported
beside it as a second view and decides nothing.

**After.** If use passes, a second seed is proposed, not started. Raises are
always the pot here, so nothing is learned about half-pot raises.
