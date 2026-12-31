# Pre-registration: VR-MCCFR baselines on mini-drawmaha, table and net

**Status: draft of 2026-12-20, written before any graded run. Alec's standing decisions: no Modal,
everything on this Mac beside the PCS race, about 12 hours of compute in all, early marks at
t = 1, 2, 5 in the grid.** Amendments go under "Amendments" at the end, dated; nothing above that
line is edited once a graded run has started. The code this tests is the `baseline` keyword of
`mccfr.traverse` and the store in `src/drawmaha_solver/minidrawmaha/solver/baseline.py`; the
measurements are `scripts/minidrawmaha/vr_ceiling.py` (Stage 0), the race launcher
`scripts/deepcfr/targeting_experiment.py` with its `vr_*` arms (Stage 1) and
`scripts/deepcfr/vr_labels.py` (Stage 2); the verdict and figures `scripts/minidrawmaha/vr_analysis.py`.

## The question: does a baseline on the walk's sampled returns buy exploitability per hand?

Every rung-3 and rung-4 walk is external sampling: the traverser's actions are enumerated, the
deck and the opponent are sampled, one hand per walk. VR-MCCFR (Schmid et al., AAAI 2019) replaces
each sampled return with Σₒ qₒ·bₒ + (û − b_picked), a baseline b fixed before the walk's draws, so
every regret stays unbiased and only its noise changes. Two facts set up the test:

- **Exploitability tracks hands, not iterations.** At equal hands per seat the LCFR exact average
  reads the same from 10 hands an iteration (rung 3, `figures/rung3/grades.json`) and from 10,000
  (the race, `~/drawmaha-race/figures/rung4/targeting/table-none-s*.json`): 3.05 vs 3.06–3.07 at
  100k hands, 0.630 vs 0.621–0.625 at 2M, within 1% at every mark. The solve is paid for in
  samples. A per-sample variance cut by a share s is then worth, at most, the curve read at
  hands/(1 − s): with e ∝ hands^−0.84 between 1M and 2M hands, s = 0.5 is about 44%, s = 0.2
  about 17%, s = 0.1 about 8%.
- **A scalar baseline reaches only the noise sampled below the row.** The opponent's hand is dealt
  above every traverser infoset and stays in the sample; the baseline can remove the second board
  card, both seats' replacements and the opponent's actions. The Nov-5 measurement at five round-2
  spots (`~/Desktop/Claude/poker/b2-range-cost/results.json`) found the hand is nearly all of
  round 2's noise. Round 2 holds 60–72% of the leak.

So Stage 0 reads the ceiling, Stage 1 races the table, Stage 2 asks what cleaner labels do for the
refit.

## Stage 0: the ceiling and the practical schemes (no training)

Under three frozen current iterates — the race's plain run at t = 10 (100k hands) and t = 200 (2M),
and LCFR at 2M iterations × 10 hands (20M) — at 40 rows a stage a seat drawn in proportion to the
walk's own arrival, 16 play-outs a row under each `Sampling`:

- `WALK` = `Sampling(opponent_range=1)`, the walk's own sample: the total variance;
- `HAND_ONLY` = one dealt hand, everything below enumerated: the part no scalar baseline can remove;
- `removable` = `WALK` − `HAND_ONLY`, pooled by stage, and leak-weighted by the race's leak by stage
  at t = 200 (round 1 0.195, draw 0.059, round 2 0.371 chips a hand);
- each source alone (board card, opponent's draws, hero's draws, opponent's actions), for the anatomy.

Then the three practical schemes — `row` (the opponent's table row and action), `class` (public node
× each seat's hand class × outcome, chance nodes included), `both` — each warmed for 20,000 walks a
seat under the same σ, then 400 deals re-walked 16 times plain and with the store: the residual share
is Σ scheme spread / Σ plain spread by stage, leak-weighted as above; 0 is the oracle, 1 is no baseline.

**The scheme Stage 1 races is the one with the lowest leak-weighted residual at the t = 10 σ** (the
regime Stage 1 trains through), ties broken toward `row` (the cheapest). **Go/no-go:** Stage 1 runs
regardless, since the 12-hour budget was set for a report with data; a leak-weighted removable
share under 0.10 at every σ is pre-declared as "VR cannot pass the 10% bar at equal hands", and the
Stage 1 result is then read as the confirmation or the surprise.

## Stage 1: the table

| | value |
|---|---|
| harness | the race's table tier: `TableLearner` (LCFR's running bank over the memory), K = 10,000 walks a seat an iteration, 50M-row memories, W = 8, `caffeinate -i nice -n 10` |
| arms | `none` (the race's existing seeds 0–2, `~/drawmaha-race/runs/pcs/table-none-s*`, graded at 10, 20, 50, 100, 200; plus three short plain re-runs to t = 10 with marks 1, 2, 5) and `vr_<scheme>` (new, seeds 0–2) |
| seeds | 0, 1, 2, paired: a seed is the same deals in both arms (a baseline reads the stream and never consumes it), so the two arms differ only by the correction until their strategies drift |
| target | t = 100 (1M hands a seat) |
| grid | 1, 2, 5, 10, 20, 50, 100 |
| graded | the exact average at every mark; the current iterate at 5, 20, 100 (and wherever the race already graded it) |
| venue | this Mac, one launcher at a time, the PCS race beside it |

**Primary:** the exact average's exploitability at t = 100, `vr` against `none`, chips a hand.

**Secondary:** the same at every mark (is any gain early-only, as the handoff predicted?); the
current iterate; equal wall clock, the baselined arm read at the clock the plain arm took to reach
t = 100 by log-linear interpolation between its bracketing marks (the race's rule), the plain arm's
clock being re-measured here since the race's Mac runs were partly concurrent; the whole curve
against hands and against clock.

**Win rule:** the race's. Arm A beats arm B at a mark when A is lower in all three seed pairs and
the mean over seeds of (B − A)/B is at least 10%. The three `none` seeds span 0.66% of their mean
at t = 200, the noise floor; the seed-swap placebo is `none` seed i against `none` seed j.

**Diagnostics read before the verdict:** the baselined iteration's seconds against the plain one's
(the walk measured 7–18% slower in isolation); the store's fill (positions ever written) by stage;
the same deal re-walked under the trained store at t = 100, as Stage 0 did under the frozen σ.

**Budget:** a plain table iteration is about 24 s alone on this Mac (the race's amendment of
2026-12-01), a baselined one about 26–28 s; 100 iterations ≈ 45 min a run plus 10 grades × 4.5 min
≈ 45 min; three `vr` runs ≈ 4.5 h; the three plain re-runs to t = 10 with six grades each ≈ 1.5 h;
≈ 6 h with the PCS race sharing the machine.

## Stage 2: the labels and the refit

At mark t = 50 of each seed, both arms: (a) the advantage memory's resident targets against `EXACT`
regrets at 150 rows a stage (`BoostTargets.targets(..., sampling=EXACT)`), weighted as the refit
weights rows, as a mean squared error in chips²: do the baselined labels sit closer to the truth?
(b) one refit of the net-tier config (4 × 256, 16,000 Adam steps at 5e-4, targets ÷ √pot, mps) on
each memory, its current iterate graded exactly; (c) the same on each memory uniformly subsampled
to a quarter of its rows. Six refits and six grades for (b), six more for (c): about 1.5 h.

**Read as:** whether cleaner labels lower the fitted net's exploitability at a fixed memory, and
whether they let a smaller memory fit as well — the only way VR could touch the refit, which is
about 95% of a Deep CFR iteration. No full Deep CFR loop with VR is run inside this budget; if (b)
or (c) shows a gain by the win rule's margin, that loop is the recommended follow-up, costed.

## Abort rules

- A `vr` run whose iteration reads more than 2× the plain one's seconds is stopped and the cause
  found before it is restarted.
- A `vr` run whose exact average at t = 10 is above the plain one's by more than 50% in every seed
  is stopped at t = 20 and reported as a loss.
- Any memory at capacity before t = 100 voids that seed (the table learner refuses; it cannot happen
  at 173,000 rows an iteration against 50M).

## Amendments

**2026-12-20, before any graded run: the store's update rule and a fourth scheme.** Stage 0's first
scheme study (`figures/rung3/vr/schemes-*.json`, Schmid's α = 0.5, 20,000 warm walks a seat, 400
deals × 16 re-walks) read the `row` scheme at 100–105% of the plain below-row spread and `class` and
`both` at 170–190% in round 1 and the draw, at all three σ. The inflation is the decay: a half-and-half
blend of unrelated samples is itself noisy, and a bucket that does not predict the value adds that
noise. So the study is repeated with the running mean (`--alpha mean`, `baseline_alpha=None` in the
run config), and a fourth scheme is added and measured beside the three: `hero`, keyed by the public
node, the traverser's exact hand state (455 holes × 16 thrown-card slots) and the outcome, 320 MB,
which sees what a card does to the traverser's own hand and averages only over the opponent's. The
scheme rule stands: Stage 1 races the lowest leak-weighted residual at the t = 10 σ. The Leduc
per-history control (`scripts/minidrawmaha/vr_leduc.py`, α = 0.5, both arms on the same seeds) is
added as the positive control for the walk, graded by rung 2's LP referee.

**2026-12-20, 19:55, before any graded run: the scheme Stage 1 races, and the venue.** With the running
mean (`figures/rung3/vr/schemes-mean-*.json`) the residual shares of the below-row spread read:

| σ | stage | row | class | both | hero (mean) |
|---|---|---|---|---|---|
| t = 10 (100k hands) | round 1 / draw / round 2 | 102 / 101 / 92% | 102 / 93 / 51% | 112 / 107 / 92% | 184 / 175 / 100% |
| t = 200 (2M hands) | round 1 / draw / round 2 | 104 / 102 / 103% | 113 / 108 / 90% | 117 / 112 / 103% | 166 / 162 / 108% |
| LCFR 2M × 10 (20M hands) | round 1 / draw / round 2 | 101 / 101 / 100% | 112 / 107 / 95% | 114 / 110 / 100% | 169 / 169 / 102% |

Leak-weighted at the t = 10 σ: row 96%, class 71%, both 100%, hero 134%. No scheme removes the
below-row noise of round 1 or the draw, where Stage 0's ceiling puts nearly all of it; `class` alone
reads under 100% anywhere, in round 2 at the early σ, a stage whose below-row part is a few percent
of its noise. The rule picks **`vr_class` with the running mean** (`BASELINE_ALPHA = None` in the
launcher). The pre-declared reading applies: the realised removable share is under 0.10 at every σ,
so Stage 1 is expected to read a null inside the seed floor, and runs as the measured confirmation
the 12-hour budget was set for. The `hero` scheme's 40M positions are too sparse to warm in 2M
samples (most outcomes read zero, a few one stale sample), which is why it inflates; it is
reported, not raced.

Venue, amended: the PCS race ends about 20:40, so the three seeds run as three launcher
processes at once (`--workers 5` each) rather than one at a time, the early plain re-runs
beside them; the equal-clock reading uses the two arms' seconds an iteration measured under
this shared load, as the note says.

The Leduc control under plain external sampling with LCFR and the linear average
(`figures/rung3/vr/leduc-lcfr-linear.json`): VR 3–6% lower at every mark from 10k to 200k
iterations, three seeds — the method works where its key is exact, and in this walk's scalar
form the gain is modest.

**2026-12-20, 21:50, after the Stage 1 grades at t = 100: the verdict, and a post-hoc note on Stage 0's
screen (this amendment changes no rule; it records what was read).** By the pre-registered rule
`vr_class` beats `none` at t = 100: lower in all three seed pairs (0.971 / 0.972 / 0.975 against
1.121 / 1.117 / 1.114), mean gain 12.9%; at every mark from t = 5 the pairs are all lower (4.3% at
t = 5, 10.1% at 10, 15.5% at 20, 16.9% at 50). The pre-declared reading ("a realised removable share
under 0.10 means VR cannot pass the bar") did not hold, and the reason is the screen, not the rule:
Stage 0's re-walk study warmed each store for 20,000 walks a seat (2M samples over the class scheme's
160,000 live positions, a median of a few samples each), so the store's own noise hid a 15% effect;
the training run's store at t = 50 holds 38M samples with 99% of them at positions visited twenty
times or more, and under it the same re-walk reads the below-row spread 15–17% lower in round 1 and
the draw (`figures/rung3/vr/labels-s*.json`). A warm-up sweep of the screen at the t = 10 σ
(`schemes-mean-warm80000-*.json`, `-warm200000-*.json`) is run to show the residual falling with
warm-up. Equal clock, measured apart at W = 8 on a quiet machine: 10.66 s a plain iteration, 12.85 s
a baselined one (+20%); the equal-clock reading at t = 100 is −1.7% (a wash), as the secondary
metric records. The three baselined runs are extended to t = 200 (grid 1, 2, 5, 10, 20, 50, 100,
200) to read the gain at 2M hands against the race's plain seeds; no other arm is added.

**2026-12-20, 22:20, after the extension to t = 200.** `vr_class` reads 0.567 / 0.569 / 0.571 against
`none`'s 0.625 / 0.621 / 0.624 at 2M hands a seat: lower in every pair, mean gain 8.7%, under the
10% bar. The gain by mark is 0 / 0.5 / 4.3 / 10.1 / 15.5 / 16.9 / 12.9 / 8.7% at t = 1 / 2 / 5 / 10 /
20 / 50 / 100 / 200: it rises as the store fills, peaks near t = 50 and fades. The primary stays the
pre-registered t = 100 (12.9%, a win); the t = 200 reading is the secondary "every mark" record.
The whole suite is green (1339 + 830 passed). Report: /Users/alec/Desktop/Claude/poker/vr-mccfr-test/.

**2026-12-20, after the automated review of PR #100 (this amendment changes no rule; it records a
property of the graded store).** The `class` key names the public node, both seats' hand classes and
the outcome, and no seat: a chance position is written by both seats' walks, seat 0's with chips to
seat 0 and seat 1's with chips to seat 1, of opposite sign in expectation, so the store holds their
pooled mean, pulled toward zero. Measured under one random σ on the whole-game table, 2,000 deals
walked by each seat: over the 1,371 chance positions both seats sampled five or more times, the
per-seat means correlate at −0.57 and the pooled mean is about half either seat's (1.40 chips against
≈ 3.0). The correction stays unbiased, since any b fixed before the draw is, so every grade above
stands as graded; what `class` removed at chance nodes is less than a per-seat key would, and the
Stage 0 residuals and the Stage 2 label-noise figures for `class` and `both` are understated by the
same cause (the ceiling never reads the store and is unaffected). A decision position is the acting
seat's alone. Whether to key the chance half by the traverser — doubling the store, or holding seat
0's value and negating it for seat 1 — and re-run Stage 1 is open; nothing in the code changed.

**2026-12-20, 23:10, the sign fold and a re-race (a code change after the graded run; the raced store
and its grades stand as recorded above).** The automated review of PR #100 found what the amendment
written after that review recorded: a `class`/`both` chance position is written by both seats' walks with opposite-sign
values and holds their pooled mean, pulled toward zero. The fix is the one that note named: a pooled
position now holds chips to seat 0, and seat 1's walk reads and records it negated
(`Baseline.pooled`, `mccfr._corrected`). Measured before the re-race: the Leduc control's gain
rises from 3–6% to 25–39% under LCFR and from 5–13% to 23–42% under vanilla with the uniform average
(`figures/rung3/vr/leduc-*-folded.json`); the 80,000-walk screen of `class` at the t = 10 σ moves
from 93 / 86 / 47% to 86 / 83 / 47% (`schemes-mean-folded-warm80000-*.json`). Stage 1 is re-run
with the folded store, the same arm, seeds, K, grid and win rule, under
`~/drawmaha-vr/runs-folded/` and `grades-folded/`, against the same plain seeds; the unfolded run's
grades remain the record of the first race and are reported beside the folded one.

**2026-12-21, 00:30, the folded re-race at t = 100.** With the sign folded, `vr_class` against the same
plain seeds reads 0.972 / 0.972 / 0.971 at t = 100 (gains 13.7 / 13.0 / 12.8%, mean 13.2%, lower in
every pair: a win by the rule, as the unfolded run was at 12.9%), and 5.7 / 10.7 / 16.0 / 16.7% at
t = 5 / 10 / 20 / 50 against 4.3 / 10.1 / 15.5 / 16.9%. The fold changes the table's reading by under
a point; on Leduc it was worth a factor of six. The folded label study at mark 50 reads the labels
15–19% quieter in round 1 and the draw, as before. Grades: `~/drawmaha-vr/grades-folded/`; verdict
and figures `figures/rung3/vr/folded/`.

**2026-12-21, 01:30, the folded runs at t = 200.** 0.563 / 0.568 / 0.573 against `none`'s 0.625 / 0.621 /
0.624: gains 9.9 / 8.6 / 8.3%, mean 8.9% (the unfolded run read 8.7%), lower in every pair, under the
bar, the same rise-peak-fade curve. The folded label study at mark 50 reads the labels 16–21% quieter
in round 1, 14–19% in the draw and 25–41% in round 2; the refit on the folded memory grades 0.678 /
0.680 / 0.629 whole and 0.803 / 0.768 / 0.820 at a quarter (`figures/rung3/vr/labels-folded-s*.json`).
Every run of this test is finished; nothing further is scheduled.


**2026-12-22, Stage 3 registered before any run: the full Deep CFR loop with VR.** Stage 2 refit a
net once on a memory the table tier had built; no run had the net steer the walks with the store
on. Stage 3 runs the race launcher's `net` tier (4 × 256, 16,000 Adam steps at 5e-4, targets ÷ √pot,
mps, K = 10,000, 50M-row memories, W = 16) with `none` against `vr_class` (folded store, running
mean), seeds 0–2 paired, seed-major, under `~/drawmaha-vr-net/runs/`, grades `~/drawmaha-vr-net/grades/`.

- **Budget and horizon.** Alec's budget for the first leg is 8.5 h of this Mac. At about 200 s a net
  iteration that is t = 20 for all six runs (6.7 h) plus one exact grade a run; marks are kept at
  20, 50 and 100 (mark 10 dropped to fit the leg). Every run resumes from its saved state, so later
  legs extend the same runs with `--target 50`, then `--target 100`, nothing re-trained.
- **Primary reading:** the exact average at t = 100 (the table race's mark), lower in all three
  pairs and mean gain ≥ 10%. Readings at t = 20 and 50 are interim and named as such; a verdict
  is not called before t = 100.
- **Secondary:** Π and the current iterate at each mark; each arm's seconds an iteration (equal
  clock); the store's fill and the net's fit loss from `progress.jsonl`.
- **Abort rules as Stage 1's:** a `vr_class` iteration over 2× plain's seconds stops the run; a
  `vr_class` exact average above plain's by more than 50% in every seed at t = 20 is reported as a
  loss and not extended.
- **Smoke first:** one `vr_class` net-tier cell at seed 0, t = 2, under a throwaway directory, then
  resumed to t = 3, to show the store rides the net loop and its resume on mps. Not graded for the record.

**2026-12-31, Stage 3's result: no win.** All six runs reached t = 100 (1M hands per seat). Grades:
`figures/rung4/vr/net-<arm>-s<seed>.json`, copied from the race directory. Gains are (plain − VR) ÷ plain.
The two runs of a seed are dealt the same hands (a walk is drawn from (seed, t, seat, walk)), but their
strategies part after the first refit, so pairing removes only part of the seed noise.

| exact average | plain s0 / s1 / s2 | `vr_class` s0 / s1 / s2 | gains | mean |
|---|---|---|---|---|
| t = 20 | 0.4186 / 0.4240 / 0.4328 | 0.4254 / 0.4337 / 0.4240 | −1.6 / −2.3 / +2.0% | −0.6% |
| t = 50 | 0.1711 / 0.1690 / 0.1715 | 0.1724 / 0.1736 / 0.1692 | −0.8 / −2.7 / +1.4% | −0.7% |
| **t = 100** | 0.1077 / 0.1072 / 0.1066 | 0.1068 / 0.1065 / 0.1068 | +0.8 / +0.6 / −0.2% | **+0.4%** |

The rule asked for lower in all three pairs and a mean gain of at least 10%; neither holds. No abort
rule fired. The table gained 13.2% at the same mark from the same store.

- **Secondary, Π:** mean gain −0.7% at t = 20, −2.7% at t = 50, +6.6% at t = 100 (13.0 / 3.3 / 3.5%, lower
  in every pair, under the bar). It changes sign between marks, so it is reported and not claimed.
- **Secondary, the current iterate:** +2.2%, −1.3%, −8.6%, with seeds up to 29% apart in either direction.
- **Clock:** the walks took a median 6.2–7.1 s an iteration with the store against 4.4–5.1 s plain, 1 to 3 s
  on an iteration of about 155 s. Whole iterations varied from 143 s to 422 s with the Mac's other
  load and with battery power, so the two arms are not ranked on the clock.
- **How it ran:** on the Mac, in legs, code pinned to `1630515`, paused and resumed several times; a resume
  continues the saved state. The first leg (seed 0 to t = 20, seed 1 plain to t = 19) ran on 2026-12-22
  from the branch that held that commit. Every run's saved config was checked against its arm on resume.
- **By-product:** the plain arm is the ÷ √pot config, so that config now has three seeds at 1M hands:
  0.1077 / 0.1072 / 0.1066, within 1.0% of each other.

**What follows:** the baseline stays off in Deep CFR (`baseline=None`, already the default).
